<?php
/*
 * Kommunradar – Stripe-webhook på Simply.com (Fas 1, parallellkörning).
 *
 * Tar emot Stripe-event på kommunradar.online/api/stripe-webhook.php vid sidan av den
 * befintliga Render-webhooken, som INTE rörs av den här filen. Verifierar signaturen,
 * loggar eventet idempotent i SQLite och uppdaterar en entitlement-cache.
 * Hela payloaden sparas aldrig (persondata) – bara hash + id:n, e-post endast som hash.
 *
 * Hemligheten (whsec_…) ligger i kommunradar-private/webhook-config.php UTANFÖR
 * public_html (skrivs av workflowet webhook), med fallback .webhook-config.php
 * bredvid den här filen bakom .htaccess-spärr – samma mönster som api/checkout.php.
 * Saknas hemligheten svarar POST alltid 503; osignerat accepteras aldrig.
 */
declare(strict_types=1);

const KRWH_TOLERANCE_SECONDS = 300;
const KRWH_KNOWN_TYPES = [
    'checkout.session.completed',
    'customer.subscription.created',
    'customer.subscription.updated',
    'customer.subscription.deleted',
    'invoice.paid',
    'invoice.payment_failed',
];

/** Override av sökvägar tillåts bara i CLI-testläge, aldrig via webben. */
function krwh_override(string $constant, string $env): ?string
{
    if (PHP_SAPI !== 'cli') {
        return null;
    }
    if (defined($constant)) {
        $value = constant($constant);
        return is_string($value) && $value !== '' ? $value : null;
    }
    $value = getenv($env);
    return is_string($value) && $value !== '' ? $value : null;
}

/** @return string[] kandidater i prioritetsordning */
function krwh_config_paths(): array
{
    $override = krwh_override('KRWH_CONFIG_PATH', 'KRWH_CONFIG_PATH');
    if ($override !== null) {
        return [$override];
    }
    return [
        // Utanför public_html (api/ ligger i public_html/api/) – samma som checkout/konto.
        dirname(__DIR__, 2) . '/kommunradar-private/webhook-config.php',
        // ../kommunradar-private relativt api/, dvs. i sajtroten om hostingen är upplagd så.
        dirname(__DIR__) . '/kommunradar-private/webhook-config.php',
        // Fallback bredvid filen, bakom .htaccess-spärr som workflowet lägger.
        __DIR__ . '/.webhook-config.php',
    ];
}

function krwh_load_secret(): string
{
    foreach (krwh_config_paths() as $file) {
        if (!@is_readable($file)) {
            continue;
        }
        $config = include $file;
        if (is_array($config) && isset($config['webhook_secret']) && is_string($config['webhook_secret'])) {
            $secret = trim($config['webhook_secret']);
            if (preg_match('/^whsec_[A-Za-z0-9_-]{8,}$/', $secret)) {
                return $secret;
            }
        }
    }
    return '';
}

function krwh_db_path(): string
{
    $override = krwh_override('KRWH_DB_PATH', 'KRWH_DB_PATH');
    if ($override !== null) {
        return $override;
    }
    $privateDirs = [
        dirname(__DIR__, 2) . '/kommunradar-private',
        dirname(__DIR__) . '/kommunradar-private',
    ];
    foreach ($privateDirs as $dir) {
        if (is_dir($dir) && is_writable($dir)) {
            return $dir . '/webhook-events.sqlite';
        }
    }
    // Fallback bredvid filen (dold fil bakom .htaccess-spärr från workflowet).
    return __DIR__ . '/.webhook-events.sqlite';
}

function krwh_db(?string $path = null): PDO
{
    $path ??= krwh_db_path();
    $db = new PDO('sqlite:' . $path, null, null, [
        PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
        PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
    ]);
    $db->exec('PRAGMA journal_mode = WAL');
    $db->exec('PRAGMA busy_timeout = 5000');
    $db->exec(
        'CREATE TABLE IF NOT EXISTS events (
            event_id TEXT PRIMARY KEY,
            type TEXT NOT NULL,
            created INTEGER,
            received_at INTEGER NOT NULL,
            livemode INTEGER NOT NULL DEFAULT 0,
            customer_id TEXT,
            subscription_id TEXT,
            status TEXT NOT NULL,
            payload_hash TEXT NOT NULL
        )'
    );
    $db->exec(
        'CREATE TABLE IF NOT EXISTS entitlements (
            subscription_id TEXT PRIMARY KEY,
            customer_id TEXT,
            email_hash TEXT,
            status TEXT,
            current_period_end INTEGER,
            plan TEXT,
            updated_at INTEGER NOT NULL
        )'
    );
    return $db;
}

/**
 * Verifierar Stripe-Signature: t=<unix>,v1=<hmac>[,v1=<hmac>…]
 * HMAC-SHA256 över "<t>.<rå body>", tolerans 300 s, hash_equals, flera v1 stöds
 * (Stripe skickar två under hemlighetsrotation).
 */
function krwh_verify_signature(string $body, ?string $header, string $secret, ?int $now = null): bool
{
    if ($header === null || $header === '' || $secret === '') {
        return false;
    }
    $timestamp = null;
    $signatures = [];
    foreach (explode(',', $header) as $part) {
        $pair = explode('=', trim($part), 2);
        if (count($pair) !== 2) {
            continue;
        }
        [$key, $value] = [trim($pair[0]), trim($pair[1])];
        if ($key === 't' && $timestamp === null) {
            $timestamp = $value;
        } elseif ($key === 'v1' && $value !== '') {
            $signatures[] = $value;
        }
    }
    if ($timestamp === null || !ctype_digit(ltrim($timestamp, '-')) || $signatures === []) {
        return false;
    }
    $now ??= time();
    if (abs($now - (int) $timestamp) > KRWH_TOLERANCE_SECONDS) {
        return false;
    }
    $expected = hash_hmac('sha256', $timestamp . '.' . $body, $secret);
    foreach ($signatures as $signature) {
        if (hash_equals($expected, strtolower($signature))) {
            return true;
        }
    }
    return false;
}

/** Stripe-id kan vara sträng eller expanderat objekt {id: …}. */
function krwh_id(mixed $value): ?string
{
    if (is_string($value) && $value !== '') {
        return $value;
    }
    if (is_array($value) && isset($value['id']) && is_string($value['id']) && $value['id'] !== '') {
        return $value['id'];
    }
    return null;
}

/** @return array{0:?string,1:?string} [customer_id, subscription_id] */
function krwh_extract_ids(array $event): array
{
    $object = is_array($event['data']['object'] ?? null) ? $event['data']['object'] : [];
    $type = (string) ($event['type'] ?? '');

    $customerId = krwh_id($object['customer'] ?? null);
    $subscriptionId = krwh_id($object['subscription'] ?? null);

    if (str_starts_with($type, 'customer.subscription.')) {
        $subscriptionId ??= krwh_id($object['id'] ?? null);
    }
    if ($subscriptionId === null && is_array($object['parent'] ?? null)) {
        // Nyare invoice-format: parent.subscription_details.subscription
        $subscriptionId = krwh_id($object['parent']['subscription_details']['subscription'] ?? null);
    }
    return [$customerId, $subscriptionId];
}

function krwh_email_hash(array $object): ?string
{
    $email = $object['customer_details']['email'] ?? $object['customer_email'] ?? $object['email'] ?? null;
    if (!is_string($email) || trim($email) === '') {
        return null;
    }
    return hash('sha256', strtolower(trim($email)));
}

function krwh_plan(array $object): ?string
{
    $metadata = is_array($object['metadata'] ?? null) ? $object['metadata'] : [];
    foreach (['plan', 'tier'] as $key) {
        if (isset($metadata[$key]) && is_string($metadata[$key]) && $metadata[$key] !== '') {
            return $metadata[$key];
        }
    }
    $item = $object['items']['data'][0] ?? null;
    if (is_array($item)) {
        $price = is_array($item['price'] ?? null) ? $item['price'] : [];
        foreach (['lookup_key', 'id'] as $key) {
            if (isset($price[$key]) && is_string($price[$key]) && $price[$key] !== '') {
                return $price[$key];
            }
        }
        if (isset($item['plan']['id']) && is_string($item['plan']['id'])) {
            return $item['plan']['id'];
        }
    }
    return null;
}

function krwh_current_period_end(array $object): ?int
{
    if (isset($object['current_period_end']) && is_numeric($object['current_period_end'])) {
        return (int) $object['current_period_end'];
    }
    $itemEnd = $object['items']['data'][0]['current_period_end'] ?? null;
    return is_numeric($itemEnd) ? (int) $itemEnd : null;
}

/**
 * Uppdaterar entitlement-cachen för prenumerations- och checkout-event.
 * Befintliga värden behålls när det nya eventet saknar dem (t.ex. e-post finns
 * bara i checkout-sessionen, status bara i prenumerationen), och ett sent
 * checkout-event får aldrig skriva över en riktig prenumerationsstatus.
 */
function krwh_upsert_entitlement(PDO $db, array $event, ?int $now = null): void
{
    $type = (string) ($event['type'] ?? '');
    if (!str_starts_with($type, 'customer.subscription.') && $type !== 'checkout.session.completed') {
        return;
    }
    $object = is_array($event['data']['object'] ?? null) ? $event['data']['object'] : [];
    [$customerId, $subscriptionId] = krwh_extract_ids($event);
    if ($subscriptionId === null) {
        return;
    }
    $now ??= time();

    $status = null;
    if (str_starts_with($type, 'customer.subscription.')) {
        $status = isset($object['status']) && is_string($object['status']) && $object['status'] !== ''
            ? $object['status']
            : ($type === 'customer.subscription.deleted' ? 'canceled' : null);
    }

    $stmt = $db->prepare('SELECT * FROM entitlements WHERE subscription_id = ?');
    $stmt->execute([$subscriptionId]);
    $existing = $stmt->fetch() ?: null;

    $merged = [
        'subscription_id' => $subscriptionId,
        'customer_id' => $customerId ?? ($existing['customer_id'] ?? null),
        'email_hash' => krwh_email_hash($object) ?? ($existing['email_hash'] ?? null),
        'status' => $status ?? ($existing['status'] ?? 'checkout_completed'),
        'current_period_end' => krwh_current_period_end($object)
            ?? (isset($existing['current_period_end']) ? (int) $existing['current_period_end'] : null),
        'plan' => krwh_plan($object) ?? ($existing['plan'] ?? null),
        'updated_at' => $now,
    ];

    $db->prepare(
        'INSERT INTO entitlements
            (subscription_id, customer_id, email_hash, status, current_period_end, plan, updated_at)
         VALUES (:subscription_id, :customer_id, :email_hash, :status, :current_period_end, :plan, :updated_at)
         ON CONFLICT(subscription_id) DO UPDATE SET
            customer_id = excluded.customer_id,
            email_hash = excluded.email_hash,
            status = excluded.status,
            current_period_end = excluded.current_period_end,
            plan = excluded.plan,
            updated_at = excluded.updated_at'
    )->execute($merged);
}

/**
 * Bearbetar ett verifierat event idempotent. Kastar PDOException vid DB-fel,
 * så anroparen kan svara 500 och Stripe försöker igen.
 *
 * @return array{duplicate:bool}
 */
function krwh_handle_event(PDO $db, array $event, string $rawBody, ?int $now = null): array
{
    $now ??= time();
    $eventId = (string) ($event['id'] ?? '');
    $type = (string) ($event['type'] ?? '');
    [$customerId, $subscriptionId] = krwh_extract_ids($event);
    $known = in_array($type, KRWH_KNOWN_TYPES, true);

    $db->beginTransaction();
    try {
        $stmt = $db->prepare('SELECT event_id FROM events WHERE event_id = ?');
        $stmt->execute([$eventId]);
        if ($stmt->fetch()) {
            $db->commit();
            return ['duplicate' => true];
        }
        $db->prepare(
            'INSERT INTO events
                (event_id, type, created, received_at, livemode, customer_id, subscription_id, status, payload_hash)
             VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)'
        )->execute([
            $eventId,
            $type,
            isset($event['created']) && is_numeric($event['created']) ? (int) $event['created'] : null,
            $now,
            !empty($event['livemode']) ? 1 : 0,
            $customerId,
            $subscriptionId,
            $known ? 'processed' : 'ignored_unknown',
            hash('sha256', $rawBody),
        ]);
        if ($known) {
            krwh_upsert_entitlement($db, $event, $now);
        }
        $db->commit();
        return ['duplicate' => false];
    } catch (PDOException $e) {
        if ($db->inTransaction()) {
            $db->rollBack();
        }
        // Samtidig leverans av samma event: primärnyckeln avgör, det är en duplikat.
        if (str_contains($e->getMessage(), 'UNIQUE constraint failed')) {
            return ['duplicate' => true];
        }
        throw $e;
    }
}

/**
 * Hela POST-logiken utan HTTP, så den kan testas i CLI.
 *
 * @return array{0:int,1:array<string,mixed>} [http-status, JSON-payload]
 */
function krwh_process_post(
    string $rawBody,
    ?string $signatureHeader,
    string $secret,
    ?string $dbPath = null,
    ?int $now = null
): array {
    if ($secret === '') {
        return [503, ['error' => 'webhook_not_configured']];
    }
    if (!krwh_verify_signature($rawBody, $signatureHeader, $secret, $now)) {
        return [400, ['error' => 'invalid_signature']];
    }
    $event = json_decode($rawBody, true);
    if (!is_array($event) || empty($event['id']) || empty($event['type'])) {
        return [400, ['error' => 'invalid_payload']];
    }
    try {
        $db = krwh_db($dbPath);
        $result = krwh_handle_event($db, $event, $rawBody, $now);
    } catch (Throwable) {
        // DB-fel: 500 så Stripe försöker igen. Inget event är loggat då.
        return [500, ['error' => 'storage_error']];
    }
    $payload = ['received' => true];
    if ($result['duplicate']) {
        $payload['duplicate'] = true;
    }
    return [200, $payload];
}

/** @return array<string,mixed> health utan några hemliga värden */
function krwh_health(?string $secret = null, ?string $dbPath = null): array
{
    $secret ??= krwh_load_secret();
    $sqlite = extension_loaded('pdo_sqlite');
    if ($sqlite) {
        try {
            krwh_db($dbPath);
        } catch (Throwable) {
            $sqlite = false;
        }
    }
    return [
        'ok' => $sqlite,
        'secret_configured' => $secret !== '',
        'sqlite' => $sqlite,
        'curl' => extension_loaded('curl'),
        'php_version_major_minor' => PHP_MAJOR_VERSION . '.' . PHP_MINOR_VERSION,
    ];
}

function krwh_out(int $status, array $payload): void
{
    http_response_code($status);
    echo json_encode($payload, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
}

function krwh_main(): void
{
    header('Content-Type: application/json; charset=utf-8');
    header('Cache-Control: no-store, max-age=0');
    header('X-Content-Type-Options: nosniff');

    $method = $_SERVER['REQUEST_METHOD'] ?? 'GET';
    if ($method === 'GET' && isset($_GET['health'])) {
        krwh_out(200, krwh_health());
        return;
    }
    if ($method !== 'POST') {
        krwh_out(405, ['error' => 'method_not_allowed']);
        return;
    }
    $rawBody = file_get_contents('php://input');
    $signature = $_SERVER['HTTP_STRIPE_SIGNATURE'] ?? null;
    [$status, $payload] = krwh_process_post(
        $rawBody === false ? '' : $rawBody,
        is_string($signature) ? $signature : null,
        krwh_load_secret()
    );
    krwh_out($status, $payload);
}

// Kör bara som webbsida, inte när testerna inkluderar filen i CLI.
if (PHP_SAPI !== 'cli' && realpath($_SERVER['SCRIPT_FILENAME'] ?? '') === __FILE__) {
    krwh_main();
}

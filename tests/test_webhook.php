<?php
/*
 * Tester för api/stripe-webhook.php. Kör: php tests/test_webhook.php
 * Använder bara påhittad testhemlighet och temporär SQLite – inga riktiga hemligheter.
 */
declare(strict_types=1);

$tmpDir = sys_get_temp_dir() . '/krwh-test-' . bin2hex(random_bytes(6));
mkdir($tmpDir, 0777, true);
$dbPath = $tmpDir . '/webhook-events.sqlite';
$configPath = $tmpDir . '/webhook-config.php';
$secret = 'whsec_testonly00000000000000000001';
file_put_contents(
    $configPath,
    "<?php\nreturn ['webhook_secret' => '" . $secret . "'];\n"
);

// Override tillåts bara i CLI-testläge (se krwh_override i webhook-filen).
define('KRWH_CONFIG_PATH', $configPath);
define('KRWH_DB_PATH', $dbPath);

require dirname(__DIR__) . '/api/stripe-webhook.php';

$passed = 0;
$failed = 0;
function check(string $name, bool $condition): void
{
    global $passed, $failed;
    if ($condition) {
        $passed++;
        echo "ok   $name\n";
    } else {
        $failed++;
        echo "FAIL $name\n";
    }
}

function sign(string $body, string $secret, int $timestamp): string
{
    return 't=' . $timestamp . ',v1=' . hash_hmac('sha256', $timestamp . '.' . $body, $secret);
}

function eventJson(array $event): string
{
    return json_encode($event, JSON_UNESCAPED_SLASHES);
}

$now = 1_767_225_600; // fast testtid, ingen beroende av klockan

// --- Config + health -------------------------------------------------------
check('config laddas via override', krwh_load_secret() === $secret);
$health = krwh_health(null, $dbPath);
check('health ok', $health['ok'] === true);
check('health secret_configured', $health['secret_configured'] === true);
check('health sqlite', $health['sqlite'] === true);
check('health curl är bool', is_bool($health['curl']));
check(
    'health php-version major.minor',
    $health['php_version_major_minor'] === PHP_MAJOR_VERSION . '.' . PHP_MINOR_VERSION
);
check('health läcker inte hemligheten', !str_contains(json_encode($health), $secret));
$healthNoSecret = krwh_health('', $dbPath);
check('health utan secret visar false', $healthNoSecret['secret_configured'] === false);

// --- Signaturverifiering ---------------------------------------------------
$body = '{"id":"evt_sig","type":"invoice.paid"}';
check('giltig signatur', krwh_verify_signature($body, sign($body, $secret, $now), $secret, $now));
check(
    'fel secret avvisas',
    !krwh_verify_signature($body, sign($body, 'whsec_fel000000000000000000000000', $now), $secret, $now)
);
check(
    'gammal timestamp avvisas',
    !krwh_verify_signature($body, sign($body, $secret, $now - 301), $secret, $now)
);
check(
    'timestamp inom tolerans godkänns',
    krwh_verify_signature($body, sign($body, $secret, $now - 300), $secret, $now)
);
check(
    'manipulerad body avvisas',
    !krwh_verify_signature($body . ' ', sign($body, $secret, $now), $secret, $now)
);
$multiV1 = 't=' . $now
    . ',v1=' . str_repeat('0', 64)
    . ',v1=' . hash_hmac('sha256', $now . '.' . $body, $secret);
check('flera v1, en giltig', krwh_verify_signature($body, $multiV1, $secret, $now));
check('saknad header avvisas', !krwh_verify_signature($body, null, $secret, $now));
check('tom secret avvisas', !krwh_verify_signature($body, sign($body, $secret, $now), '', $now));

// --- POST utan konfigurerad secret => 503, aldrig 200 ----------------------
[$code] = krwh_process_post($body, sign($body, $secret, $now), '', $dbPath, $now);
check('POST utan secret ger 503', $code === 503);

// --- POST med fel signatur => 400 ------------------------------------------
[$code] = krwh_process_post($body, 't=' . $now . ',v1=' . str_repeat('a', 64), $secret, $dbPath, $now);
check('POST med fel signatur ger 400', $code === 400);
[$code] = krwh_process_post($body, null, $secret, $dbPath, $now);
check('POST utan signatur ger 400', $code === 400);

// --- Prenumeration skapad => entitlement -----------------------------------
$subCreated = eventJson([
    'id' => 'evt_sub_created',
    'type' => 'customer.subscription.created',
    'created' => $now - 10,
    'livemode' => true,
    'data' => ['object' => [
        'id' => 'sub_123',
        'customer' => 'cus_123',
        'status' => 'trialing',
        'current_period_end' => $now + 14 * 86400,
        'items' => ['data' => [['price' => ['id' => 'price_pro', 'lookup_key' => 'pro']]]],
        'metadata' => ['keywords' => 'städ', 'lan' => 'stockholm'],
    ]],
]);
[$code, $payload] = krwh_process_post($subCreated, sign($subCreated, $secret, $now), $secret, $dbPath, $now);
check('subscription.created ger 200', $code === 200 && ($payload['received'] ?? false) === true);
check('första leveransen är inte duplikat', !isset($payload['duplicate']));

$db = krwh_db($dbPath);
$row = $db->query("SELECT * FROM entitlements WHERE subscription_id = 'sub_123'")->fetch();
check('entitlement skapad med status trialing', ($row['status'] ?? null) === 'trialing');
check('entitlement customer', ($row['customer_id'] ?? null) === 'cus_123');
check('entitlement plan från lookup_key', ($row['plan'] ?? null) === 'pro');
check(
    'entitlement current_period_end',
    (int) ($row['current_period_end'] ?? 0) === $now + 14 * 86400
);

$eventRow = $db->query("SELECT * FROM events WHERE event_id = 'evt_sub_created'")->fetch();
check('event loggat som processed', ($eventRow['status'] ?? null) === 'processed');
check('event livemode', (int) ($eventRow['livemode'] ?? 0) === 1);
check(
    'bara payload-hash sparas, inte payloaden',
    ($eventRow['payload_hash'] ?? null) === hash('sha256', $subCreated)
);

// --- Idempotens: samma event igen, ändrad status ska INTE slå igenom ------
$subCreatedAgain = eventJson([
    'id' => 'evt_sub_created',
    'type' => 'customer.subscription.created',
    'created' => $now - 10,
    'livemode' => true,
    'data' => ['object' => [
        'id' => 'sub_123',
        'customer' => 'cus_123',
        'status' => 'active',
    ]],
]);
[$code, $payload] = krwh_process_post(
    $subCreatedAgain,
    sign($subCreatedAgain, $secret, $now),
    $secret,
    $dbPath,
    $now
);
check('duplikat ger 200 duplicate:true', $code === 200 && ($payload['duplicate'] ?? false) === true);
$row = $db->query("SELECT * FROM entitlements WHERE subscription_id = 'sub_123'")->fetch();
check('duplikat bearbetas inte om', ($row['status'] ?? null) === 'trialing');
$count = (int) $db->query("SELECT COUNT(*) FROM events WHERE event_id = 'evt_sub_created'")->fetchColumn();
check('duplikat loggas inte dubbelt', $count === 1);

// --- Checkout completed: e-post bara som hash, status bevaras --------------
$checkout = eventJson([
    'id' => 'evt_checkout',
    'type' => 'checkout.session.completed',
    'created' => $now,
    'livemode' => true,
    'data' => ['object' => [
        'id' => 'cs_123',
        'customer' => 'cus_123',
        'subscription' => 'sub_123',
        'customer_details' => ['email' => 'Kund@Example.se'],
        'status' => 'complete',
    ]],
]);
[$code] = krwh_process_post($checkout, sign($checkout, $secret, $now), $secret, $dbPath, $now);
check('checkout.session.completed ger 200', $code === 200);
$row = $db->query("SELECT * FROM entitlements WHERE subscription_id = 'sub_123'")->fetch();
check(
    'e-post sparas bara som sha256-hash (gemener)',
    ($row['email_hash'] ?? null) === hash('sha256', 'kund@example.se')
);
check('checkout skriver inte över prenumerationsstatus', ($row['status'] ?? null) === 'trialing');

// Checkout för helt ny prenumeration skapar rad med checkout_completed.
$checkoutNew = eventJson([
    'id' => 'evt_checkout_new',
    'type' => 'checkout.session.completed',
    'created' => $now,
    'livemode' => false,
    'data' => ['object' => [
        'id' => 'cs_456',
        'customer' => 'cus_456',
        'subscription' => 'sub_456',
        'customer_email' => 'ny@example.se',
    ]],
]);
[$code] = krwh_process_post($checkoutNew, sign($checkoutNew, $secret, $now), $secret, $dbPath, $now);
$rowNew = $db->query("SELECT * FROM entitlements WHERE subscription_id = 'sub_456'")->fetch();
check('ny checkout skapar entitlement', $code === 200 && ($rowNew['status'] ?? null) === 'checkout_completed');

// --- Uppdaterad + raderad prenumeration ------------------------------------
$subUpdated = eventJson([
    'id' => 'evt_sub_updated',
    'type' => 'customer.subscription.updated',
    'created' => $now + 60,
    'livemode' => true,
    'data' => ['object' => [
        'id' => 'sub_123',
        'customer' => 'cus_123',
        'status' => 'active',
        'items' => ['data' => [[
            'current_period_end' => $now + 30 * 86400,
            'price' => ['id' => 'price_pro'],
        ]]],
    ]],
]);
[$code] = krwh_process_post($subUpdated, sign($subUpdated, $secret, $now), $secret, $dbPath, $now);
$row = $db->query("SELECT * FROM entitlements WHERE subscription_id = 'sub_123'")->fetch();
check('subscription.updated sätter active', $code === 200 && ($row['status'] ?? null) === 'active');
check(
    'current_period_end läses från items',
    (int) ($row['current_period_end'] ?? 0) === $now + 30 * 86400
);
check(
    'e-post-hash bevaras vid uppdatering utan e-post',
    ($row['email_hash'] ?? null) === hash('sha256', 'kund@example.se')
);

$subDeleted = eventJson([
    'id' => 'evt_sub_deleted',
    'type' => 'customer.subscription.deleted',
    'created' => $now + 120,
    'livemode' => true,
    'data' => ['object' => [
        'id' => 'sub_123',
        'customer' => 'cus_123',
        'status' => 'canceled',
    ]],
]);
[$code] = krwh_process_post($subDeleted, sign($subDeleted, $secret, $now), $secret, $dbPath, $now);
$row = $db->query("SELECT * FROM entitlements WHERE subscription_id = 'sub_123'")->fetch();
check('subscription.deleted sätter canceled', $code === 200 && ($row['status'] ?? null) === 'canceled');

// --- Faktura-event loggas med id:n, rör inte entitlement -------------------
$invoice = eventJson([
    'id' => 'evt_invoice_paid',
    'type' => 'invoice.paid',
    'created' => $now,
    'livemode' => true,
    'data' => ['object' => [
        'id' => 'in_123',
        'customer' => 'cus_123',
        'subscription' => 'sub_123',
    ]],
]);
[$code] = krwh_process_post($invoice, sign($invoice, $secret, $now), $secret, $dbPath, $now);
$eventRow = $db->query("SELECT * FROM events WHERE event_id = 'evt_invoice_paid'")->fetch();
check(
    'invoice.paid loggas med customer/subscription',
    $code === 200
        && ($eventRow['customer_id'] ?? null) === 'cus_123'
        && ($eventRow['subscription_id'] ?? null) === 'sub_123'
);

// --- Okänd eventtyp: logga + 200 -------------------------------------------
$unknown = eventJson([
    'id' => 'evt_unknown',
    'type' => 'payment_intent.succeeded',
    'created' => $now,
    'livemode' => true,
    'data' => ['object' => ['id' => 'pi_123', 'customer' => 'cus_123']],
]);
[$code, $payload] = krwh_process_post($unknown, sign($unknown, $secret, $now), $secret, $dbPath, $now);
$eventRow = $db->query("SELECT * FROM events WHERE event_id = 'evt_unknown'")->fetch();
check(
    'okänd typ ger 200 och loggas som ignored_unknown',
    $code === 200 && ($eventRow['status'] ?? null) === 'ignored_unknown'
);

// --- Signerad men trasig JSON => 400 ---------------------------------------
$broken = '{"id":';
[$code] = krwh_process_post($broken, sign($broken, $secret, $now), $secret, $dbPath, $now);
check('signerad trasig JSON ger 400', $code === 400);

// --- DB-fel => 500 så Stripe försöker igen ---------------------------------
$validBody = eventJson([
    'id' => 'evt_db_error',
    'type' => 'invoice.paid',
    'created' => $now,
    'livemode' => true,
    'data' => ['object' => ['id' => 'in_999']],
]);
[$code] = krwh_process_post(
    $validBody,
    sign($validBody, $secret, $now),
    $secret,
    $tmpDir . '/finns-inte/webhook-events.sqlite',
    $now
);
check('DB-fel ger 500', $code === 500);

// Städa temporära filer.
$db = null;
foreach (glob($tmpDir . '/*') ?: [] as $file) {
    @unlink($file);
}
@rmdir($tmpDir);

echo "\n$passed godkända, $failed underkända\n";
exit($failed === 0 ? 0 : 1);

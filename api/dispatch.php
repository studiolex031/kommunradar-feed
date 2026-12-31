<?php
/*
 * Kommunradar – morgon-dispatch på Simply.com (Fas 2, parallellkörning med Vercel).
 *
 * Ersätter på sikt Vercel Cron → dispatch/api/dispatch.py: Simply-cron kör
 * filen lokalt via PHP CLI (php .../api/dispatch.php) — lokal CLI-exekvering
 * är beviset, ingen Bearer behövs och ingen behöver känna cron-secretvärdet.
 * Alternativt kan vilken cron som helst anropa endpointen via HTTP med
 * "Authorization: Bearer <cron_secret>". Den startar dagens GitHub-workflows
 * via workflow_dispatch. GitHubs eget schema ligger kvar som reserv med gate-jobb.
 *
 * Idempotens per dag+workflow i SQLite gör parallellkörning Vercel+Simply säker:
 * andra anropet samma dag dispatchar inte igen (already_dispatched), om inte
 * ?force=1 med giltig secret. ?dry_run=1 listar bara.
 *
 * Hemligheter (cron_secret, gh_token) ligger i
 * kommunradar-private/dispatch-config.php UTANFÖR public_html, fallback
 * .dispatch-config.php bredvid filen bakom .htaccess-spärr – samma mönster
 * som api/stripe-webhook.php. Utan config dispatchas aldrig något.
 */
declare(strict_types=1);

const KRD_REPO = 'studiolex031/kommunradar-feed';
const KRD_EVERY_DAY = ['daily.yml'];
const KRD_WEEKDAYS = ['winner-leads.yml', 'outbound-vinnare.yml', 'social-daily.yml', 'x-daily.yml'];
const KRD_MONDAYS = ['weekly.yml', 'linkedin-network.yml'];

/** Override av sökvägar tillåts bara i CLI-testläge, aldrig via webben. */
function krd_override(string $constant, string $env): ?string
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

/** @return string[] */
function krd_config_paths(): array
{
    $override = krd_override('KRD_CONFIG_PATH', 'KRD_CONFIG_PATH');
    if ($override !== null) {
        return [$override];
    }
    return [
        dirname(__DIR__, 2) . '/kommunradar-private/dispatch-config.php',
        dirname(__DIR__) . '/kommunradar-private/dispatch-config.php',
        __DIR__ . '/.dispatch-config.php',
    ];
}

/** @return array{cron_secret:string,gh_token:string} tomma strängar om config saknas */
function krd_load_config(): array
{
    foreach (krd_config_paths() as $file) {
        if (!@is_readable($file)) {
            continue;
        }
        $config = include $file;
        if (is_array($config)) {
            return [
                'cron_secret' => isset($config['cron_secret']) && is_string($config['cron_secret'])
                    ? trim($config['cron_secret']) : '',
                'gh_token' => isset($config['gh_token']) && is_string($config['gh_token'])
                    ? trim($config['gh_token']) : '',
            ];
        }
    }
    return ['cron_secret' => '', 'gh_token' => ''];
}

function krd_db_path(): string
{
    $override = krd_override('KRD_DB_PATH', 'KRD_DB_PATH');
    if ($override !== null) {
        return $override;
    }
    foreach ([dirname(__DIR__, 2) . '/kommunradar-private', dirname(__DIR__) . '/kommunradar-private'] as $dir) {
        if (is_dir($dir) && is_writable($dir)) {
            return $dir . '/dispatch-state.sqlite';
        }
    }
    return __DIR__ . '/.dispatch-state.sqlite';
}

function krd_db(?string $path = null): PDO
{
    $db = new PDO('sqlite:' . ($path ?? krd_db_path()), null, null, [
        PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
        PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
    ]);
    $db->exec('PRAGMA journal_mode = WAL');
    $db->exec('PRAGMA busy_timeout = 5000');
    $db->exec(
        'CREATE TABLE IF NOT EXISTS dispatched (
            datum TEXT NOT NULL,
            workflow TEXT NOT NULL,
            status TEXT NOT NULL,
            http_status INTEGER,
            updated_at INTEGER NOT NULL,
            PRIMARY KEY (datum, workflow)
        )'
    );
    return $db;
}

/** Samma listor/daglogik som dispatch.py, svensk tid. @return string[] */
function krd_workflows_for(DateTimeImmutable $now): array
{
    $weekday = (int) $now->format('N'); // 1=måndag … 7=söndag
    $workflows = KRD_EVERY_DAY;
    if ($weekday < 6) {
        $workflows = array_merge($workflows, KRD_WEEKDAYS);
    }
    if ($weekday === 1) {
        $workflows = array_merge($workflows, KRD_MONDAYS);
    }
    return $workflows;
}

function krd_stockholm_now(): DateTimeImmutable
{
    return new DateTimeImmutable('now', new DateTimeZone('Europe/Stockholm'));
}

/** Riktig HTTP-transport mot GitHub API. Returnerar HTTP-status (0 vid nätverksfel). */
function krd_github_dispatch(string $workflow, string $token): int
{
    if (!extension_loaded('curl')) {
        return 0;
    }
    $ch = curl_init('https://api.github.com/repos/' . KRD_REPO . '/actions/workflows/' . $workflow . '/dispatches');
    curl_setopt_array($ch, [
        CURLOPT_POST => true,
        CURLOPT_POSTFIELDS => json_encode(['ref' => 'main']),
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_TIMEOUT => 10,
        CURLOPT_CONNECTTIMEOUT => 5,
        CURLOPT_HTTPHEADER => [
            'Authorization: Bearer ' . $token,
            'Accept: application/vnd.github+json',
            'X-GitHub-Api-Version: 2022-11-28',
            'Content-Type: application/json',
            'User-Agent: kommunradar-dispatch',
        ],
    ]);
    curl_exec($ch);
    $status = (int) curl_getinfo($ch, CURLINFO_RESPONSE_CODE);
    curl_close($ch);
    return $status;
}

/** @return array<string,mixed> health utan hemliga värden */
function krd_health(?array $config = null): array
{
    $config ??= krd_load_config();
    return [
        'ok' => true,
        'configured' => ($config['cron_secret'] ?? '') !== '' && ($config['gh_token'] ?? '') !== '',
        'token_configured' => ($config['gh_token'] ?? '') !== '',
    ];
}

/**
 * Hela logiken utan HTTP, testbar i CLI.
 *
 * @param array<string,mixed> $query
 * @param array{cron_secret?:string,gh_token?:string} $config
 * @param null|callable(string,string):int $transport
 * @return array{0:int,1:array<string,mixed>}
 */
function krd_process(
    array $query,
    ?string $authHeader,
    array $config,
    ?string $dbPath = null,
    ?callable $transport = null,
    ?DateTimeImmutable $now = null,
    bool $cliLocal = false
): array {
    $cronSecret = (string) ($config['cron_secret'] ?? '');
    $ghToken = (string) ($config['gh_token'] ?? '');
    // Lokal CLI-exekvering på servern (cron) är beviset i sig och kräver
    // ingen Bearer. $cliLocal sätts bara av CLI-ingången nedan, aldrig av
    // webbvägen. gh_token krävs fortfarande för att dispatcha.
    if (!$cliLocal) {
        if ($cronSecret === '') {
            return [503, ['error' => 'dispatch_not_configured']];
        }
        $provided = '';
        if (is_string($authHeader) && preg_match('/^Bearer\s+(.+)$/', trim($authHeader), $m)) {
            $provided = trim($m[1]);
        }
        if ($provided === '' || !hash_equals($cronSecret, $provided)) {
            return [401, ['error' => 'unauthorized']];
        }
    }

    $now ??= krd_stockholm_now();
    $datum = $now->format('Y-m-d');
    $workflows = krd_workflows_for($now);
    $dryRun = !empty($query['dry_run']);
    $force = !empty($query['force']);

    if ($cliLocal && $ghToken === '') {
        // CLI utan config ska ge fel även vid --dry-run, så ett trasigt
        // cron-jobb syns i loggen i stället för att se friskt ut.
        return [503, ['error' => 'github_token_not_configured']];
    }
    if ($dryRun) {
        return [200, ['datum' => $datum, 'dry_run' => true, 'workflows' => $workflows]];
    }
    if ($ghToken === '') {
        return [503, ['error' => 'github_token_not_configured']];
    }
    $transport ??= 'krd_github_dispatch';

    try {
        $db = krd_db($dbPath);
    } catch (Throwable) {
        // Utan idempotenslagring dispatchar vi inte alls – hellre missad
        // dispatch (GitHubs schema/gate är reserv) än dubbelutskick.
        return [500, ['error' => 'storage_error']];
    }

    $resultat = [];
    $allOk = true;
    foreach ($workflows as $workflow) {
        if (!$force) {
            $stmt = $db->prepare('SELECT status FROM dispatched WHERE datum = ? AND workflow = ?');
            $stmt->execute([$datum, $workflow]);
            $existing = $stmt->fetch();
            if ($existing && $existing['status'] === 'dispatched') {
                $resultat[$workflow] = 'already_dispatched';
                continue;
            }
        }
        $status = (int) $transport($workflow, $ghToken);
        $ok = $status === 204;
        $allOk = $allOk && $ok;
        $resultat[$workflow] = $status;
        $db->prepare(
            'INSERT INTO dispatched (datum, workflow, status, http_status, updated_at)
             VALUES (?, ?, ?, ?, ?)
             ON CONFLICT(datum, workflow) DO UPDATE SET
                status = excluded.status, http_status = excluded.http_status,
                updated_at = excluded.updated_at'
        )->execute([$datum, $workflow, $ok ? 'dispatched' : 'failed', $status, time()]);
    }
    return [$allOk ? 200 : 502, ['datum' => $datum, 'resultat' => $resultat]];
}

function krd_main(): void
{
    header('Content-Type: application/json; charset=utf-8');
    header('Cache-Control: no-store, max-age=0');
    header('X-Content-Type-Options: nosniff');

    if (isset($_GET['health'])) {
        echo json_encode(krd_health(), JSON_UNESCAPED_SLASHES);
        return;
    }
    $auth = $_SERVER['HTTP_AUTHORIZATION'] ?? null;
    // Vissa delade hostingar stripar Authorization; REDIRECT_-varianten är reserv.
    if (!is_string($auth) || $auth === '') {
        $auth = $_SERVER['REDIRECT_HTTP_AUTHORIZATION'] ?? null;
    }
    [$status, $payload] = krd_process(
        $_GET,
        is_string($auth) ? $auth : null,
        krd_load_config()
    );
    http_response_code($status);
    echo json_encode($payload, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
}

/**
 * CLI-ingång för Simply-cron: php api/dispatch.php [--dry-run] [--force]
 * Skriver JSON till stdout. Exit 0 vid ok/already/dry-run, 1 vid fel/utan config.
 *
 * @param string[] $argv
 */
function krd_cli_main(array $argv): int
{
    $query = [];
    foreach (array_slice($argv, 1) as $arg) {
        if ($arg === '--dry-run') {
            $query['dry_run'] = '1';
        } elseif ($arg === '--force') {
            $query['force'] = '1';
        } else {
            echo json_encode(['error' => 'unknown_argument', 'argument' => $arg],
                JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES) . PHP_EOL;
            return 1;
        }
    }
    [$status, $payload] = krd_process($query, null, krd_load_config(), null, null, null, true);
    echo json_encode($payload, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES) . PHP_EOL;
    return $status === 200 ? 0 : 1;
}

if (PHP_SAPI === 'cli' && realpath($argv[0] ?? '') === __FILE__) {
    exit(krd_cli_main($argv));
}
if (PHP_SAPI !== 'cli' && realpath($_SERVER['SCRIPT_FILENAME'] ?? '') === __FILE__) {
    krd_main();
}

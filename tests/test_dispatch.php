<?php
/* Tester för api/dispatch.php – kör: php tests/test_dispatch.php */
declare(strict_types=1);

require dirname(__DIR__) . '/api/dispatch.php';

$passed = 0;
$failed = 0;
function check(string $name, bool $cond): void
{
    global $passed, $failed;
    if ($cond) {
        $passed++;
        echo "ok   $name\n";
    } else {
        $failed++;
        echo "FAIL $name\n";
    }
}

$tz = new DateTimeZone('Europe/Stockholm');
$monday = new DateTimeImmutable('2026-12-28 06:00', $tz);   // måndag
$tuesday = new DateTimeImmutable('2026-12-29 06:00', $tz);  // tisdag
$saturday = new DateTimeImmutable('2027-01-02 06:00', $tz); // lördag
$sunday = new DateTimeImmutable('2027-01-03 06:00', $tz);   // söndag

check('måndag: daily+vardag+måndag (7)', krd_workflows_for($monday) === [
    'daily.yml', 'winner-leads.yml', 'outbound-vinnare.yml', 'social-daily.yml',
    'x-daily.yml', 'weekly.yml', 'linkedin-network.yml',
]);
check('tisdag: daily+vardag (5)', krd_workflows_for($tuesday) === [
    'daily.yml', 'winner-leads.yml', 'outbound-vinnare.yml', 'social-daily.yml', 'x-daily.yml',
]);
check('lördag: bara daily', krd_workflows_for($saturday) === ['daily.yml']);
check('söndag: bara daily', krd_workflows_for($sunday) === ['daily.yml']);

$config = ['cron_secret' => 'test-secret-value', 'gh_token' => 'test-token-value'];
$dbPath = sys_get_temp_dir() . '/krd-test-' . bin2hex(random_bytes(4)) . '.sqlite';
$calls = [];
$okTransport = function (string $wf, string $token) use (&$calls): int {
    $calls[] = $wf;
    return 204;
};

// Health läcker inget
$health = krd_health($config);
check('health configured/token true', $health['configured'] === true && $health['token_configured'] === true);
check('health utan hemligheter', !str_contains(json_encode($health), 'test-secret')
    && !str_contains(json_encode($health), 'test-token'));
check('health utan config', krd_health(['cron_secret' => '', 'gh_token' => ''])['configured'] === false);

// Auth
[$s] = krd_process([], null, $config, $dbPath, $okTransport, $tuesday);
check('utan Authorization => 401', $s === 401);
[$s] = krd_process([], 'Bearer fel', $config, $dbPath, $okTransport, $tuesday);
check('fel secret => 401', $s === 401);
[$s] = krd_process([], 'Bearer test-secret-value', ['cron_secret' => '', 'gh_token' => 'x'], $dbPath, $okTransport, $tuesday);
check('utan cron_secret i config => 503', $s === 503);
check('inget dispatchat vid authfel', $calls === []);

// Dry run
[$s, $p] = krd_process(['dry_run' => '1'], 'Bearer test-secret-value', $config, $dbPath, $okTransport, $monday);
check('dry_run 200 + måndagslista', $s === 200 && count($p['workflows']) === 7);
check('dry_run dispatchar inget', $calls === []);

// Riktig dispatch + idempotens
[$s, $p] = krd_process([], 'Bearer test-secret-value', $config, $dbPath, $okTransport, $tuesday);
check('dispatch tisdag 200, alla 204', $s === 200 && array_values($p['resultat']) === [204, 204, 204, 204, 204]);
check('5 anrop till GitHub', count($calls) === 5);
[$s, $p] = krd_process([], 'Bearer test-secret-value', $config, $dbPath, $okTransport, $tuesday);
check('andra anropet samma dag: already_dispatched', $s === 200
    && array_values($p['resultat']) === array_fill(0, 5, 'already_dispatched'));
check('andra anropet dispatchar inte igen', count($calls) === 5);
[$s] = krd_process(['force' => '1'], 'Bearer test-secret-value', $config, $dbPath, $okTransport, $tuesday);
check('force dispatchar igen', $s === 200 && count($calls) === 10);

// Nästa dag dispatchar på nytt
[$s] = krd_process([], 'Bearer test-secret-value', $config, $dbPath, $okTransport, $tuesday->modify('+1 day'));
check('nästa dag dispatchar igen', $s === 200 && count($calls) === 15);

// Felstatus från GitHub => 502, och misslyckad får försökas igen (inte already)
$failDb = sys_get_temp_dir() . '/krd-test-' . bin2hex(random_bytes(4)) . '.sqlite';
$failCalls = 0;
$failTransport = function (string $wf, string $token) use (&$failCalls): int {
    $failCalls++;
    return $wf === 'daily.yml' ? 404 : 204;
};
[$s, $p] = krd_process([], 'Bearer test-secret-value', $config, $failDb, $failTransport, $saturday);
check('GitHub-fel => 502 med status per workflow', $s === 502 && $p['resultat']['daily.yml'] === 404);
[$s] = krd_process([], 'Bearer test-secret-value', $config, $failDb, $failTransport, $saturday);
check('misslyckad dispatch försöks igen', $s === 502 && $failCalls === 2);

// Saknad gh_token efter giltig auth => 503, inget dispatchat
[$s] = krd_process([], 'Bearer test-secret-value', ['cron_secret' => 'test-secret-value', 'gh_token' => ''], $dbPath, $okTransport, $tuesday);
check('utan gh_token => 503', $s === 503);

// DB-fel => 500, inget dispatchat (idempotens först)
$before = count($calls);
[$s] = krd_process([], 'Bearer test-secret-value', $config, '/nonexistent-dir-xyz/db.sqlite', $okTransport, $tuesday);
check('DB-fel => 500 utan dispatch', $s === 500 && count($calls) === $before);

// CLI-läge (Simply-cron): lokal exekvering utan Bearer, via subprocess.
$dispatchPhp = dirname(__DIR__) . '/api/dispatch.php';
$cliConfig = sys_get_temp_dir() . '/krd-cli-config-' . bin2hex(random_bytes(4)) . '.php';
$cliDb = sys_get_temp_dir() . '/krd-cli-' . bin2hex(random_bytes(4)) . '.sqlite';
file_put_contents($cliConfig, "<?php return ['cron_secret' => 'cli-test-secret', 'gh_token' => 'cli-test-token'];");
$runCli = function (array $args, array $env) use ($dispatchPhp): array {
    $cmd = 'env ' . implode(' ', array_map(
        fn ($k, $v) => escapeshellarg("$k=$v"),
        array_keys($env),
        array_values($env)
    )) . ' ' . escapeshellarg(PHP_BINARY) . ' ' . escapeshellarg($dispatchPhp)
        . ($args ? ' ' . implode(' ', array_map('escapeshellarg', $args)) : '') . ' 2>/dev/null';
    exec($cmd, $out, $code);
    return [$code, json_decode(implode("\n", $out), true)];
};

[$code, $p] = $runCli(['--dry-run'], ['KRD_CONFIG_PATH' => $cliConfig, 'KRD_DB_PATH' => $cliDb]);
check('CLI --dry-run exit 0 + dry_run-lista', $code === 0 && ($p['dry_run'] ?? false) === true
    && !empty($p['workflows']));
check('CLI --dry-run dispatchar inget (ingen state-db)', !file_exists($cliDb));
[$code, $p] = $runCli(['--dry-run', '--force'], ['KRD_CONFIG_PATH' => $cliConfig, 'KRD_DB_PATH' => $cliDb]);
check('CLI --dry-run --force exit 0, fortfarande inget dispatchat', $code === 0 && !file_exists($cliDb));
[$code, $p] = $runCli([], ['KRD_CONFIG_PATH' => '/nonexistent-krd-config.php', 'KRD_DB_PATH' => $cliDb]);
check('CLI utan config exit 1', $code === 1 && ($p['error'] ?? '') === 'github_token_not_configured');
[$code] = $runCli(['--dry-run'], ['KRD_CONFIG_PATH' => '/nonexistent-krd-config.php', 'KRD_DB_PATH' => $cliDb]);
check('CLI --dry-run utan config exit 1', $code === 1);
[$code] = $runCli(['--bogus'], ['KRD_CONFIG_PATH' => $cliConfig, 'KRD_DB_PATH' => $cliDb]);
check('CLI okänd flagga exit 1', $code === 1);
@unlink($cliConfig);
@unlink($cliDb);

// Webb-auth oförändrad: cliLocal får aldrig slå igenom utan Bearer på webbvägen.
[$s] = krd_process([], null, $config, $dbPath, $okTransport, $tuesday);
check('webbväg utan Bearer fortfarande 401', $s === 401);
[$s] = krd_process([], null, ['cron_secret' => '', 'gh_token' => 'x'], $dbPath, $okTransport, $tuesday);
check('webbväg utan cron_secret fortfarande 503', $s === 503);

@unlink($dbPath);
@unlink($dbPath . '-wal');
@unlink($dbPath . '-shm');
@unlink($failDb);
@unlink($failDb . '-wal');
@unlink($failDb . '-shm');

echo "\n$passed godkända, $failed underkända\n";
exit($failed === 0 ? 0 : 1);

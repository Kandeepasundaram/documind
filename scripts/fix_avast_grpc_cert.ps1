# Fixes gRPC/Gemini SSL_ERROR_SSL CERTIFICATE_VERIFY_FAILED handshake failures caused by
# Avast (or similar antivirus TLS-scanning) intercepting HTTPS with its own self-signed root
# certificate. Python's grpc dependency (used by google-generativeai) ships its own bundled
# CA roots and ignores the Windows trust store, so it never sees Avast's interception root.
#
# This exports every certificate from the Windows LocalMachine\Root store, appends it to
# certifi's CA bundle, and writes the result to certs/combined_ca_bundle.pem. Point grpc at
# it via the GRPC_DEFAULT_SSL_ROOTS_FILE_PATH env var (see README's Troubleshooting section).
#
# Safe to re-run any time (e.g. after Avast rotates its root, or certifi updates) — it always
# regenerates the file from scratch.

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$certsDir = Join-Path $repoRoot 'certs'
$outFile = Join-Path $certsDir 'combined_ca_bundle.pem'

New-Item -ItemType Directory -Force -Path $certsDir | Out-Null

$certifiCandidates = @(
    (Join-Path $repoRoot '.venv\Lib\site-packages\certifi\cacert.pem'),
    (Join-Path $repoRoot 'venv\Lib\site-packages\certifi\cacert.pem')
)
$certifiPath = $certifiCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $certifiPath) {
    throw "Could not find certifi's cacert.pem under .venv or venv. Activate your virtualenv and 'pip install certifi' first."
}

Copy-Item $certifiPath $outFile -Force

$certs = Get-ChildItem -Path Cert:\LocalMachine\Root
foreach ($cert in $certs) {
    $b64 = [Convert]::ToBase64String($cert.RawData, 'InsertLineBreaks')
    Add-Content -Path $outFile -Value "`n-----BEGIN CERTIFICATE-----`n$b64`n-----END CERTIFICATE-----"
}

Write-Output "Wrote $outFile ($($certs.Count) system root certs appended to certifi's bundle)."
Write-Output ""
Write-Output "Add this to your .env, then restart the backend:"
Write-Output "GRPC_DEFAULT_SSL_ROOTS_FILE_PATH=$outFile"

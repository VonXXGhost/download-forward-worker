param(
    [string]$WorkerPort = "8787",
    [string]$FilePort = "8765"
)

Write-Host "=== download-forward-worker 本地测试 ===" -ForegroundColor Cyan

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path

# Start file server in background
$fileServer = Start-Job -ScriptBlock {
    param($dir, $port)
    Set-Location $dir
    python -m http.server $port --bind 127.0.0.1
} -ArgumentList "$ProjectRoot\test-files", $FilePort

Start-Sleep 1

# Start wrangler dev in background
$wrangler = Start-Job -ScriptBlock {
    param($dir)
    Set-Location $dir
    npx wrangler dev --port 8787 --ip 127.0.0.1
} -ArgumentList $ProjectRoot

Write-Host "Waiting for wrangler to start..." -ForegroundColor Yellow
Start-Sleep 5

# Run Python test
Write-Host "`nRunning Python tests..." -ForegroundColor Green
python "$ProjectRoot\test_local.py"

# Cleanup
Write-Host "`nCleaning up..." -ForegroundColor Cyan
Stop-Job $wrangler -ErrorAction SilentlyContinue
Stop-Job $fileServer -ErrorAction SilentlyContinue
Remove-Job $wrangler -ErrorAction SilentlyContinue
Remove-Job $fileServer -ErrorAction SilentlyContinue

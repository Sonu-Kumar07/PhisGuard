# PhisGuard PowerShell Startup Script
Write-Host "===================================================" -ForegroundColor Cyan
Write-Host "            Starting PhisGuard Web Server           " -ForegroundColor Green
Write-Host "===================================================" -ForegroundColor Cyan
Write-Host "Dashboard URL: http://localhost:5000`n" -ForegroundColor Yellow

Set-Location "S:\Phisgaurd Project"
python cli.py serve --port 5000

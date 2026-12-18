# Start the API on http://127.0.0.1:8001 (override with RAHYX6G_API_HOST / RAHYX6G_API_PORT).
Set-Location (Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) "backend")
python api.py

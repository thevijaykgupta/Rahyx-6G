# Start the dashboard on http://localhost:8081 (API address: VITE_API_URL, default http://localhost:8001).
Set-Location (Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) "frontend")
npm run dev

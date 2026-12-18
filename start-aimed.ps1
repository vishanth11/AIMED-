param([switch]$NoBrowser)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
$npmCommand = Get-Command npm.cmd -ErrorAction SilentlyContinue
$logDir = Join-Path $env:TEMP 'aimed-local-run'
New-Item -ItemType Directory -Path $logDir -Force | Out-Null

foreach ($path in @($python, (Join-Path $root 'aimed-frontend\node_modules\vite\bin\vite.js'))) {
    if (-not (Test-Path -LiteralPath $path)) { throw "Required runtime or frontend dependency missing: $path" }
}
if (-not $npmCommand) { throw 'Node.js and npm are required. Install a supported Node.js LTS release, then run npm.cmd ci in aimed-frontend.' }

$services = @(
    @{ Name = 'Backend'; Port = 8000; Url = 'http://127.0.0.1:8000/health'; Exe = $python; Args = '-m uvicorn backend.app:app --host 127.0.0.1 --port 8000'; Dir = $root },
    @{ Name = 'Streamlit'; Port = 8501; Url = 'http://127.0.0.1:8501/'; Exe = $python; Args = '-m streamlit run app.py --server.headless true --server.address 127.0.0.1 --server.port 8501'; Dir = $root },
    @{ Name = 'Frontend'; Port = 5173; Url = 'http://127.0.0.1:5173/'; Exe = $env:ComSpec; Args = '/d /s /c "npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort"'; Dir = (Join-Path $root 'aimed-frontend') }
)

foreach ($service in $services) {
    $listener = Get-NetTCPConnection -LocalPort $service.Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $listener) {
        $outLog = Join-Path $logDir ("{0}.out.log" -f $service.Name.ToLowerInvariant())
        $errLog = Join-Path $logDir ("{0}.err.log" -f $service.Name.ToLowerInvariant())
        $process = Start-Process -FilePath $service.Exe -ArgumentList $service.Args -WorkingDirectory $service.Dir -WindowStyle Hidden -RedirectStandardOutput $outLog -RedirectStandardError $errLog -PassThru
        Write-Output ("Started {0} (PID {1})" -f $service.Name, $process.Id)
    } else {
        Write-Output ("{0} already has a listener on port {1} (PID {2})" -f $service.Name, $service.Port, $listener.OwningProcess)
    }
}

foreach ($service in $services) {
    $reachable = $false
    for ($attempt = 0; $attempt -lt 20; $attempt++) {
        try {
            $response = Invoke-WebRequest -Uri $service.Url -TimeoutSec 2 -UseBasicParsing
            if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 500) { $reachable = $true; break }
        } catch { Start-Sleep -Milliseconds 500 }
    }
    if ($reachable) { Write-Output ("Ready: {0} at {1}" -f $service.Name, $service.Url) }
    else { Write-Warning ("{0} listener did not answer at {1}. Check logs in {2}." -f $service.Name, $service.Url, $logDir) }
}

if (-not $NoBrowser) { Start-Process 'http://127.0.0.1:5173/#/discovery' }

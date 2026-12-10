<#
VORTEX-ALFA-3 Paper-Live Ablation 15m Pilot Launcher (V1.2, PowerShell 5.1)
Arms: M0_GEN2_SV | M1_ANTILOSS_SV | M2_GREEN_OPT_SV | M3_ANTILOSS_SPRT_BOUNDED
Outputs:
  - data_local/pilot_events.jsonl
  - data_local/pilot_summary.json
  - data_local/pilot_trades.jsonl
Live Web UI command:
  python scripts/vortex_paper_ablation_web.py --port 8793 --summary-json data_local/pilot_summary.json --events-jsonl data_local/pilot_events.jsonl --trades-jsonl data_local/pilot_trades.jsonl
#>
param(
    [int]$MaxSecs = 900,
    [double]$RttMs = 4.0,
    [int]$PulseSecs = 30,
    [int]$Port = 8793
)

$ErrorActionPreference = "Stop"
$env:CARGO_BUILD_JOBS = "2"

$exePath = "target\release\vortex-alfa.exe"
if (-not (Test-Path $exePath)) {
    Write-Output "[build] Building release binary ($exePath)..."
    cargo build --release --bin vortex-alfa
    if ($LASTEXITCODE -ne 0) {
        Write-Error "cargo build --release failed with exit code $LASTEXITCODE"
        exit $LASTEXITCODE
    }
}

if (-not (Test-Path "data_local")) {
    New-Item -ItemType Directory -Path "data_local" | Out-Null
}

$rttStr = $RttMs.ToString([System.Globalization.CultureInfo]::InvariantCulture)
$feederCmd = "python scripts/live_feeder_bybit.py --max-secs $MaxSecs"
$engineCmd = ".\target\release\vortex-alfa.exe paper-live-ablation --input - --rtt-ms $rttStr --pulse-secs $PulseSecs --out-jsonl data_local/pilot_events.jsonl --summary-json data_local/pilot_summary.json --trades-jsonl data_local/pilot_trades.jsonl"

Write-Output "[dashboard] To launch the live web UI in another PowerShell terminal:"
Write-Output "  python scripts/vortex_paper_ablation_web.py --port $Port --summary-json data_local/pilot_summary.json --events-jsonl data_local/pilot_events.jsonl --trades-jsonl data_local/pilot_trades.jsonl"
Write-Output "[pilot] Running exact command:"
Write-Output "  $feederCmd | $engineCmd"

$ErrorActionPreference = "Continue"
python scripts/live_feeder_bybit.py --max-secs $MaxSecs | .\target\release\vortex-alfa.exe paper-live-ablation --input - --rtt-ms $rttStr --pulse-secs $PulseSecs --out-jsonl data_local/pilot_events.jsonl --summary-json data_local/pilot_summary.json --trades-jsonl data_local/pilot_trades.jsonl
$pipeExit = $LASTEXITCODE
if ($pipeExit -ne 0) {
    Write-Error "paper-live-ablation pipeline exited with code $pipeExit"
    exit $pipeExit
}

Write-Output "[pilot] Completed cleanly. Events -> data_local/pilot_events.jsonl | Trades -> data_local/pilot_trades.jsonl | Summary -> data_local/pilot_summary.json"

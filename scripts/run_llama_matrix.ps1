param(
  [Parameter(Mandatory)][string]$ModelPath,
  [string]$LlamaServerExe = (Join-Path $HOME '.unsloth\llama.cpp\build\bin\Release\llama-server.exe'),
  [string]$BenchScript = (Join-Path $PSScriptRoot 'bench_llama_server.py'),
  [int]$Port = 8080
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$ModelPath = (Resolve-Path -LiteralPath $ModelPath).Path
$LlamaServerExe = (Resolve-Path -LiteralPath $LlamaServerExe).Path
$BenchScript = (Resolve-Path -LiteralPath $BenchScript).Path
$rawDir = Join-Path $root "results\raw"
New-Item -ItemType Directory -Force -Path $rawDir | Out-Null
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$matrixLog = Join-Path $rawDir ("llama-matrix-" + $stamp + ".txt")

$configs = @(
  @{ Name = "baseline"; Extra = @("--flash-attn","on","--cache-type-k","q8_0","--cache-type-v","q8_0","--spec-type","draft-mtp","--spec-draft-n-max","4") },
  @{ Name = "ot_cpu"; Extra = @("--flash-attn","on","--cache-type-k","q8_0","--cache-type-v","q8_0","--spec-type","draft-mtp","--spec-draft-n-max","4","-ot","per_layer_token_embd=CPU") },
  @{ Name = "load_mode_none"; Extra = @("--flash-attn","on","--cache-type-k","q8_0","--cache-type-v","q8_0","--spec-type","draft-mtp","--spec-draft-n-max","4","--load-mode","none") },
  @{ Name = "load_mode_mlock"; Extra = @("--flash-attn","on","--cache-type-k","q8_0","--cache-type-v","q8_0","--spec-type","draft-mtp","--spec-draft-n-max","4","--load-mode","mlock") },
  @{ Name = "kv_q8_q4"; Extra = @("--flash-attn","on","--cache-type-k","q8_0","--cache-type-v","q4_0","--spec-type","draft-mtp","--spec-draft-n-max","4","-ot","per_layer_token_embd=CPU") }
)

function Wait-Health {
  param([int]$Port,[int]$TimeoutSec=220)
  $deadline = (Get-Date).AddSeconds($TimeoutSec)
  while ((Get-Date) -lt $deadline) {
    try {
      $r = Invoke-WebRequest -Uri ("http://127.0.0.1:" + $Port + "/health") -UseBasicParsing -TimeoutSec 2
      if ($r.StatusCode -eq 200) { return $true }
    } catch {}
    Start-Sleep -Seconds 2
  }
  return $false
}

foreach ($cfg in $configs) {
  "CONFIG $($cfg.Name)" | Tee-Object -FilePath $matrixLog -Append
  $args = @(
    "-m", "`"$ModelPath`"",
    "--host", "127.0.0.1",
    "--port", "$Port",
    "--parallel", "1",
    "--jinja",
    "-c", "32768",
    "-b", "2048",
    "-ub", "2048",
    "-ngl", "999",
    "--metrics"
  ) + $cfg.Extra
  $outLog = Join-Path $rawDir ("llama-server-" + $cfg.Name + "-" + $stamp + ".out.log")
  $errLog = Join-Path $rawDir ("llama-server-" + $cfg.Name + "-" + $stamp + ".err.log")
  $p = Start-Process -FilePath $LlamaServerExe -ArgumentList $args -RedirectStandardOutput $outLog -RedirectStandardError $errLog -PassThru -WindowStyle Hidden
  try {
    if (-not (Wait-Health -Port $Port -TimeoutSec 260)) {
      "HEALTH_FAIL $($cfg.Name)" | Tee-Object -FilePath $matrixLog -Append
      continue
    }
    $env:LLAMA_SERVER_HOST = "http://127.0.0.1:$Port"
    $benchOut = py -3 $BenchScript 2>&1
    $benchOut | Tee-Object -FilePath $matrixLog -Append | Out-Null
  } finally {
    try { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue } catch {}
    Start-Sleep -Seconds 2
  }
}

"MATRIX_LOG $matrixLog"

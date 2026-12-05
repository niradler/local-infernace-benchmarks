param(
    [string]$ModelDir = (Join-Path $HOME 'models\Qwen4-35B-A3B-GGUF'),
    [string]$LlamaServerExe,
    [ValidateRange(1024, 65535)][int]$Port = 8084,
    [ValidateRange(4096, 1048576)][int]$Ctx = 262144,
    [ValidateRange(128, 4096)][int]$Batch = 1024,
    [ValidateRange(128, 4096)][int]$UBatch = 512,
    [ValidateSet('q4_0', 'q8_0', 'f16')][string]$CacheK = 'q4_0',
    [ValidateSet('q4_0', 'q8_0', 'f16')][string]$CacheV = 'q4_0',
    [ValidateRange(256, 8192)][int]$VramMarginMiB = 1024,
    [ValidateRange(0, 40)][int]$CpuExpertLayers = 4,
    [string]$ApiKeyFile,
    [switch]$Mtp,
    [ValidateRange(1, 8)][int]$DraftMax = 2,
    [switch]$ResidentEngram,
    [switch]$Vision,
    [switch]$Detached,
    [switch]$PrintConfig
)

$ErrorActionPreference = 'Stop'
if ($UBatch -gt $Batch) { throw 'UBatch must be at most Batch.' }
if (!$LlamaServerExe) {
    $standalone = Join-Path $env:LOCALAPPDATA 'LocalInferenceBenchmarks\llama-8c5da94e7\llama-server.exe'
    if (Test-Path -LiteralPath $standalone -PathType Leaf) { $LlamaServerExe = $standalone }
    else { $LlamaServerExe = Join-Path $HOME '.unsloth\llama.cpp\build\bin\Release\llama-server.exe' }
}
$server = (Get-Item -LiteralPath $LlamaServerExe).FullName
$runtimeDir = Split-Path -Parent $server
$torch = Join-Path $HOME '.unsloth\studio\unsloth_studio\Lib\site-packages\torch\lib'
$env:PATH = "$runtimeDir;$torch;$env:PATH"

$names = @(
    'UD-IQ4_XS\Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf'
    'UD-IQ4_XS\Qwen4-35B-A3B-UD-IQ4_XS-00002-of-00002.gguf'
    'mmproj-F16.gguf'
)
$sizes = @(20516282464, 11520258240, 899283200)
$paths = for ($i = 0; $i -lt (2 + [int]$Vision.IsPresent); $i++) {
    $path = Join-Path $ModelDir $names[$i]
    $file = Get-Item -LiteralPath $path
    if ($file.Length -ne $sizes[$i]) { throw "Unexpected file size for $path. Run fetch_qwen4.py to verify the checkpoint." }
    $file.FullName
}

$launch = @(
    '-m', $paths[0], '--host', '127.0.0.1', '--port', "$Port", '--alias', 'qwen4-iq4-xs',
    '-c', "$Ctx", '--parallel', '1', '--fit', 'on', '--fit-ctx', "$Ctx",
    '--fit-target', "$VramMarginMiB", '-b', "$Batch", '-ub', "$UBatch",
    '-ot', 'per_layer_token_embd=CPU', '--flash-attn', 'on', '-ctk', $CacheK, '-ctv', $CacheV,
    '--no-context-shift', '--jinja', '--cors-origins', 'localhost'
)
if ($ApiKeyFile) { $launch += @('--api-key-file', (Get-Item -LiteralPath $ApiKeyFile).FullName) }
if ($CpuExpertLayers) { $launch += @('--n-cpu-moe', "$CpuExpertLayers") }
if ($Vision) { $launch += @('--mmproj', $paths[2]) }
if (!$ResidentEngram) { $launch += @('--load-mode', 'mmap', '--lazy-mode', 'on') }
else { $launch += @('--lazy-mode', 'off') }
if ($Mtp) { $launch += @('--spec-type', 'draft-mtp', '--spec-draft-n-max', "$DraftMax") }
else { $launch += @('--spec-type', 'none') }

if ($PrintConfig) {
    & $server --version
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    @{ executable = $server; arguments = $launch } | ConvertTo-Json
    return
}
if ($Detached) {
    $logs = New-Item -ItemType Directory -Force -Path (Join-Path $PSScriptRoot '../../results/raw')
    $stamp = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
    $outLog = Join-Path $logs.FullName "qwen4-$Port-$stamp.out.log"
    $errLog = Join-Path $logs.FullName "qwen4-$Port-$stamp.err.log"
    $quoted = $launch | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }
    $start = @{
        FilePath = $server; ArgumentList = $quoted; WindowStyle = 'Hidden'; PassThru = $true
        RedirectStandardOutput = $outLog; RedirectStandardError = $errLog
    }
    $process = Start-Process @start
    @{ pid = $process.Id; health = "http://127.0.0.1:$Port/health"; stderr = $errLog; stdout = $outLog } |
        ConvertTo-Json
    return
}
& $server @launch
exit $LASTEXITCODE

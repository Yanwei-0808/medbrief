$ErrorActionPreference = 'Stop'
$env:MEDBRIEF_PROVIDER = 'compatible'
$env:MEDBRIEF_API_BASE = 'https://api.scnet.cn/api/llm/v1'
$env:PORT = '8014'
$env:PYTHONUTF8 = '1'
$repo = $PSScriptRoot
$python = Join-Path $repo '.venv\Scripts\python.exe'

try {
    $secret = Read-Host 'Enter your SCNet API key' -AsSecureString
    $env:MEDBRIEF_API_KEY = [System.Net.NetworkCredential]::new('', $secret).Password
    $secret.Dispose()
    if ([string]::IsNullOrWhiteSpace($env:MEDBRIEF_API_KEY)) { throw 'The API key was empty.' }
    $models = @()
    try {
        $catalog = Invoke-RestMethod -Uri "$env:MEDBRIEF_API_BASE/models" -TimeoutSec 15 -Headers @{
            Authorization = "Bearer $env:MEDBRIEF_API_KEY"
        }
        $models = @($catalog.data | ForEach-Object { $_.id } | Where-Object { $_ })
    } catch {
        Write-Host 'Could not list models. Use the exact model ID shown in your SCNet console.'
    }
    if ($models.Count -eq 1) {
        $env:MEDBRIEF_MODEL = $models[0]
    } elseif ($models.Count -gt 1) {
        for ($index = 0; $index -lt $models.Count; $index++) {
            Write-Host ("[{0}] {1}" -f ($index + 1), $models[$index])
        }
        $choice = Read-Host 'Enter a model number or exact model ID'
        $number = 0
        if ([int]::TryParse($choice, [ref]$number) -and $number -ge 1 -and $number -le $models.Count) {
            $env:MEDBRIEF_MODEL = $models[$number - 1]
        } else {
            $env:MEDBRIEF_MODEL = $choice.Trim()
        }
    } else {
        $env:MEDBRIEF_MODEL = (Read-Host 'Enter the exact SCNet model ID').Trim()
    }
    if ([string]::IsNullOrWhiteSpace($env:MEDBRIEF_MODEL)) { throw 'The model ID was empty.' }

    Set-Location -LiteralPath $repo
    Write-Host 'Testing SCNet with a synthetic prompt...'
    @'
from providers.model import infer
answer = infer("Return a JSON object with an ok field.", {"text": "Synthetic connection test"})
assert isinstance(answer, dict)
print("SCNet API connection verified.")
'@ | & $python -B -
    if ($LASTEXITCODE -ne 0) { throw 'Connection test failed. Check the API key and model ID.' }

    Write-Host 'Opening MedBrief at http://127.0.0.1:8014/ . Keep this window open.'
    Start-Job -ScriptBlock {
        $webUrl = 'http://127.0.0.1:8014'
        for ($attempt = 0; $attempt -lt 20; $attempt++) {
            try {
                $status = Invoke-RestMethod "$webUrl/api/status" -TimeoutSec 1
                if ($status.provider -eq 'compatible' -and $status.model -eq $env:MEDBRIEF_MODEL) {
                    Start-Process "$webUrl/simple"
                    break
                }
            } catch {}
            Start-Sleep -Milliseconds 500
        }
    } | Out-Null
    & $python -B -u server.py
    if ($LASTEXITCODE -ne 0) { throw 'MedBrief could not start. See the error above.' }
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    Read-Host 'Press Enter to close' | Out-Null
} finally {
    Remove-Item Env:MEDBRIEF_API_KEY -ErrorAction SilentlyContinue
}

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$Target = Join-Path $RepoRoot "Telegram-FOSS"
$Url = "https://github.com/Telegram-FOSS-Team/Telegram-FOSS.git"

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Write-Error "Git не найден. Установи Git for Windows и повтори запуск."
    exit 1
}

if (Test-Path $Target) {
    Write-Host "Папка Telegram-FOSS уже существует: $Target"
    Write-Host "Ничего не перезаписано."
    exit 0
}

git clone --recursive $Url $Target
if ($LASTEXITCODE -ne 0) {
    Write-Error "Не удалось скачать Telegram-FOSS. Проверь подключение и свободное место."
    exit $LASTEXITCODE
}

Write-Host ""
Write-Host "Исходники Telegram-FOSS загружены в: $Target"
Write-Host "Это исходная база Android-клиента; дополнения NeveGram ещё нужно интегрировать."

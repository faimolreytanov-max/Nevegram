#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET="$ROOT/Telegram-FOSS"
URL="https://github.com/Telegram-FOSS-Team/Telegram-FOSS.git"

if ! command -v git >/dev/null 2>&1; then
  echo "Git не найден. Установи Git и повтори запуск." >&2
  exit 1
fi

if [ -e "$TARGET" ]; then
  echo "Папка Telegram-FOSS уже существует: $TARGET"
  echo "Ничего не перезаписано."
  exit 0
fi

git clone --recursive "$URL" "$TARGET"
echo
echo "Исходники Telegram-FOSS загружены в: $TARGET"
echo "Дополнения NeveGram ещё нужно интегрировать отдельно."

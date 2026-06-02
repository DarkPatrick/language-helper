#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

if ! "$PROJECT_ROOT/.venv/bin/python" -c "import kivy" >/dev/null 2>&1; then
  echo "Kivy is not installed in .venv."
  echo "Install it with: .venv/bin/python -m pip install \".[android]\""
  exit 1
fi

export KIVY_LOG_LEVEL="${KIVY_LOG_LEVEL:-debug}"
export LANG_HELPER_DB_PATH="${LANG_HELPER_DB_PATH:-$PROJECT_ROOT/data/mac_debug.sqlite3}"
export LANG_HELPER_DOCUMENTS_PATH="${LANG_HELPER_DOCUMENTS_PATH:-$PROJECT_ROOT/learning_documents}"

if [[ "${LANG_HELPER_ONLINE:-0}" != "1" ]]; then
  export LANG_HELPER_DISABLE_OPENAI=1
fi

echo "Starting Language Helper macOS debug app"
echo "Database: $LANG_HELPER_DB_PATH"
echo "Documents: $LANG_HELPER_DOCUMENTS_PATH"
echo "OpenAI: $([[ "${LANG_HELPER_ONLINE:-0}" == "1" ]] && echo "enabled" || echo "disabled")"

exec "$PROJECT_ROOT/.venv/bin/python" "$PROJECT_ROOT/main.py" app


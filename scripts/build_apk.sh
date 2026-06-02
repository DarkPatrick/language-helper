#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

if ! command -v brew >/dev/null 2>&1; then
  echo "Homebrew is required to locate openjdk@17 on macOS."
  echo "Install Homebrew, then run: brew install openjdk@17"
  exit 1
fi

OPENJDK17_PREFIX="$(brew --prefix openjdk@17 2>/dev/null || true)"
if [[ -z "$OPENJDK17_PREFIX" ]]; then
  echo "JDK 17 is required by python-for-android."
  echo "Install it with: brew install openjdk@17"
  exit 1
fi

export JAVA_HOME="$OPENJDK17_PREFIX/libexec/openjdk.jdk/Contents/Home"
export PATH="$JAVA_HOME/bin:$PATH"

if [[ ! -x "$PROJECT_ROOT/.venv/bin/buildozer" ]]; then
  echo "Buildozer was not found in .venv."
  echo "Install it with: .venv/bin/python -m pip install \".[apk]\""
  exit 1
fi

if [[ $# -eq 0 ]]; then
  set -- android debug
fi

if [[ "${1:-}" == "android" ]]; then
  has_build_command=0
  for arg in "$@"; do
    if [[ "$arg" == "debug" || "$arg" == "release" || "$arg" == "aab" ]]; then
      has_build_command=1
      break
    fi
  done

  if [[ "$has_build_command" -eq 0 ]]; then
    set -- android debug "${@:2}"
  fi
fi

echo "Using JAVA_HOME=$JAVA_HOME"
"$JAVA_HOME/bin/java" -version

exec "$PROJECT_ROOT/.venv/bin/buildozer" -v "$@"

#!/bin/bash
# Starts Reel Studio on macOS and Linux. The first start installs everything into ./runtime.
# An assistant can add a command, for example: ./studio.sh sample
cd "$(dirname "$0")" || exit 1
UV_VERSION=0.11.32
export UV_PYTHON_INSTALL_DIR="$PWD/runtime/python" UV_CACHE_DIR="$PWD/runtime/cache" UV_PYTHON_PREFERENCE=only-managed UV_HTTP_TIMEOUT=300 UV_NO_CONFIG=1 PYTHONUTF8=1
unset PYTHONPATH PYTHONHOME VIRTUAL_ENV
stop() { printf '\n  The installation could not finish. Check the internet connection and start again.\n  It continues where it stopped.\n'; exit 1; }
mkdir -p runtime
if [ ! -x runtime/uv ]; then
  printf '\n  First start: installing Reel Studio. This takes a few minutes.\n\n'
  case "$(uname -s)-$(uname -m)" in
    Darwin-arm64) kind=aarch64-apple-darwin ;;
    Darwin-*) kind=x86_64-apple-darwin ;;
    Linux-aarch64) kind=aarch64-unknown-linux-gnu ;;
    *) kind=x86_64-unknown-linux-gnu ;;
  esac
  curl -L --fail --retry 5 -o runtime/uv.tar.gz "https://github.com/astral-sh/uv/releases/download/$UV_VERSION/uv-$kind.tar.gz" || stop
  tar -xzf runtime/uv.tar.gz -C runtime --strip-components 1 || stop
  rm runtime/uv.tar.gz
fi
[ -x runtime/env/bin/python ] || runtime/uv venv -q --python 3.11 runtime/env || stop
runtime/uv pip install -q --python runtime/env/bin/python -r requirements.txt || stop
exec runtime/env/bin/python -m studio "$@"

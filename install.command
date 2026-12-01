#!/bin/bash
set -euo pipefail
umask 077

if [[ "$(uname -s)" != Darwin ]]; then
  echo '轨道日报的桌面安装器需要 macOS。' >&2
  exit 1
fi

project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
install_dir="$HOME/Library/Application Support/OrbitBrief"
upstream="$install_dir/TrendRadar"
revision="02a448c20f7bb029b68781bbc66396110a6ec9b9"

uv_bin="$(command -v uv || true)"
if [[ -z "$uv_bin" ]]; then
  for candidate in "$HOME/.local/bin/uv" /opt/homebrew/bin/uv /usr/local/bin/uv; do
    if [[ -x "$candidate" ]]; then
      uv_bin="$candidate"
      break
    fi
  done
fi
if [[ -z "$uv_bin" ]]; then
  echo '请先安装 uv：https://docs.astral.sh/uv/getting-started/installation/' >&2
  exit 1
fi
if ! xcrun --find swiftc >/dev/null 2>&1; then
  echo '请先运行 xcode-select --install，安装完成后再执行本脚本。' >&2
  exit 1
fi

mkdir -p "$install_dir"
if [[ ! -e "$upstream" ]]; then
  clone_dir="$(mktemp -d "$install_dir/.upstream.XXXXXXXX")"
  git -C "$clone_dir" init --quiet
  git -C "$clone_dir" fetch --quiet --depth=1 https://github.com/sansan0/TrendRadar.git "$revision"
  git -C "$clone_dir" checkout --quiet --detach FETCH_HEAD
  mv "$clone_dir" "$upstream"
fi
if [[ "$(git -C "$upstream" rev-parse HEAD)" != "$revision" ]]; then
  echo "TrendRadar 目录的版本与安装器要求不同：$upstream" >&2
  exit 1
fi

"$uv_bin" sync --project "$upstream" --frozen --no-dev --python 3.12
app_python="$upstream/.venv/bin/python"
"$app_python" "$project_dir/tools/configure.py" "$project_dir" "$upstream" "$install_dir/state/trendradar"
"$app_python" "$project_dir/tools/setup_macos.py" "$project_dir" "$install_dir"

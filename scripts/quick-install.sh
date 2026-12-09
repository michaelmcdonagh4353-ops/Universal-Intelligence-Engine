#!/usr/bin/env bash
# Install the latest UIE agent skill on macOS or Linux.
set -euo pipefail
for tool in git python3 cargo; do
  command -v "$tool" >/dev/null || { printf 'Missing prerequisite: %s\n' "$tool" >&2; exit 1; }
done
python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))' || {
  echo 'Python 3.11 or newer is required.' >&2; exit 1;
}
work=$(mktemp -d "${TMPDIR:-/tmp}/uie-install.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
git clone --depth 1 --branch main --single-branch https://github.com/michaelmcdonagh4353-ops/Universal-Intelligence-Engine.git "$work/source"
printf 'Installing UIE revision %s\n' "$(git -C "$work/source" rev-parse HEAD)"
bash "$work/source/install.sh" "$@"

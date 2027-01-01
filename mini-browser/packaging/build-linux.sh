#!/usr/bin/env sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
cd "$ROOT"
python3 -m PyInstaller --clean --noconfirm packaging/minibrowser.spec
mkdir -p dist/linux
cp dist/MiniBrowser dist/linux/MiniBrowser
( cd dist/linux && tar -czf ../MiniBrowser-linux.tar.gz MiniBrowser )
printf '%s\n' 'Created dist/linux/MiniBrowser and dist/MiniBrowser-linux.tar.gz'

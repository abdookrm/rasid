#!/bin/sh
# Build Rasid-x86_64.AppImage. Needs appimagetool in PATH.
# The AppImage runs the system python3 and GTK stack; it does not bundle them.
set -eu
cd "$(dirname "$0")/../.."
version=$(sed -n 's/^VERSION = "\(.*\)"/\1/p' rasid/__init__.py)
appdir=$(mktemp -d)
trap 'rm -rf "$appdir"' EXIT
install -Dm755 rasid.py "$appdir/usr/share/rasid/rasid.py"
cp -a rasid "$appdir/usr/share/rasid/rasid"
find "$appdir" -name '__pycache__' -type d -prune -exec rm -rf {} +
install -Dm644 rasid.svg "$appdir/usr/share/icons/hicolor/scalable/apps/rasid.svg"
install -Dm644 rasid.svg "$appdir/rasid.svg"
install -Dm644 rasid.svg "$appdir/.DirIcon"
install -Dm644 rasid.desktop "$appdir/rasid.desktop"
install -Dm755 packaging/AppImage/AppRun "$appdir/AppRun"
chmod -R a+rX "$appdir"
appimagetool "$appdir" "Rasid-$version-x86_64.AppImage"

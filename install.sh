#!/bin/sh
# Install Rasid from a source checkout or the release archive.
#   sudo ./install.sh              install under /usr/local
#   PREFIX=$HOME/.local ./install.sh
#   sudo ./install.sh --uninstall  remove the installed files
set -eu
cd "$(dirname "$0")"

PREFIX=${PREFIX:-/usr/local}
BINDIR=$PREFIX/bin
APPDIR=$PREFIX/share/applications
ICONDIR=$PREFIX/share/icons/hicolor/scalable/apps
LIBDIR=$PREFIX/share/rasid

if [ "${1:-}" = "--uninstall" ]; then
    rm -f "$BINDIR/rasid" "$APPDIR/rasid.desktop" "$ICONDIR/rasid.svg"
    rm -rf "$LIBDIR"
    echo "removed rasid from $PREFIX"
    exit 0
fi

if ! python3 -c "import gi" 2>/dev/null; then
    echo "warning: python3 cannot import gi; install PyGObject before running rasid" >&2
fi

install -d "$BINDIR" "$APPDIR" "$ICONDIR" "$LIBDIR"
install -m 0755 rasid.py "$BINDIR/rasid"
install -m 0644 rasid.desktop "$APPDIR/rasid.desktop"
install -m 0644 rasid.svg "$ICONDIR/rasid.svg"
cp -a rasid "$LIBDIR/rasid"
find "$LIBDIR" -name '__pycache__' -type d -prune -exec rm -rf {} +

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q "$APPDIR" || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -t -f "$PREFIX/share/icons/hicolor" 2>/dev/null || true
fi

echo "installed rasid into $PREFIX"
echo "run: $BINDIR/rasid"

#!/bin/sh
# Fail when the version in one packaging file disagrees with rasid/__init__.py.
set -eu
cd "$(dirname "$0")/.."
version=$(sed -n 's/^VERSION = "\(.*\)"/\1/p' rasid/__init__.py)
short=$(printf '%s' "$version" | cut -d. -f1,2)
status=0

check() {
    file=$1
    pattern=$2
    found=$(grep -m1 -oE "$pattern" "$file" 2>/dev/null || true)
    if [ -z "$found" ]; then
        echo "missing version in $file (expected $version)" >&2
        status=1
    elif [ "$found" != "$3" ]; then
        echo "$file has '$found', expected '$3'" >&2
        status=1
    fi
}

check rasid.spec '^Version:[[:space:]]+[0-9.]+' "Version:    $short"
check packaging/debian/changelog '^rasid \([0-9.]+-[0-9]+\)' "rasid ($version-1)"
check packaging/aur/PKGBUILD '^pkgver=[0-9.]+' "pkgver=$version"

[ "$status" -eq 0 ] && echo "release metadata matches $version"
exit "$status"

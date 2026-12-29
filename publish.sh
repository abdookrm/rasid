#!/bin/sh
# ينشئ مستودعاً عاماً باسم rasid في حسابك ويرفع المشروع
set -e
cd "$(dirname "$0")"
command -v gh >/dev/null || sudo dnf install -y gh git
gh auth status >/dev/null 2>&1 || gh auth login
gh auth setup-git
[ -d .git ] || git init -b main
git add -A
git commit -m "Rasid 6.0"
gh repo create rasid --public --source=. --push \
  --description "Manage apps, local servers and ports on Fedora (Arabic/English)"

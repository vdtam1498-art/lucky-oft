#!/usr/bin/env bash
# Keo ban moi nhat tu GitHub ve va dua vao webroot.
set -euo pipefail

REPO_DIR="${REPO_DIR:-/opt/lucky-oft}"
WEBROOT="${WEBROOT:-/var/www/lucky}"

cd "$REPO_DIR"
git fetch --quiet origin

if [ "$(git rev-parse HEAD)" = "$(git rev-parse '@{u}')" ]; then
    echo "[$(date '+%F %T')] Khong co ban moi."
    exit 0
fi

git pull --quiet --ff-only
install -D -m 644 index.html "$WEBROOT/index.html"
install -D -m 644 robots.txt "$WEBROOT/robots.txt"
echo "[$(date '+%F %T')] Da cap nhat -> $WEBROOT/index.html"

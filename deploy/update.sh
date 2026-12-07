#!/usr/bin/env bash
# Keo ban moi nhat tu GitHub ve va dua vao webroot.
set -euo pipefail

REPO_DIR="${REPO_DIR:-/opt/lucky-oft}"
WEBROOT="${WEBROOT:-/var/www/lucky}"

cd "$REPO_DIR"

# Dong bo thu muc giong doc rieng (audio/<so>.mp3) vao webroot.
# Soi guong dung nghia: file nao xoa tren GitHub thi cung mat khoi webroot.
# (Truoc day dung "cp -ru" nen chi them, khong bao gio xoa -> xoa tren GitHub ma
#  trang that van con phat file cu.)
sync_audio() {
    case "$WEBROOT" in /|""|/var|/var/www) echo "WEBROOT khong hop le: $WEBROOT"; return 1 ;; esac
    if [ ! -d "$REPO_DIR/audio" ]; then
        rm -rf "${WEBROOT:?}/audio"
        return 0
    fi
    mkdir -p "$WEBROOT/audio"
    if command -v rsync >/dev/null 2>&1; then
        rsync -a --delete "$REPO_DIR/audio/" "$WEBROOT/audio/"
    else
        find "${WEBROOT:?}/audio" -mindepth 1 -delete
        cp -r "$REPO_DIR/audio/." "$WEBROOT/audio/"
    fi
    chmod -R a+rX "$WEBROOT/audio"
}

# Giu dich vu dong bo khop voi ma nguon: doi file thi cai lai va khoi dong lai.
# Nho vay cac lan sua may chu sau nay tu len, khong phai SSH vao chay tay.
sync_service() {
    local src="$REPO_DIR/server/lucky_sync.py" dst=/usr/local/lib/lucky/lucky_sync.py
    [ -f "$src" ] || return 0
    [ -f /etc/systemd/system/lucky-sync.service ] || return 0   # chua cai dich vu thi bo qua
    if ! cmp -s "$src" "$dst"; then
        install -D -m 755 "$src" "$dst"
        systemctl restart lucky-sync || true
        echo "[$(date '+%F %T')] Da cap nhat dich vu dong bo va khoi dong lai."
        return 0
    fi
    # File da moi nhung tien trinh co the van la ban cu (truoc day cai dat khong
    # restart). Hoi thu mot duong dan chi ban moi moi co; khong tra loi thi restart.
    if grep -q '/api/projects' "$src" \
       && ! curl -fsS --max-time 3 http://127.0.0.1:8099/api/projects >/dev/null 2>&1; then
        systemctl restart lucky-sync || true
        echo "[$(date '+%F %T')] Dich vu dong bo chay ban cu -> da khoi dong lai."
    fi
}

git fetch --quiet origin

if [ "$(git rev-parse HEAD)" = "$(git rev-parse '@{u}')" ]; then
    sync_audio
    sync_service
    echo "[$(date '+%F %T')] Khong co ban moi."
    exit 0
fi

git pull --quiet --ff-only
install -D -m 644 index.html "$WEBROOT/index.html"
install -D -m 644 robots.txt "$WEBROOT/robots.txt"
sync_audio
sync_service
echo "[$(date '+%F %T')] Da cap nhat -> $WEBROOT/index.html"

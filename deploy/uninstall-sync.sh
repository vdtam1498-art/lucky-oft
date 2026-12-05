#!/usr/bin/env bash
# Gỡ dịch vụ đồng bộ, trả nginx về như cũ. Dữ liệu trong /var/lib/lucky được giữ lại.
set -euo pipefail
SITE=lucky.oftbyohta.com
CONF=/etc/nginx/sites-available/$SITE
[ "$(id -u)" = 0 ] || { echo "Phải chạy bằng root"; exit 1; }
systemctl disable --now lucky-sync 2>/dev/null || true
rm -f /etc/systemd/system/lucky-sync.service /usr/local/lib/lucky/lucky_sync.py /etc/nginx/snippets/lucky-api.conf
systemctl daemon-reload
if grep -q "snippets/lucky-api.conf" "$CONF"; then
  cp -a "$CONF" "$CONF.bak.$(date +%Y%m%d-%H%M%S)"
  grep -v "snippets/lucky-api.conf" "$CONF" > "$CONF.tmp" && mv "$CONF.tmp" "$CONF"
fi
nginx -t && systemctl reload nginx
echo "Đã gỡ. Dữ liệu cũ vẫn nằm ở /var/lib/lucky (xoá tay nếu muốn)."

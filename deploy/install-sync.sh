#!/usr/bin/env bash
# Cài dịch vụ đồng bộ cài đặt cho lucky.oftbyohta.com
# Chạy MỘT LẦN trên VPS với quyền root:   sudo bash deploy/install-sync.sh
# Chạy lại nhiều lần cũng không sao (idempotent). Có sao lưu và tự khôi phục nếu nginx lỗi.
set -euo pipefail

SITE=lucky.oftbyohta.com
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DATA=/var/lib/lucky
SNIP=/etc/nginx/snippets/lucky-api.conf
CONF=/etc/nginx/sites-available/$SITE
BIN=/usr/local/lib/lucky/lucky_sync.py
UNIT=/etc/systemd/system/lucky-sync.service

[ "$(id -u)" = 0 ] || { echo "Phải chạy bằng root: sudo bash $0"; exit 1; }
[ -f "$REPO/server/lucky_sync.py" ] || { echo "Không thấy server/lucky_sync.py trong $REPO"; exit 1; }
[ -f "$CONF" ] || { echo "Không thấy file cấu hình nginx $CONF"; exit 1; }

echo "==> 1/6 Thư mục dữ liệu $DATA"
install -d -m 755 -o www-data -g www-data "$DATA" "$DATA/media"
if [ ! -s "$DATA/pushkey" ]; then
  head -c 24 /dev/urandom | base64 | tr -d '/+=' | cut -c1-24 > "$DATA/pushkey"
  echo "    đã sinh khoá đẩy mới"
else
  echo "    khoá đẩy đã có, giữ nguyên"
fi
chown www-data:www-data "$DATA/pushkey"; chmod 600 "$DATA/pushkey"

echo "==> 2/6 Chương trình $BIN"
install -D -m 755 "$REPO/server/lucky_sync.py" "$BIN"

echo "==> 3/6 Dịch vụ systemd"
cat > "$UNIT" <<UNITEOF
[Unit]
Description=Lucky OFT - dong bo cai dat
After=network.target

[Service]
Type=simple
User=www-data
Group=www-data
Environment=LUCKY_DATA=$DATA
Environment=LUCKY_PORT=8099
ExecStart=/usr/bin/python3 $BIN
Restart=always
RestartSec=3
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=$DATA

[Install]
WantedBy=multi-user.target
UNITEOF
systemctl daemon-reload
systemctl enable lucky-sync
# phải restart chứ không phải "enable --now": --now không khởi động lại dịch vụ
# đang chạy, nên code mới chép vào mà tiến trình cũ vẫn chạy.
systemctl restart lucky-sync
sleep 1
systemctl is-active --quiet lucky-sync || { echo "Dịch vụ không chạy được:"; journalctl -u lucky-sync -n 20 --no-pager; exit 1; }
echo "    dịch vụ đang chạy"

echo "==> 4/6 Đoạn cấu hình nginx $SNIP"
install -d -m 755 /etc/nginx/snippets
cat > "$SNIP" <<'SNIPEOF'
# Đồng bộ cài đặt — do install-sync.sh tạo ra
location /api/ {
    proxy_pass http://127.0.0.1:8099;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    client_max_body_size 0;
    proxy_request_buffering off;
    proxy_read_timeout 600s;
    proxy_send_timeout 600s;
}
SNIPEOF

echo "==> 5/6 Nhúng vào $CONF"
if grep -q "snippets/lucky-api.conf" "$CONF"; then
  echo "    đã nhúng từ trước, bỏ qua"
else
  BAK="$CONF.bak.$(date +%Y%m%d-%H%M%S)"
  cp -a "$CONF" "$BAK"
  echo "    đã sao lưu: $BAK"
  # chèn include vào ngay sau mỗi dòng "server {"
  awk '{print} /^[[:space:]]*server[[:space:]]*\{/{print "    include snippets/lucky-api.conf;"}' "$BAK" > "$CONF"
  if ! nginx -t 2>/tmp/nginxtest; then
    cat /tmp/nginxtest
    cp -a "$BAK" "$CONF"
    echo "!!! nginx báo lỗi -> đã khôi phục nguyên trạng, không thay đổi gì."
    echo "!!! Dịch vụ vẫn chạy, chỉ là nginx chưa mở đường /api/. Gửi phần lỗi ở trên cho người làm web."
    exit 1
  fi
fi
nginx -t >/dev/null 2>&1 && systemctl reload nginx
echo "    nginx đã nạp lại"

echo "==> 6/6 Kiểm tra"
sleep 1
curl -fsS "https://$SITE/api/state" && echo || { echo "Chưa gọi được /api/state qua https, thử lại sau vài giây."; }

echo
echo "================= XONG ================="
echo "KHOÁ ĐẨY của bạn (dán vào Quản trị > Đồng bộ):"
echo
echo "    $(cat $DATA/pushkey)"
echo
echo "Giữ kín khoá này. Ai có khoá là sửa được cài đặt trang."
echo "Xem khoá lại sau:   sudo cat $DATA/pushkey"
echo "Xem nhật ký:        sudo journalctl -u lucky-sync -f"
echo "Gỡ bỏ:              sudo bash $REPO/deploy/uninstall-sync.sh"
echo "========================================"

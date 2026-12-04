# lucky-oft

Trang bốc thăm trúng thưởng cho `lucky.oftbyohta.com` — một file tĩnh duy nhất (`index.html`), không cần backend, không cần database.

## Cài lần đầu trên VPS (68.183.185.12)

Chạy lần lượt với quyền root:

```bash
# 1. Tải mã nguồn
git clone https://github.com/vdtam1498-art/lucky-oft.git /opt/lucky-oft

# 2. Đưa trang vào webroot
install -D -m 644 /opt/lucky-oft/index.html /var/www/lucky/index.html

# 3. Khai báo site cho Nginx
cp /opt/lucky-oft/deploy/lucky.oftbyohta.com.conf /etc/nginx/sites-available/lucky.oftbyohta.com
ln -sf /etc/nginx/sites-available/lucky.oftbyohta.com /etc/nginx/sites-enabled/
nginx -t && systemctl reload nginx

# 4. Bật HTTPS
certbot --nginx -d lucky.oftbyohta.com
```

Xong bước 4 là mở được `https://lucky.oftbyohta.com`.

> **Lưu ý quan trọng:** sau khi chạy `certbot`, nó tự thêm phần cấu hình SSL vào
> `/etc/nginx/sites-available/lucky.oftbyohta.com`. Từ lúc đó **không chép đè file
> `deploy/lucky.oftbyohta.com.conf` lên nữa** — làm vậy sẽ xoá mất phần SSL và tắt HTTPS.
> File trong repo chỉ dùng cho lần cài đầu tiên hoặc khi dựng lại máy chủ từ đầu.

## Cập nhật về sau

Mỗi lần có bản mới trên GitHub, chạy trên VPS:

```bash
bash /opt/lucky-oft/deploy/update.sh
```

### Tự động cập nhật (tuỳ chọn)

Nếu muốn khỏi phải SSH mỗi lần, thêm cron chạy 2 phút một lần:

```bash
crontab -e
```

Thêm dòng:

```
*/2 * * * * /usr/bin/bash /opt/lucky-oft/deploy/update.sh >> /var/log/lucky-update.log 2>&1
```

Từ đó, bản nào đẩy lên GitHub sẽ tự lên web sau tối đa 2 phút.

## Ghi chú

- Kết quả bốc thăm lưu trong trình duyệt của máy đang trình chiếu (localStorage), không lưu trên máy chủ. Tải lại trang không mất kết quả, nhưng mở trên máy khác sẽ là phiên bốc thăm riêng.
- Danh sách giải nằm trong biến `PRIZES` ở cuối `index.html`.
- `robots.txt` chặn công cụ tìm kiếm lập chỉ mục trang, vì đây là trang sự kiện nội bộ. Muốn cho Google tìm thấy thì sửa `Disallow: /` thành `Allow: /`.

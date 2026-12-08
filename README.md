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

---

## Đồng bộ cài đặt cho mọi máy (tuỳ chọn)

Mặc định mỗi máy giữ cài đặt riêng trong trình duyệt. Muốn máy nào vào
`lucky.oftbyohta.com` cũng thấy đúng danh sách quà, cài đặt trò và nhạc mà bạn
đã setup, hãy cài thêm dịch vụ đồng bộ. **Chỉ cần chạy một lần.**

### Cài

Trên VPS, trong thư mục kho mã (nơi có `update.sh`):

```bash
cd /opt/lucky-oft
git pull
bash deploy/install-sync.sh
```

Lệnh in ra **khoá đẩy** ở cuối. Chép khoá đó, mở trang web trên máy bạn dùng để
setup, vào **Quản trị → Đồng bộ**, dán khoá vào rồi bấm **ĐẨY CÀI ĐẶT LÊN MÁY CHỦ**.

Xem lại khoá: `sudo cat /var/lib/lucky/pushkey`

### Nó làm gì trên máy chủ

| Thành phần | Đường dẫn |
|---|---|
| Dữ liệu (cài đặt + nhạc) | `/var/lib/lucky/` |
| Chương trình | `/usr/local/lib/lucky/lucky_sync.py` |
| Dịch vụ | `lucky-sync.service`, nghe `127.0.0.1:8099` |
| Đoạn cấu hình nginx | `/etc/nginx/snippets/lucky-api.conf` |
| Dòng thêm vào vhost | `include snippets/lucky-api.conf;` |

Script **sao lưu vhost trước khi sửa**, chạy `nginx -t`, và **tự khôi phục bản
sao lưu nếu nginx báo lỗi** — không có trường hợp nào làm sập trang. Chạy lại
nhiều lần cũng không sao.

Giới hạn mặc định: 400 MB mỗi file nhạc, tổng 3 GB. Đổi trong
`/etc/systemd/system/lucky-sync.service` bằng `LUCKY_MAX_FILE` / `LUCKY_MAX_TOTAL`.

### Gỡ

```bash
bash /opt/lucky-oft/deploy/uninstall-sync.sh
```

Trả nginx về như cũ, dữ liệu trong `/var/lib/lucky` vẫn còn.

### Cần biết

- `GET /api/config` công khai — danh sách quà ai cũng đọc được. Trang vốn đã công khai nên điều này không làm lộ thêm gì, nhưng đừng để thông tin nhạy cảm vào tên quà.
- Ghi dữ liệu thì **bắt buộc có khoá đẩy**. Ai có khoá là sửa được cài đặt trang — giữ kín.
- **Kết quả đã quay không đồng bộ.** Mỗi máy giữ kết quả riêng, để máy chiếu quay không bị máy khác làm loạn.
- Nhận cài đặt mới xong, nếu danh sách quà thay đổi thì kết quả cũ trên máy đó bị xoá — vì kết quả cũ không còn khớp với quà mới.

---

## Mỗi dự án một link

Mỗi dự án có đường dẫn riêng, dạng:

```
lucky.oftbyohta.com/<tên-dự-án>              → trang chủ của dự án
lucky.oftbyohta.com/<tên-dự-án>/quay-so      → một trò trong dự án đó
```

Tên dự án được chuyển thành slug không dấu, ví dụ *Gala Dinner 2026 - Online*
→ `/gala-dinner-2026-online`.

Mở link trên máy bất kỳ sẽ tự kéo dự án đó từ máy chủ về và mở đúng trò.
Link cũ không kèm tên dự án (`/quay-so`) vẫn chạy, hiểu là dự án đang mở.

Đổi tên dự án thì link đổi theo. **Sau lần đẩy lên máy chủ đầu tiên, link được
giữ cố định** dù có đổi tên, để không làm hỏng link đã gửi cho người khác.

Trong **Quản trị → Đồng bộ** có ô link kèm nút chép, và danh sách các dự án đang
nằm trên máy chủ với nút Mở / Xoá cho từng dự án.

Trên máy chủ, mỗi dự án là một file ở `/var/lib/lucky/projects/<slug>.json`.

## Máy chủ là nguồn duy nhất

App dùng nội bộ công ty nên mọi máy mở app đều phải thấy **cùng một nội dung**,
lấy từ máy chủ chứ không phải từ bản lưu trong trình duyệt:

- Trang gốc `/` liệt kê **các dự án trên máy chủ**. Dự án chỉ có trên một máy
  (chưa đẩy lên) là bản nháp, chỉ hiện khi đã mở khoá quản trị.
- Mở một dự án — bằng thẻ ở trang gốc hay bằng link — luôn kéo bản mới nhất
  trên máy chủ về, kể cả khi máy đó đã có bản cũ.
- Trang tự hỏi lại máy chủ khi quay lại tab và mỗi 60 giây, chỉ nhận khi máy
  chủ có bản mới hơn và không đụng vào lúc đang quay.
- Trong Quản trị, bấm **LƯU CÀI ĐẶT** là tự đẩy lên máy chủ luôn (nếu đã dán
  khoá đẩy). Chưa có khoá thì chỉ lưu ở máy đó và trang báo rõ.
- **Mất mạng** thì trang gốc quay về bản đã lưu ở máy và nói rõ, để buổi tiệc
  vẫn chạy được.

Khoá quản trị (`pref.adm`) được đẩy lên máy chủ cùng cài đặt và trả về trong
`GET /api/state`, nên máy nào mở app cũng bị hỏi mật khẩu như nhau. Đổi mật
khẩu thì các máy khác bị khoá lại ngay lần đồng bộ sau.

**Mức bảo vệ thật sự nằm ở khoá đẩy, không phải mật khẩu quản trị.** Mật khẩu
chỉ che giao diện: chuỗi băm của nó nằm trong `/api/state` mà ai cũng đọc
được, nên đừng dùng lại mật khẩu của hệ thống khác và đừng đặt mật khẩu quá
đơn giản. Không có khoá đẩy thì không ai sửa được nội dung trên máy chủ, và
mọi sửa đổi cục bộ sẽ bị ghi đè ở lần tải trang kế tiếp.

Kết quả đã quay vẫn **không** đồng bộ — mỗi máy giữ kết quả của riêng mình để
máy chiếu không bị máy khác làm loạn.

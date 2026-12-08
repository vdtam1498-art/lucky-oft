#!/usr/bin/env python3
"""
Dịch vụ đồng bộ cài đặt cho lucky.oftbyohta.com
Chỉ dùng thư viện chuẩn của Python 3. Nghe ở 127.0.0.1, nginx đẩy /api/ vào đây.

  GET    /api/config          -> cài đặt đang lưu trên máy chủ (ai cũng đọc được)
  POST   /api/config          -> ghi cài đặt          (cần khoá đẩy)
  GET    /api/media/<key>     -> file nhạc, có hỗ trợ tua (Range)
  PUT    /api/media/<key>     -> tải nhạc lên         (cần khoá đẩy)
  DELETE /api/media/<key>     -> xoá nhạc             (cần khoá đẩy)
  GET    /api/state           -> dung lượng đã dùng, có khoá hay chưa
"""
import os, re, json, time, hmac, hashlib, tempfile, mimetypes
from urllib.parse import urlparse, parse_qs
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DATA = os.environ.get("LUCKY_DATA", "/var/lib/lucky")
MEDIA = os.path.join(DATA, "media")
CFG = os.path.join(DATA, "config.json")
PROJ = os.path.join(DATA, "projects")
KEYF = os.path.join(DATA, "pushkey")
PORT = int(os.environ.get("LUCKY_PORT", "8099"))
MAX_FILE = int(os.environ.get("LUCKY_MAX_FILE", str(400 * 1024 * 1024)))
MAX_TOTAL = int(os.environ.get("LUCKY_MAX_TOTAL", str(3 * 1024 * 1024 * 1024)))
MAX_CFG = 4 * 1024 * 1024
KEY_RE = re.compile(r"^bgm(-[a-z0-9]{1,16})?$")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,47}$")

os.makedirs(MEDIA, exist_ok=True)
os.makedirs(PROJ, exist_ok=True)


def cfg_path(qs):
    """Đường dẫn file cài đặt: không có ?p= thì dùng file chung (bản cũ)."""
    slug = (parse_qs(qs).get("p") or [""])[0].strip().lower()
    if not slug:
        return CFG, ""
    if not SLUG_RE.match(slug):
        return None, slug
    return os.path.join(PROJ, slug + ".json"), slug


def list_projects():
    out = []
    try:
        for e in os.scandir(PROJ):
            if not e.is_file() or not e.name.endswith(".json"):
                continue
            try:
                with open(e.path, encoding="utf-8") as f:
                    j = json.load(f)
            except Exception:
                continue
            pz = ((j.get("cfg") or {}).get("prizes") or [])
            ns = 0
            for q in pz:
                try:
                    ns += int(q.get("qty") or 0)
                except Exception:
                    pass
            out.append({"slug": e.name[:-5], "name": j.get("projName") or e.name[:-5],
                        "rev": j.get("rev", 0), "nq": len(pz), "ns": ns})
    except OSError:
        pass
    out.sort(key=lambda x: -x["rev"])
    return out


def admin_lock():
    """Khoa quan tri lay tu du an moi nhat, de may nao mo app cung bi khoa nhu nhau."""
    best, rev = None, -1
    try:
        for e in os.scandir(PROJ):
            if not e.is_file() or not e.name.endswith(".json"):
                continue
            try:
                with open(e.path, encoding="utf-8") as f:
                    j = json.load(f)
            except Exception:
                continue
            r = j.get("rev", 0)
            a = ((j.get("pref") or {}).get("adm") or None)
            if a is not None and r > rev:
                best, rev = {"on": bool(a.get("on")), "h": a.get("h") or ""}, r
    except OSError:
        pass
    return best


def push_key():
    try:
        with open(KEYF) as f:
            return f.read().strip()
    except OSError:
        return ""


def used_bytes():
    n = 0
    for e in os.scandir(MEDIA):
        if e.is_file():
            n += e.stat().st_size
    return n


def atomic_write(path, write_body):
    d = os.path.dirname(path)
    fd, tmp = tempfile.mkstemp(dir=d)
    try:
        with os.fdopen(fd, "wb") as f:
            write_body(f)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


class H(BaseHTTPRequestHandler):
    server_version = "lucky-sync"
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    # ---------- tiện ích ----------
    def send_json(self, code, obj):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def reject(self, code, obj):
        """Từ chối mà không đọc hết body -> đóng kết nối để tránh lẫn sang request sau."""
        self.close_connection = True
        self.send_json(code, obj)

    def authed(self):
        k = push_key()
        if not k:
            return False
        given = self.headers.get("X-Lucky-Key", "")
        ok = hmac.compare_digest(given, k)
        if not ok:
            time.sleep(0.4)
        return ok

    def key_from_path(self, path, prefix):
        key = path[len(prefix):]
        return key if KEY_RE.match(key) else None

    def body_to(self, f, limit):
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > limit:
            return -1
        left = n
        while left > 0:
            chunk = self.rfile.read(min(1 << 20, left))
            if not chunk:
                return -1
            f.write(chunk)
            left -= len(chunk)
        return n

    # ---------- GET ----------
    def do_GET(self, head=False):
        p = self.path.split("?")[0]
        if p == "/api/projects":
            return self.send_json(200, {"projects": list_projects()})
        if p == "/api/config":
            fp, slug = cfg_path(urlparse(self.path).query)
            if fp is None:
                return self.send_json(400, {"error": "ten du an khong hop le"})
            try:
                with open(fp, "rb") as f:
                    b = f.read()
            except OSError:
                return self.send_json(200, {"rev": 0, "empty": True, "slug": slug})
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if not head:
                self.wfile.write(b)
            return
        if p == "/api/state":
            files = {}
            for e in os.scandir(MEDIA):
                if e.is_file():
                    files[e.name] = e.stat().st_size
            return self.send_json(200, {"hasKey": bool(push_key()), "used": used_bytes(),
                                        "maxFile": MAX_FILE, "maxTotal": MAX_TOTAL, "media": files,
                                        "projects": list_projects(), "adm": admin_lock()})
        if p.startswith("/api/media/"):
            key = self.key_from_path(p, "/api/media/")
            if not key:
                return self.send_json(404, {"error": "khong co"})
            fp = os.path.join(MEDIA, key)
            if not os.path.isfile(fp):
                return self.send_json(404, {"error": "khong co"})
            return self.send_file(fp, head)
        return self.send_json(404, {"error": "khong co duong dan nay"})

    def do_HEAD(self):
        self.do_GET(head=True)

    def send_file(self, fp, head):
        size = os.path.getsize(fp)
        ctype = mimetypes.guess_type(fp)[0] or "audio/mpeg"
        meta = fp + ".type"
        if os.path.isfile(meta):
            try:
                with open(meta) as f:
                    ctype = f.read().strip() or ctype
            except OSError:
                pass
        start, end = 0, size - 1
        rng = self.headers.get("Range", "")
        partial = False
        m = re.match(r"bytes=(\d*)-(\d*)$", rng.strip()) if rng else None
        if m:
            a, b = m.group(1), m.group(2)
            if a:
                start = min(int(a), size - 1)
                if b:
                    end = min(int(b), size - 1)
            elif b:
                start = max(0, size - int(b))
            partial = True
        length = end - start + 1
        self.send_response(206 if partial else 200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if partial:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        self.send_header("Cache-Control", "public, max-age=86400")
        self.end_headers()
        if head:
            return
        with open(fp, "rb") as f:
            f.seek(start)
            left = length
            while left > 0:
                chunk = f.read(min(1 << 20, left))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)

    # ---------- POST / PUT / DELETE ----------
    def do_POST(self):
        p = self.path.split("?")[0]
        if p != "/api/config":
            return self.send_json(404, {"error": "khong co duong dan nay"})
        if not self.authed():
            return self.reject(401, {"error": "khoa day khong dung"})
        buf = tempfile.SpooledTemporaryFile(max_size=MAX_CFG)
        n = self.body_to(buf, MAX_CFG)
        if n < 0:
            return self.reject(413, {"error": "cai dat qua lon"})
        buf.seek(0)
        try:
            obj = json.loads(buf.read().decode("utf-8"))
            if not isinstance(obj, dict):
                raise ValueError
        except Exception:
            return self.send_json(400, {"error": "khong phai JSON hop le"})
        fp, slug = cfg_path(urlparse(self.path).query)
        if fp is None:
            return self.send_json(400, {"error": "ten du an khong hop le"})
        obj["rev"] = int(time.time() * 1000)
        obj["slug"] = slug          # để máy khách đối chiếu, tránh nhận nhầm dự án
        body = json.dumps(obj, ensure_ascii=False).encode()
        atomic_write(fp, lambda f: f.write(body))
        return self.send_json(200, {"ok": True, "rev": obj["rev"], "slug": slug})

    def do_PUT(self):
        p = self.path.split("?")[0]
        if not p.startswith("/api/media/"):
            return self.send_json(404, {"error": "khong co duong dan nay"})
        if not self.authed():
            return self.reject(401, {"error": "khoa day khong dung"})
        key = self.key_from_path(p, "/api/media/")
        if not key:
            return self.reject(400, {"error": "ten file khong hop le"})
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > MAX_FILE:
            return self.reject(413, {"error": "file qua lon", "maxFile": MAX_FILE})
        fp = os.path.join(MEDIA, key)
        old = os.path.getsize(fp) if os.path.isfile(fp) else 0
        if used_bytes() - old + n > MAX_TOTAL:
            return self.reject(507, {"error": "het dung luong cho phep", "maxTotal": MAX_TOTAL})
        fd, tmp = tempfile.mkstemp(dir=MEDIA)
        try:
            with os.fdopen(fd, "wb") as f:
                got = self.body_to(f, MAX_FILE)
                f.flush(); os.fsync(f.fileno())
            if got < 0:
                os.unlink(tmp)
                return self.reject(400, {"error": "du lieu gui len bi dut"})
            os.chmod(tmp, 0o644)
            os.replace(tmp, fp)
        except Exception:
            try: os.unlink(tmp)
            except OSError: pass
            return self.reject(500, {"error": "khong ghi duoc"})
        written = [got]
        ct = (self.headers.get("Content-Type") or "audio/mpeg").split(";")[0].strip()
        if re.match(r"^[\w.+-]+/[\w.+-]+$", ct):
            atomic_write(fp + ".type", lambda f: f.write(ct.encode()))
        return self.send_json(200, {"ok": True, "bytes": written[0], "used": used_bytes()})

    def do_DELETE(self):
        p = self.path.split("?")[0]
        if p == "/api/config":
            if not self.authed():
                return self.reject(401, {"error": "khoa day khong dung"})
            fp, slug = cfg_path(urlparse(self.path).query)
            if fp is None or not slug:
                return self.reject(400, {"error": "phai neu ro du an can xoa"})
            try:
                os.unlink(fp)
            except OSError:
                pass
            return self.send_json(200, {"ok": True, "slug": slug})
        if not p.startswith("/api/media/"):
            return self.send_json(404, {"error": "khong co duong dan nay"})
        if not self.authed():
            return self.reject(401, {"error": "khoa day khong dung"})
        key = self.key_from_path(p, "/api/media/")
        if not key:
            return self.reject(400, {"error": "ten file khong hop le"})
        for f in (os.path.join(MEDIA, key), os.path.join(MEDIA, key + ".type")):
            try:
                os.unlink(f)
            except OSError:
                pass
        return self.send_json(200, {"ok": True, "used": used_bytes()})


if __name__ == "__main__":
    ThreadingHTTPServer.daemon_threads = True
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()

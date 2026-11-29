#!/usr/bin/env python3
"""Kiểm tra catalog.json của Kho WEIRDSTORE trước khi đưa lên host.

Cách dùng:
  python3 check_catalog.py catalog.json                 # chỉ kiểm tra định dạng
  python3 check_catalog.py catalog.json --files ./kho   # kiểm tra thêm SHA-256 + dung lượng file thật
  python3 check_catalog.py catalog.json --fill  ./kho   # tự tính sha256 + size cho file có trong ./kho rồi ghi lại catalog

Đường dẫn "url" tương đối (vd. files/game.apk) được tính theo thư mục chứa catalog.json trên host;
với --files/--fill, script tìm file tương ứng trong thư mục bạn đưa vào.
Quy tắc giống hệt app: món nào sai sẽ bị app BỎ QUA (không hiện), nên sửa hết lỗi trước khi đưa lên.
"""
import hashlib, json, os, re, sys

ID = re.compile(r"[a-z0-9][a-z0-9._-]{0,59}$")
SHA = re.compile(r"[0-9a-f]{64}$")

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

def local_path(root, url):
    if url.startswith("https://") or url.startswith("http://"):
        return None
    return os.path.join(root, url)

def check_file(f, where, errs, root=None, fill=False):
    url = f.get("url", "")
    if not url:
        errs.append(f"{where}: thiếu url"); return
    if url.startswith("http://"):
        errs.append(f"{where}: url phải là https:// (hoặc đường dẫn tương đối)")
    name = f.get("name") or url.rsplit("/", 1)[-1].split("?")[0]
    if "/" in name or ".." in name:
        errs.append(f"{where}: name không được chứa '/' hoặc '..'")
    if f.get("target", "") not in ("", "rom", "download"):
        errs.append(f"{where}: target chỉ được là 'rom' hoặc 'download'")
    if f.get("extract") and not name.lower().endswith(".zip"):
        errs.append(f"{where}: extract=true nhưng file không phải .zip")
    p = local_path(root, url) if root else None
    if p and os.path.exists(p):
        real, size = sha256(p), os.path.getsize(p)
        if fill:
            f["sha256"], f["size"] = real, size
        else:
            if f.get("sha256", "").lower() != real:
                errs.append(f"{where}: sha256 không khớp file thật ({real})")
            if f.get("size") and f["size"] != size:
                errs.append(f"{where}: size {f['size']} khác file thật {size}")
    elif root and p:
        errs.append(f"{where}: không thấy file {p}")
    if not f.get("sha256") and url.startswith("https://"):
        print(f"  ({where}: sha256 trống — GitHub Actions sẽ tự điền)")
    elif not SHA.match(str(f.get("sha256", "")).lower()):
        errs.append(f"{where}: thiếu hoặc sai sha256 (64 ký tự hex)")
    elif f.get("sha256") == "0" * 64:
        errs.append(f"{where}: sha256 còn là số 0 của file mẫu")

def main():
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    path = sys.argv[1]
    root = fill = None
    if len(sys.argv) >= 4 and sys.argv[2] in ("--files", "--fill"):
        root, fill = sys.argv[3], sys.argv[2] == "--fill"
    data = json.load(open(path, encoding="utf-8"))
    errs, ids = [], set()
    items = data.get("items")
    if not isinstance(items, list):
        print("LỖI: thiếu mảng items"); sys.exit(1)
    for i, it in enumerate(items):
        w = f"items[{i}] ({it.get('id', '?')})"
        e0 = len(errs)
        if not ID.match(str(it.get("id", ""))):
            errs.append(f"{w}: id chỉ dùng a-z 0-9 . _ - (tối đa 60 ký tự, chữ thường)")
        if it.get("id") in ids:
            errs.append(f"{w}: trùng id")
        ids.add(it.get("id"))
        if not str(it.get("license", "")).strip():
            errs.append(f"{w}: THIẾU license (giấy phép phát hành) - app sẽ không hiện món này")
        t = it.get("type", "app")
        if t not in ("app", "rom"):
            errs.append(f"{w}: type chỉ được là 'app' hoặc 'rom'")
        if t == "app":
            if not it.get("apk"):
                errs.append(f"{w}: type app cần có apk")
            else:
                check_file(it["apk"], w + ".apk", errs, root, fill)
            if not it.get("package"):
                errs.append(f"{w}: nên có package để app biết đã cài / mở được game")
        files = it.get("files", [])
        if t == "rom" and not files:
            errs.append(f"{w}: type rom cần có files")
        for j, f in enumerate(files):
            check_file(f, f"{w}.files[{j}]", errs, root, fill)
        tg = [f.get("target", "rom" if t == "rom" else "download") for f in files]
        if "rom" in tg and not it.get("system"):
            errs.append(f"{w}: có file vào thư mục ROM thì cần 'system' (vd. snes, gba, psx)")
        if not isinstance(it.get("version_code", 0), int):
            errs.append(f"{w}: version_code phải là số nguyên (tăng mỗi lần cập nhật)")
        print(("✗ " if len(errs) > e0 else "✓ ") + w)
    if fill:
        json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print(f"Đã ghi sha256 + size vào {path}")
    print()
    if errs:
        print(f"{len(errs)} LỖI:"); [print("  -", e) for e in errs]; sys.exit(2)
    print(f"OK: {len(items)} món hợp lệ")

if __name__ == "__main__":
    main()

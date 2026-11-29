#!/usr/bin/env python3
"""Tự điền sha256 + size cho các file trong shop/catalog.json còn để trống.

Dùng khi file nằm trên Google Drive / host ngoài: chỉ cần dán link, GitHub Actions tải về tính mã.
Link Google Drive dạng chia sẻ (drive.google.com/file/d/<id>/view) được đổi sang link tải thẳng.
"""
import hashlib, json, re, sys, urllib.request

PATH = "shop/catalog.json"

def drive_direct(u):
    if "drive.google.com" not in u and "drive.usercontent.google.com" not in u:
        return u
    m = re.search(r"/file/d/([A-Za-z0-9_-]{20,})", u) or re.search(r"[?&]id=([A-Za-z0-9_-]{20,})", u)
    return f"https://drive.usercontent.google.com/download?id={m.group(1)}&export=download&confirm=t" if m else u

def measure(url):
    req = urllib.request.Request(drive_direct(url), headers={"User-Agent": "RetroLauncher-hash"})
    h, n = hashlib.sha256(), 0
    with urllib.request.urlopen(req, timeout=120) as r:
        if (r.headers.get("Content-Type") or "").startswith("text/html"):
            raise RuntimeError("link trả về trang web, không phải file (Drive chưa chia sẻ công khai?)")
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            h.update(b); n += len(b)
    return h.hexdigest(), n

def files_of(item):
    if item.get("apk"):
        yield item["apk"]
    yield from item.get("files", [])

def main():
    data = json.load(open(PATH, encoding="utf-8"))
    changed, errors = 0, []
    for it in data.get("items", []):
        for f in files_of(it):
            url = f.get("url", "")
            if not url.startswith("https://") or re.fullmatch(r"[0-9a-f]{64}", str(f.get("sha256", "")).lower()):
                continue
            try:
                sha, size = measure(url)
                f["sha256"], f["size"] = sha, size
                changed += 1
                print(f"✓ {it.get('id')}: {f.get('name') or url} -> {size} byte")
            except Exception as e:
                errors.append(f"{it.get('id')}: {e}")
    if changed:
        json.dump(data, open(PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        open(PATH, "a", encoding="utf-8").write("\n")
    for e in errors:
        print("LỖI", e, file=sys.stderr)
    print(f"Đã điền {changed} file, lỗi {len(errors)}")

if __name__ == "__main__":
    main()

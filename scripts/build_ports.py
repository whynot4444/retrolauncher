#!/usr/bin/env python3
"""Cập nhật ports/catalog.csv (Kho port của Retro Launcher) từ danh sách công khai của Recompa (index.json).

Chạy hằng ngày bằng GitHub Actions. Chỉ đọc DỮ LIỆU danh sách (tên, repo, bản phát hành, SHA-256...),
không dùng code của Recompa. Giữ nguyên id + các cột viết tay (data_files, screenshot_override, store_url)
của port đã có, để máy khách đang theo dõi port không bị đổi id.
"""
import csv, io, json, sys, urllib.request
from datetime import datetime, timedelta, timezone

SOURCES = [
    "https://recompa.app/index.json",
    "https://files.recompa.app/index.json",
    "https://recompa-web.recompa.workers.dev/files/index.json",
]
OUT = "ports/catalog.csv"
TITLE = "Danh sách game port cho Android"
HEADER = ["STT", "Tên game", "Tên Port", "Nền tảng", "Dung lượng", "Phiên bản hiện tại", "Lần update mới nhất",
          "Nguồn tải Port", "Nguồn tải game", "Hướng dẫn", "id", "package", "sha256", "size_bytes", "repo",
          "apk_name", "min_sdk", "abi", "vulkan", "cover", "screenshots", "genres", "port_type", "data_files",
          "description", "signer_sha256", "screenshot_override", "store_url"]
KEEP = ["data_files", "screenshot_override", "store_url"]       # cột viết tay: giữ nếu đã có
VN = timezone(timedelta(hours=7))

def fetch():
    last = None
    for u in SOURCES:
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "RetroLauncher-catalog"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except Exception as e:
            last = e
            print("Không lấy được", u, e, file=sys.stderr)
    raise SystemExit(f"Không nguồn nào trả về index.json: {last}")

def size_text(n):
    if not n:
        return ""
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{n} B"
        n /= 1024

def date_text(s):
    if not s:
        return ""
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(VN)
        return d.strftime("%d/%m/%Y %H:%M:%S")
    except Exception:
        return s

def pick_fork(forks):
    """Chọn bản nên cài: có bản phát hành, ưu tiên kênh stable, đã xác minh, chính chủ, mới nhất."""
    live = [f for f in forks if f.get("release")]
    if not live:
        return None
    def key(f):
        return (f.get("channel", "stable") == "stable", bool(f.get("verified")), bool(f.get("official")),
                f["release"].get("published_at") or "")
    return max(live, key=key)

def pick_asset(rel):
    assets = [rel["asset"]] + rel.get("variants", [])
    def score(a):
        abis = a.get("abis") or []
        name = a.get("name", "").lower()
        s = 0
        if "arm64-v8a" in abis or "arm64" in name or "aarch64" in name: s += 10
        if not abis: s += 3                              # bản universal
        if "x86" in name: s -= 20
        return s
    return max(assets, key=score)

def game_source(platform_name):
    if platform_name == "PC":
        return "File game PC gốc của bạn"
    if platform_name in ("Khác", "", None):
        return "File game gốc của bạn"
    return f"Bản game {platform_name} của bạn"

def main():
    idx = fetch()
    plats = {p["id"]: p["name"] for p in idx.get("platforms", [])}
    old_rows = list(csv.reader(open(OUT, encoding="utf-8")))[2:] if True else []
    hi = {h: i for i, h in enumerate(HEADER)}
    old_by_repo, old_by_pkg = {}, {}
    for r in old_rows:
        r = r + [""] * (len(HEADER) - len(r))
        old_by_repo[r[hi["repo"]].lower()] = r
        if r[hi["package"]]:
            old_by_pkg[r[hi["package"]]] = r

    out = []
    for p in idx["ports"]:
        f = pick_fork(p.get("forks", []))
        if not f:
            continue
        rel = f["release"]
        a = pick_asset(rel)
        if not a.get("url", "").startswith("https://"):
            continue
        req = p.get("requirements", {})
        art, media = p.get("art") or {}, p.get("media") or {}
        pname = plats.get(p.get("original_platform"), p.get("original_platform", ""))
        if pname.lower() in ("other", "others", "otra", "otro", "otros", "otras"):
            pname = "Khác"
        old = old_by_repo.get(f["repo"].lower()) or (old_by_pkg.get(f.get("package")) if f.get("package") else None)
        data_files = "|".join(
            f"{x['id']}:{(x.get('delivery') or {}).get('filename') or ''}"
            for x in p.get("assets", []) if (x.get("delivery") or {}).get("mode") == "shared_folder"
        )
        shots = art.get("screenshots") or media.get("screenshots") or []
        row = {
            "Tên game": p.get("game") or p["name"],
            "Tên Port": f.get("name") or p["name"],
            "Nền tảng": pname,
            "Dung lượng": size_text(a.get("size")),
            "Phiên bản hiện tại": rel.get("tag", ""),
            "Lần update mới nhất": date_text(rel.get("published_at")),
            "Nguồn tải Port": a["url"],
            "Nguồn tải game": game_source(pname),
            "Hướng dẫn": f"https://github.com/{f['repo']}",
            "id": old[hi["id"]] if old else p["id"],
            "package": f.get("package") or "",
            "sha256": (a.get("sha256") or "").lower(),
            "size_bytes": str(a.get("size") or ""),
            "repo": f["repo"],
            "apk_name": a.get("name", ""),
            "min_sdk": str(req.get("min_sdk", "")),
            "abi": ",".join(req.get("abi", [])),
            "vulkan": "x" if req.get("vulkan") else "",
            "cover": art.get("cover") or art.get("igdb_cover") or media.get("icon") or "",
            "screenshots": "|".join(shots),
            "genres": ",".join(p.get("genres", [])),
            "port_type": p.get("type", ""),
            "data_files": data_files,
            "description": (p.get("description") or "").replace("\n", " ").strip(),
            "signer_sha256": (f.get("signer_sha256") or "").lower(),
            "screenshot_override": "",
            "store_url": "",
        }
        if old:
            for k in KEEP:
                if old[hi[k]]:
                    row[k] = old[hi[k]]
        out.append(row)

    out.sort(key=lambda r: r["Tên game"].lower())
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow([TITLE] + [""] * (len(HEADER) - 1))
    w.writerow(HEADER)
    for n, r in enumerate(out, 1):
        r["STT"] = str(n)
        w.writerow([r[h] for h in HEADER])
    new = buf.getvalue()
    if new == open(OUT, encoding="utf-8").read():
        print("Không có gì mới"); return
    open(OUT, "w", encoding="utf-8").write(new)
    old_repos = set(old_by_repo)
    added = [r["Tên Port"] for r in out if r["repo"].lower() not in old_repos]
    print(f"{len(out)} port (trước: {len(old_rows)}), mới: {len(added)}")
    for a in added[:50]:
        print("  +", a)

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Tra bản mới nhất của mọi giả lập trong emulators.json -> ghi emulators-latest.json.

Chạy hằng ngày bằng GitHub Actions (có token nên không bị giới hạn 60 lượt/giờ).
App trên máy chỉ đọc 1 file này qua raw.githubusercontent.com thay vì hỏi GitHub API từng giả lập.
Cách chọn file .apk giống app (EmuCatalog.pickApk): lọc theo "asset", ưu tiên arm64/universal.
"""
import json, os, re, sys, urllib.request
from datetime import datetime, timezone

TOKEN = os.environ.get("GITHUB_TOKEN", "")

def get(url, api=False):
    req = urllib.request.Request(url, headers={"User-Agent": "RetroLauncher-resolver"})
    if api:
        req.add_header("Accept", "application/vnd.github+json")
        if TOKEN:
            req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")

def score(name):
    s = name.lower(); v = 0
    if "arm64" in s or "aarch64" in s or "v8a" in s: v += 10
    if "universal" in s: v += 6
    if "x86" in s or "x64" in s: v -= 20
    if "armeabi" in s or "v7a" in s or "arm32" in s: v -= 8
    if "debug" in s or "unsigned" in s: v -= 5
    if "legacy" in s or "chromeos" in s: v -= 3
    return v

def find_apks(o, asset):
    apks = [a for a in o.get("assets", []) if a["name"].lower().endswith(".apk")]
    if asset:
        rx = re.compile(asset, re.I)
        apks = [a for a in apks if rx.search(a["name"])]
    return apks

def from_github(repo, asset, tag_from=None):
    o = json.loads(get(f"https://api.github.com/repos/{repo}/releases/latest", api=True))
    apks = find_apks(o, asset)
    if not apks:
        # Bản "Latest" không phải app Android (vd. bản iOS, driver Turnip): lấy bản chính thức gần nhất có .apk đúng
        for r in json.loads(get(f"https://api.github.com/repos/{repo}/releases?per_page=40", api=True)):
            if r.get("draft") or r.get("prerelease"):
                continue
            apks = find_apks(r, asset)
            if apks:
                o = r
                break
    if not apks:
        return None
    a = max(apks, key=lambda a: score(a["name"]))  # max giữ phần tử đầu khi bằng điểm, giống Kotlin maxByOrNull
    d = a.get("digest") or ""
    tag = o.get("tag_name", "")
    if tag_from == "date":            # tag là mã commit, không so sánh được: dùng ngày phát hành
        tag = (o.get("published_at") or "")[:10] or tag
    elif tag_from == "name":          # số phiên bản nằm trong tên bản phát hành
        m = re.search(r"\d+(?:\.\d+)+", o.get("name") or "")
        tag = m.group(0) if m else tag
    return {"tag": tag, "url": a["browser_download_url"], "name": a["name"],
            "size": a.get("size", 0), "sha": d[7:].lower() if d.startswith("sha256:") else ""}

def ver_key(v):
    return [int(x) for x in re.findall(r"\d+", v)]

def from_direct(d):
    html = get(d["index"])
    vs = []
    for m in re.finditer(d["match"], html):
        if m.group(1) and m.group(1) not in vs:
            vs.append(m.group(1))
    if not vs:
        return None
    v = vs[0] if d.get("pick", "first") == "first" else max(vs, key=ver_key)
    url = d["url"].replace("{v}", v)
    return {"tag": v, "url": url, "name": url.rsplit("/", 1)[-1], "size": 0, "sha": ""}

def main():
    src = json.load(open("emulators.json", encoding="utf-8"))
    old = {}
    if os.path.exists("emulators-latest.json"):
        old = json.load(open("emulators-latest.json", encoding="utf-8")).get("releases", {})
    out, errors = {}, []
    for e in src["emulators"]:
        try:
            r = None
            if e.get("direct"):
                r = from_direct(e["direct"])
            elif e.get("repo"):
                r = from_github(e["repo"], e.get("asset"), e.get("tag"))
            else:
                continue
            if r:
                out[e["id"]] = r
            else:
                errors.append(f"{e['id']}: không thấy file .apk")
        except Exception as ex:
            errors.append(f"{e['id']}: {ex}")
            if e["id"] in old:            # lỗi tạm thời: giữ kết quả cũ
                out[e["id"]] = old[e["id"]]
    if out == old:
        print("Không có gì mới"); 
    data = {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if out != old else
            json.load(open("emulators-latest.json")).get("updated", ""),
            "releases": out}
    json.dump(data, open("emulators-latest.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    for x in errors:
        print("LỖI", x, file=sys.stderr)

if __name__ == "__main__":
    main()

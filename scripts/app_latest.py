"""Ghi app-latest.json từ bản phát hành mới nhất (app đọc file này thay cho API GitHub, không bị giới hạn lượt hỏi)."""
import json, os, urllib.request
repo = os.environ["GITHUB_REPOSITORY"]
req = urllib.request.Request(f"https://api.github.com/repos/{repo}/releases/latest",
    headers={"Authorization": f"Bearer {os.environ['GH_TOKEN']}", "Accept": "application/vnd.github+json"})
r = json.load(urllib.request.urlopen(req))
apks = [a for a in r.get("assets", []) if a["name"].lower().endswith(".apk")]
if not apks:
    raise SystemExit("Bản phát hành mới nhất chưa có file .apk")
a = apks[0]
out = {"tag": r["tag_name"], "notes": r.get("body") or "", "apk_url": a["browser_download_url"],
       "apk_name": a["name"], "size": a["size"], "sha256": (a.get("digest") or "").replace("sha256:", "")}
with open("app-latest.json", "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
    f.write("\n")
print(out["tag"], out["sha256"])

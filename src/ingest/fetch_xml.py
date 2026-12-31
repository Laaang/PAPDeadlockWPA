from pathlib import Path
import httpx
import xml.etree.ElementTree as ET

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = PROJECT_ROOT / "data" / "raw" / "xml"

BASE_URL = "https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/?appid=1422450&count=200&format=xml"


def fetch_xml(force: bool = False) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    dest = OUT_DIR / "steam_news.xml"

    if dest.exists() and not force:
        print("[SKIP] steam_news.xml already exists. Use force=True to overwrite.")
    else:
        print("[GET] steam_news.xml ...")
        response = httpx.get(BASE_URL, follow_redirects=True, timeout=30.0)
        response.raise_for_status()

        dest.write_bytes(response.content)

        size_kb = len(response.content) / 1024
        print(f"[OK] steam_news.xml ({size_kb:.1f} KB)")

    root = ET.fromstring(dest.read_bytes())
    news_items = root.findall(".//newsitem")
    print(f"[INFO] Pronadjeno {len(news_items)} novih objava.")
    if news_items:
        print(f"[PRVI] {news_items[0].findtext('title')}")
        print(f"[POSLJEDNJI] {news_items[-1].findtext('title')}")

if __name__ == "__main__":
    fetch_xml()

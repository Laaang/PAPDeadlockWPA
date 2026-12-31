from io import BytesIO
import json
from pathlib import Path
import httpx
from PIL import Image


PROJECT_ROOT = Path(__file__).resolve().parents[2]
JSON_DIR = PROJECT_ROOT / "data" / "raw" / "json"
IMG_DIR = PROJECT_ROOT / "data" / "raw" / "images"


def collect_image_tasks() -> list[tuple[Path, str]]:
    tasks: list[tuple[Path, str]] = []

    heroes = json.loads((JSON_DIR / "heroes.json").read_text(encoding="utf-8"))
    for h in heroes:
        if h.get("player_selectable") and not h.get("disabled"):
            url = h["images"]["icon_hero_card"]
            dest = IMG_DIR / "heroes" / f"{h['id']}.png"
            tasks.append((dest, url))
    items = json.loads((JSON_DIR / "items.json").read_text(encoding="utf-8"))
    for i in items:
        if i.get("type") == "upgrade" and not i.get("disabled"):
            url = i["shop_image"]
            dest = IMG_DIR / "items" / f"{i['id']}.png"
            tasks.append((dest, url))
    ranks = json.loads((JSON_DIR / "ranks.json").read_text(encoding="utf-8"))
    for r in ranks:
        url = r["images"]["large"]
        dest = IMG_DIR / "ranks" / f"tier_{r['tier']}.png"
        tasks.append((dest, url))
    minimap = json.loads((JSON_DIR / "map.json").read_text(encoding="utf-8"))
    url = minimap["images"]["minimap"]
    dest = IMG_DIR / "map" / "minimap.png"
    tasks.append((dest, url))
    return tasks

def fetch_images(force: bool = False) -> None:
    tasks = collect_image_tasks()
    print(f"[INFO] Total images: {len(tasks)}")

    downloaded = 0
    skipped = 0
    failed = 0

    with httpx.Client(follow_redirects=True, timeout=30.0) as client:
        for index, (dest, url) in enumerate(tasks, start=1):
            dest.parent.mkdir(parents= True, exist_ok=True)

            if dest.exists() and not force:
                skipped +=1
                continue

            try:
                response = client.get(url, timeout=30.0, follow_redirects=True)
                response.raise_for_status()

                with Image.open(BytesIO(response.content)) as img:
                    img.verify()
                dest.write_bytes(response.content)
                downloaded += 1
            except (httpx.HTTPError,OSError) as err:
                failed += 1
                print(f"[FAIL] Failed to download {dest.name}: {err}")
            if index % 50 == 0:
                print(f"[PROGRESS] {index}/{len(tasks)} ...")

    print("[DONE] Images")
    print(f"       Downloaded: {downloaded}")
    print(f"       Skipped:    {skipped}")
    print(f"       Failed:     {failed}")

if __name__ == "__main__":
    fetch_images()
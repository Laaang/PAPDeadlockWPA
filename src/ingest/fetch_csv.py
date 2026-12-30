from pathlib import Path
import httpx

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = PROJECT_ROOT / "data" / "raw" / "csv"

BASE_URL = "https://raw.githubusercontent.com/deadlock-wiki/deadlock-data/master/data"

FILES = {
        "hero-data.csv": f"{BASE_URL}/csv/hero-data.csv",
        "item-data.csv": f"{BASE_URL}/csv/item-data.csv",
        "item-component-tree.txt": f"{BASE_URL}/item-component-tree.txt",
}


def fetch_csv_files(force: bool = False) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    for filename, url in FILES.items():
        dest = OUT_DIR / filename

        if dest.exists() and not force:
            print(f"[SKIP] {filename} already exists. Use force=True to overwrite.")
            continue
    
        print(f"[GET] {filename} ...")
        response = httpx.get(url, follow_redirects=True, timeout=30.0)
        response.raise_for_status()

        dest.write_bytes(response.content)

        size_kb = len(response.content) / 1024
        print(f"[OK] {filename} ({size_kb:.1f} KB)")


if __name__ == "__main__":
        fetch_csv_files()


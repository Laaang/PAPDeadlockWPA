from pathlib import Path
import httpx
import time

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = PROJECT_ROOT / "data" / "raw" / "json"

BASE_URL = "https://api.deadlock-api.com"

ASSET_ENDPOINTS = {
    "heroes.json": "/v1/assets/heroes",
    "items.json": "/v1/assets/items",
    "ranks.json": "/v1/assets/ranks",
    "map.json": "/v1/assets/map",
}
RANK_BRACKETS = {
    "low": {"max_average_badge": 36},
    "mid": {"min_average_badge": 41, "max_average_badge": 76},
    "high": {"min_average_badge": 81, "max_average_badge": 116},
}
ANALYTICS_ENDPOINTS = {
    "item_stats": "/v1/analytics/item-stats",
    "item_wpa_stats": "/v1/analytics/item-wpa-stats",
    "hero_stats": "/v1/analytics/hero-stats",
    "kill_death_stats": "/v1/analytics/kill-death-stats",
}



def get_with_retry(
    url: str,
    params: dict | None = None,
    max_attempts: int = 3,
) -> httpx.Response:
    for attempt in range(1, max_attempts + 1):
        response = httpx.get(url, params=params, follow_redirects=True, timeout=60.0)

        if response.status_code in (429, 502, 503, 504):
            wait_s = min(float(response.headers.get("Retry-After", attempt * 2)), 15.0)
            print(f"[WAIT] HTTP {response.status_code}, waiting {wait_s:.0f}s (attempt {attempt}/{max_attempts})...")
            time.sleep(wait_s)
            continue

        response.raise_for_status()
        return response

    response.raise_for_status()
    return response


def fetch_assets(force: bool = False) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    for filename, endpoint in ASSET_ENDPOINTS.items():
        dest = OUT_DIR / filename

        if dest.exists() and not force:
            print(f"[SKIP] {filename} already exists. Use force=True to overwrite.")
            continue
    
        print(f"[GET] {filename} ...")
        response = get_with_retry(f"{BASE_URL}{endpoint}")
        data = response.json()
        
        dest.write_bytes(response.content)

        size_kb = len(response.content) / 1024
        print(f"[OK] {filename} ({size_kb:.1f} KB)")

        time.sleep(0.5)

def fetch_analytics(force: bool = False) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    for rank_key, bracket in RANK_BRACKETS.items():
        for name, endpoint in ANALYTICS_ENDPOINTS.items():
            filename = f"{name}_{rank_key}.json"
            dest = OUT_DIR / filename

            if dest.exists() and not force:
                print(f"[SKIP] {filename} already exists. Use force=True to overwrite.")
                continue

            print(f"[GET] {filename} ...")
            try:
                response = get_with_retry(f"{BASE_URL}{endpoint}", params=bracket)
            except httpx.HTTPError as err:
                print(f"[FAIL] {filename}: {err}")
                continue
            data = response.json()
            dest.write_bytes(response.content)

            size_kb = len(response.content) / 1024
            print(f"[OK] {filename} ({size_kb:.1f} KB)")

            time.sleep(1)


if __name__ == "__main__":
        fetch_assets()
        fetch_analytics()  


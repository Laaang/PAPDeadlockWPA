from pathlib import Path
import duckdb
import httpx

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = PROJECT_ROOT / "data" / "raw" / "parquet"

MANIFEST_URL = "https://data.deadlock-api.com/v2/manifest.json"
PUBLIC_URL = "https://data.deadlock-api.com"

HF_BASE = (
        "https://huggingface.co/datasets/0xPayne/deadlock-purchase-context"
        "/resolve/main/processed"
    )


def get_latest_vortex_urls(n_files: int = 5) -> list[str]:

    response = httpx.get(MANIFEST_URL, follow_redirects=True, timeout=30.0)
    response.raise_for_status()
    data = response.json()["tables"]["match_player"]["files"]
    deltas = [f for f in data if f.get("kind") == "delta"]
    latest = deltas[-n_files:]
    urls = []
    for f in latest:
        urls.append(f"{PUBLIC_URL}/{f['key']}")
    return urls


def fetch_datalake(con: duckdb.DuckDBPyConnection, force: bool = False) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stats_dest = OUT_DIR / "match_player_stats.parquet"
    purchases_dest = OUT_DIR / "match_item_purchases.parquet"

    if stats_dest.exists() and purchases_dest.exists() and not force:
        print("[SKIP] Data Lake parquet datoteke već postoje.")
        return

    urls = get_latest_vortex_urls(n_files=5)
    print(f"[INFO] Spajam {len(urls)} zadnjih delta datoteka iz Data Lakea...")

    # Privremeni VIEW koji spaja sve odabrane .vortex datoteke u jednu tablicu
    union_sql = " UNION ALL ".join(f"SELECT * FROM {repr(u)}" for u in urls)
    con.execute(f"CREATE OR REPLACE TEMP VIEW raw_matches AS {union_sql}")

    # Zajednički filter valjanih Ranked matcheva (koristimo u oba upita ispod)
    valid_filter = """
        game_mode = 'Normal'
        AND match_mode = 'Ranked'
        AND match_outcome = 'TeamWin'
        AND duration_s >= 900
        AND abandon_match_time_s = 0
        AND average_badge IS NOT NULL
        AND (not_scored IS NULL OR NOT not_scored)
    """

    # 1. Konačne metrike po igraču i matchu
    if not stats_dest.exists() or force:
        print("[GET] Generiram match_player_stats.parquet ...")
        stats_sql = f"""
                SELECT DISTINCT
                    match_id,
                    player_slot,
                    hero_id,
                    average_badge,
                    duration_s,
                    won,
                    kills,
                    deaths,
                    assists,
                    net_worth,
                    ROUND(net_worth * 60.0 / duration_s, 1) AS souls_per_min,
                    last_hits,
                    denies,
                    COALESCE(list_last("stats.player_damage"), 0) AS hero_damage,
                    COALESCE(list_last("stats.boss_damage"), 0) AS objective_damage,
                    start_time AS match_start_time
                FROM raw_matches
                WHERE {valid_filter}
            """
        con.execute(f"""COPY ({stats_sql}) TO {repr(str(stats_dest))} (FORMAT PARQUET)""")

    # 2. Pojedinačne kupnje itema kroz sve rankove
    if not purchases_dest.exists() or force:
        print("[GET] Generiram match_item_purchases.parquet ...")
        purchases_sql = f"""
                SELECT 
                    match_id,
                    player_slot,
                    hero_id,
                    average_badge,
                    won,
                    UNNEST("items.item_id") AS item_id,
                    UNNEST("items.game_time_s") AS purchase_time_s,
                    UNNEST("items.sold_time_s") AS sold_time_s
                FROM raw_matches
                WHERE {valid_filter}
            """
        con.execute(f"""COPY ({purchases_sql}) TO {repr(str(purchases_dest))} (FORMAT PARQUET)""")

    # Brza provjera broja redaka u novim datotekama
    for path in (stats_dest, purchases_dest):
        rows = con.sql(f"SELECT COUNT(*) FROM {repr(str(path))}").fetchall()[0][0]
        size_mb = path.stat().st_size / 1024 / 1024
        print(f"[OK] {path.name}: {rows} redaka ({size_mb:.1f} MB)")

def fetch_hf_purchase_context(con: duckdb.DuckDBPyConnection, force: bool = False) -> None:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        dest = OUT_DIR / "hf_purchase_context.parquet"

        if dest.exists() and not force:
            print("[SKIP] hf_purchase_context.parquet već postoji.")
            return

        print("[GET] Generiram hf_purchase_context.parquet s Hugging Facea ...")
        purchases_url = f"{HF_BASE}/purchases.parquet"
        outcomes_url = f"{HF_BASE}/outcomes.parquet"

        hf_sql = f"""
            SELECT
                p.match_id,
                p.hero_id,
                p.item_id,
                o.average_badge,
                p.game_time AS purchase_time_s,
                p.net_worth AS net_worth_at_purchase,
                (p.team_net_worth - p.enemy_net_worth) AS team_soul_diff,
                p.won
            FROM '{purchases_url}' AS p
            JOIN '{outcomes_url}' AS o
              ON p.match_id = o.match_id
             AND p.player_slot = o.player_slot
             AND p.purchase_index = o.purchase_index
            WHERE p.match_id % 6 = 0
        """
        con.execute(f"COPY ({hf_sql}) TO '{dest}' (FORMAT PARQUET)")

        rows = con.sql(f"SELECT COUNT(*) FROM '{dest}'").fetchall()[0][0]
        size_mb = dest.stat().st_size / 1024 / 1024
        print(f"[OK] {dest.name}: {rows} redaka ({size_mb:.1f} MB)")



if __name__ == "__main__":
    con = duckdb.connect()
    con.execute("LOAD vortex;")
    fetch_datalake(con)
    fetch_hf_purchase_context(con)

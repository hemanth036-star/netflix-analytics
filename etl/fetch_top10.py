"""ETL: Netflix official Top 10 (global + by country) + catalog cleaning.

Netflix publishes its Top 10 every Tuesday at https://www.netflix.com/tudum/top10
as downloadable Excel files. This script downloads them, normalises the columns
and saves compressed CSVs that the dashboard reads.

Usage:
    python -m etl.fetch_top10           # download real data from Netflix
    python -m etl.fetch_top10 --demo    # synthetic data with the same schema (offline)
"""
import argparse
import io
import ssl
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
GLOBAL_OUT = DATA / "top10_global.csv.gz"
COUNTRY_OUT = DATA / "top10_countries.csv.gz"
TITLES_RAW = DATA / "raw" / "netflix_titles.csv"
TITLES_OUT = DATA / "catalog_clean.csv.gz"

BASES = ["https://www.netflix.com/tudum/top10/data/", "https://top10.netflix.com/data/"]
FILES = {"global": "all-weeks-global.xlsx", "countries": "all-weeks-countries.xlsx"}

GLOBAL_COLS = ["week", "category", "weekly_rank", "show_title", "season_title",
               "weekly_hours_viewed", "runtime", "weekly_views",
               "cumulative_weeks_in_top_10"]
COUNTRY_COLS = ["country_name", "country_iso2", "week", "category", "weekly_rank",
                "show_title", "season_title", "cumulative_weeks_in_top_10"]


# ---------------------------------------------------------------- download
def _ssl_context():
    """Use certifi's certificate bundle so HTTPS works on every OS
    (python.org builds on macOS ship without system certificates)."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def download(name: str, retries: int = 3) -> bytes:
    for base in BASES:
        url = base + FILES[name]
        for attempt in range(1, retries + 1):
            try:
                req = Request(url, headers={"User-Agent": "Mozilla/5.0 (analytics project)"})
                with urlopen(req, timeout=60, context=_ssl_context()) as r:
                    data = r.read()
                print(f"  downloaded {FILES[name]} ({len(data) / 1e6:.1f} MB) from {base}")
                return data
            except Exception as e:
                print(f"  {url}: attempt {attempt} failed ({str(e)[:70]})")
                time.sleep(2 * attempt)
    sys.exit(f"Could not download {FILES[name]}. Check your internet connection, "
             "or open https://www.netflix.com/tudum/top10 to check the files are still published.")


def normalise(df: pd.DataFrame, cols: list) -> pd.DataFrame:
    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    missing = [c for c in ["week", "category", "weekly_rank", "show_title"] if c not in df.columns]
    if missing:
        sys.exit(f"Unexpected file format, missing {missing}. Columns found: {list(df.columns)}")
    for c in cols:
        if c not in df.columns:
            df[c] = np.nan
    df = df[cols].copy()
    df["week"] = pd.to_datetime(df["week"]).dt.date
    df["season_title"] = df["season_title"].replace({"N/A": np.nan})
    # one display name: "Show: Season 2" for TV, the film title otherwise
    df["title"] = df["season_title"].fillna(df["show_title"])
    return df


# ---------------------------------------------------------------- demo data
def make_demo(weeks: int = 104):
    """Synthetic data with the real schema, so the app can be built and tested offline."""
    rng = np.random.default_rng(7)
    end = pd.Timestamp("2026-12-20")
    week_list = pd.date_range(end=end, periods=weeks, freq="W-SUN")
    cats = {"Films (English)": "F", "Films (Non-English)": "FN",
            "TV (English)": "T", "TV (Non-English)": "TN"}
    words = ["Shadow", "Crown", "Heist", "Ocean", "Night", "Kingdom", "Echo", "Signal", "Garden",
             "Fire", "Paper", "Storm", "Silent", "Wild", "Glass", "Iron", "Lost", "Golden"]
    countries = [("India", "IN"), ("United States", "US"), ("Brazil", "BR"), ("United Kingdom", "GB"),
                 ("Japan", "JP"), ("South Korea", "KR"), ("Germany", "DE"), ("France", "FR"),
                 ("Mexico", "MX"), ("Spain", "ES"), ("Nigeria", "NG"), ("Australia", "AU"),
                 ("Canada", "CA"), ("Indonesia", "ID"), ("Turkey", "TR"), ("Italy", "IT")]
    g_rows, c_rows = [], []
    for cat, code in cats.items():
        is_tv, eng = cat.startswith("TV"), "Non" not in cat
        live = []   # [title, base_hours, age, runtime]
        n = 0
        for w in week_list:
            for t in live:
                t[2] += 1
            live = [t for t in live if rng.random() > 0.25 + 0.05 * t[2]]
            while len(live) < 10:
                n += 1
                name = f"{rng.choice(words)} {rng.choice(words)}" + (f": Season {rng.integers(1, 4)}" if is_tv else "")
                base = rng.lognormal(17.3 if is_tv else 16.6, 0.7) * (1 if eng else 0.6)
                live.append([f"{name} [{code}{n}]", base, 0, rng.uniform(1.5, 9) if is_tv else rng.uniform(1.4, 2.4)])
            ranked = sorted(live, key=lambda t: -t[1] * 0.72 ** t[2])
            for rank, (name, base, age, rt) in enumerate(ranked, 1):
                hours = base * 0.72 ** age * rng.uniform(0.85, 1.15)
                show = name.split(":")[0] if is_tv else name
                g_rows.append({"week": w.date(), "category": cat, "weekly_rank": rank,
                               "show_title": show, "season_title": name if is_tv else np.nan,
                               "weekly_hours_viewed": round(hours, -5), "runtime": round(rt, 1),
                               "weekly_views": round(hours / rt, -4),
                               "cumulative_weeks_in_top_10": age + 1, "title": name})
            # country charts: subset of the global titles, reshuffled per country
            ccat = "TV" if is_tv else "Films"
            for cn, iso in countries:
                local = [t for t in ranked if rng.random() < (0.85 if eng or iso in ("IN", "KR", "JP", "ES", "MX") else 0.55)]
                for rank, t in enumerate(sorted(local, key=lambda t: -t[1] * rng.uniform(0.5, 1.5))[:10], 1):
                    c_rows.append({"country_name": cn, "country_iso2": iso, "week": w.date(),
                                   "category": ccat, "weekly_rank": rank,
                                   "show_title": t[0].split(":")[0] if is_tv else t[0],
                                   "season_title": t[0] if is_tv else np.nan,
                                   "cumulative_weeks_in_top_10": t[2] + 1, "title": t[0]})
    return pd.DataFrame(g_rows), pd.DataFrame(c_rows)


# ---------------------------------------------------------------- catalog
def clean_catalog() -> pd.DataFrame:
    df = pd.read_csv(TITLES_RAW)
    df["date_added"] = pd.to_datetime(df["date_added"].str.strip(), format="%B %d, %Y", errors="coerce")
    df["year_added"] = df["date_added"].dt.year
    df["minutes"] = df["duration"].str.extract(r"(\d+) min").astype(float)
    df["seasons"] = df["duration"].str.extract(r"(\d+) Season").astype(float)
    df["primary_country"] = df["country"].str.split(",").str[0].str.strip()
    df["genres"] = df["listed_in"]
    df["age_on_arrival"] = df["year_added"] - df["release_year"]
    keep = ["show_id", "type", "title", "director", "primary_country", "country", "date_added",
            "year_added", "release_year", "rating", "minutes", "seasons", "genres",
            "age_on_arrival"]
    return df[keep]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true", help="synthetic Top 10 data (offline)")
    args = ap.parse_args()
    DATA.mkdir(exist_ok=True)

    if args.demo:
        print("Generating demo Top 10 data (synthetic)...")
        g, c = make_demo()
    else:
        print("Downloading Netflix Top 10...")
        g = normalise(pd.read_excel(io.BytesIO(download("global"))), GLOBAL_COLS)
        c = normalise(pd.read_excel(io.BytesIO(download("countries"))), COUNTRY_COLS)

    g.to_csv(GLOBAL_OUT, index=False, compression="gzip")
    c.to_csv(COUNTRY_OUT, index=False, compression="gzip")
    print(f"  global:    {len(g):>8,} rows | {g.week.nunique()} weeks | {g.week.min()} -> {g.week.max()}")
    print(f"  countries: {len(c):>8,} rows | {c.country_name.nunique()} countries")

    cat = clean_catalog()
    cat.to_csv(TITLES_OUT, index=False, compression="gzip")
    print(f"  catalog:   {len(cat):>8,} titles")
    print("Done.")


if __name__ == "__main__":
    main()

# 🎬 Netflix OTT Analytics

**Viewership and content analytics on Netflix's official Top 10 data**, covering global charts and 90+ countries and refreshed automatically every week, plus an analysis of the Netflix catalog.

🔗 **Live dashboard:** https://netflix-analyticsss.streamlit.app/

![dashboard](docs/dashboard.png)

---

## Problem
OTT platforms decide what to produce, license and promote based on what audiences actually watch. Netflix publishes weekly Top 10 data, but only as raw spreadsheets. This project turns it into a dashboard that answers:
- What is trending this week, and what's new vs returning?
- How quickly does interest in a title fade?
- Which titles are global hits vs local hits?
- How big is non-English content becoming?
- What does the catalog look like (genres, countries, formats)?

## Features
| Tab | What it shows |
|---|---|
| 🔥 **This week** | Top 10 for all 4 lists (Films/TV × English/Non-English) by hours viewed, new entries highlighted, week-over-week change |
| 📈 **Trends** | Weekly hours by list, any title's run (hours, rank, weeks), longest-running titles, biggest single weeks |
| 🌍 **Countries** | Any country's current Top 10, a world map of where a title charted, global hits ranked by reach |
| 🎞️ **Catalog** | Titles added per year, top countries of origin, top genres, movie length distribution |
| 💡 **Insights** | Non-English share of viewing over time, staying power by list, viewing decay curve after debut |

## Key findings
> Fill in after running on real data (open the Insights tab).
1. Non-English titles account for **X%** of Top 10 viewing hours.
2. A typical title keeps only **X%** of its debut-week hours by week 3, so viewing is heavily front-loaded.
3. **TV / Films** stay longer in the Top 10 (**X** vs **Y** weeks on average).
4. The widest-reaching title of the last 12 weeks charted in **X** countries.

## Architecture
```
netflix.com/tudum/top10 (Excel, updated every Tuesday)
        │  GitHub Actions, every Wednesday
        ▼
  etl/fetch_top10.py  → download (with retries + fallback URL) → normalise columns
        │
        ▼
  data/*.csv.gz  (global Top 10, country Top 10, cleaned catalog)
        │
        ▼
  Streamlit + Plotly dashboard  (auto-redeploys on each data commit)
```

## Data
| Dataset | Source | Size |
|---|---|---|
| Global Top 10 (weekly hours viewed, views, rank, weeks in Top 10) | [Netflix Top 10](https://www.netflix.com/tudum/top10) | ~40 rows/week since mid-2021 |
| Country Top 10 (rank per country) | Netflix Top 10 | 90+ countries |
| Catalog (type, genre, country, duration, rating) | Netflix titles dataset (public, up to 2021) | 7,787 titles |

## Tech stack
Python · pandas · Plotly · Streamlit · GitHub Actions

## Run locally
```bash
git clone https://github.com/<you>/netflix-analytics.git
cd netflix-analytics
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m etl.fetch_top10            # real data from Netflix (use --demo if offline)
python -m streamlit run app/streamlit_app.py
```

## Project structure
```
├── etl/fetch_top10.py                 # download + clean Top 10 and catalog
├── app/streamlit_app.py               # dashboard
├── data/raw/netflix_titles.csv        # catalog source
├── data/*.csv.gz                      # processed data (refreshed weekly)
└── .github/workflows/weekly_refresh.yml
```

## Limitations and next steps
- Netflix only publishes the **Top 10**, so titles outside it have no viewing data.
- Country lists give rank only, not hours.
- The catalog snapshot is from 2021. Next: join with the TMDB API for genres, ratings and cast of Top 10 titles, and forecast a new title's week-4 hours from its debut week.

*Independent analysis of publicly available data. Not affiliated with Netflix.*

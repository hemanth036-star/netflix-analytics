"""Netflix OTT Analytics - Streamlit dashboard.

Run:  python -m streamlit run app/streamlit_app.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))
from etl.fetch_top10 import COUNTRY_OUT, GLOBAL_OUT, TITLES_OUT  # noqa: E402

# ---------- palette (validated reference palette, fixed order) ----------
BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
GRAY, TEXT, TEXT2, GRID = "#9c9c9c", "#191919", "#666666", "#e6e6e6"
CAT_COLORS = {"Films (English)": BLUE, "Films (Non-English)": ORANGE,
              "TV (English)": AQUA, "TV (Non-English)": YELLOW}
SEQ = [[0, "#cce3fd"], [0.5, "#519ced"], [1, "#0e3d7e"]]

st.set_page_config(page_title="Netflix OTT Analytics", page_icon="🎬", layout="wide")


def style(fig, height=380):
    fig.update_layout(
        height=height, margin=dict(l=10, r=10, t=40, b=10),
        plot_bgcolor="white", paper_bgcolor="white",
        font=dict(color=TEXT, size=13), title_font=dict(size=15),
        hoverlabel=dict(bgcolor="white", font_color=TEXT),
        legend=dict(orientation="h", y=-0.15, x=0), bargap=0.25,
    )
    fig.update_xaxes(showgrid=False, linecolor=GRID, tickfont_color=TEXT2)
    fig.update_yaxes(gridcolor=GRID, zerolinecolor="#cccccc", tickfont_color=TEXT2)
    return fig


def mhours(v) -> str:
    return f"{v / 1e6:,.1f}M" if v >= 1e6 else f"{v / 1e3:,.0f}K"


@st.cache_data(ttl=3600)
def load():
    g = pd.read_csv(GLOBAL_OUT, parse_dates=["week"])
    c = pd.read_csv(COUNTRY_OUT, parse_dates=["week"])
    cat = pd.read_csv(TITLES_OUT, parse_dates=["date_added"])
    return g, c, cat


if not GLOBAL_OUT.exists():
    st.error("No data found. Run `python -m etl.fetch_top10` first.")
    st.stop()

g, c, cat = load()
latest = g.week.max()

st.title("🎬 Netflix OTT Analytics")
st.caption(f"Official Netflix Top 10 · {g.week.nunique()} weeks · {c.country_name.nunique()} countries · "
           f"latest week ending **{latest:%d %b %Y}** · catalog of {len(cat):,} titles")

t1, t2, t3, t4, t5 = st.tabs(["🔥 This week", "📈 Trends", "🌍 Countries", "🎞️ Catalog", "💡 Insights"])

# ======================= 1. THIS WEEK =======================
with t1:
    wk = st.selectbox("Week ending", sorted(g.week.unique(), reverse=True),
                      format_func=lambda d: pd.Timestamp(d).strftime("%d %b %Y"))
    w = g[g.week == wk]
    prev = g[g.week == g.week[g.week < wk].max()] if (g.week < wk).any() else w.iloc[0:0]
    k = st.columns(4)
    tot, ptot = w.weekly_hours_viewed.sum(), prev.weekly_hours_viewed.sum()
    k[0].metric("Top 10 hours viewed (all lists)", mhours(tot),
                f"{tot / ptot - 1:+.0%} vs prev week" if ptot else None)
    k[1].metric("New entries this week", int((w.cumulative_weeks_in_top_10 == 1).sum()))
    top_film = w[w.category.str.startswith("Films")].nlargest(1, "weekly_hours_viewed")
    top_tv = w[w.category.str.startswith("TV")].nlargest(1, "weekly_hours_viewed")
    for col, lbl, d in [(k[2], "Most-watched film", top_film), (k[3], "Most-watched series", top_tv)]:
        if len(d):
            col.markdown(f"<div style='font-size:14px;color:{TEXT2}'>{lbl}</div>"
                         f"<div style='font-size:20px;font-weight:600;line-height:1.3'>{d.title.iloc[0]}</div>"
                         f"<div style='font-size:14px;color:{TEXT2}'>{mhours(d.weekly_hours_viewed.iloc[0])} hours</div>",
                         unsafe_allow_html=True)

    cols = st.columns(2)
    for i, ctg in enumerate(CAT_COLORS):
        d = w[w.category == ctg].sort_values("weekly_rank", ascending=False)
        if d.empty:
            continue
        new = d.cumulative_weeks_in_top_10 == 1
        fig = go.Figure(go.Bar(
            x=d.weekly_hours_viewed, y=d.title, orientation="h",
            marker_color=np.where(new, ORANGE, BLUE),
            text=[mhours(v) for v in d.weekly_hours_viewed], textposition="outside", cliponaxis=False,
            customdata=d[["weekly_rank", "cumulative_weeks_in_top_10"]],
            hovertemplate="#%{customdata[0]} %{y}<br>%{text} hours<br>"
                          "%{customdata[1]} week(s) in Top 10<extra></extra>"))
        fig.update_layout(title=f"{ctg}  ·  orange = new this week")
        fig.update_xaxes(range=[0, d.weekly_hours_viewed.max() * 1.2], title="Hours viewed")
        cols[i % 2].plotly_chart(style(fig, 400), width="stretch")

# ======================= 2. TRENDS =======================
with t2:
    tr = g.groupby(["week", "category"]).weekly_hours_viewed.sum().reset_index()
    fig = go.Figure()
    for ctg, col in CAT_COLORS.items():
        d = tr[tr.category == ctg]
        fig.add_trace(go.Scatter(x=d.week, y=d.weekly_hours_viewed, mode="lines", name=ctg,
                                 line=dict(color=col, width=2),
                                 hovertemplate="%{x|%d %b %Y}<br>" + ctg + ": %{y:,.0f} h<extra></extra>"))
    fig.update_layout(title="Weekly Top 10 hours viewed by list", hovermode="x unified",
                      yaxis_title="Hours viewed")
    st.plotly_chart(style(fig, 420), width="stretch")

    st.subheader("Track a title")
    titles = (g.groupby("title").weekly_hours_viewed.sum().sort_values(ascending=False).index.tolist())
    pick = st.selectbox("Title (sorted by total hours)", titles)
    d = g[g.title == pick].sort_values("week")
    k = st.columns(4)
    k[0].metric("Total Top 10 hours", mhours(d.weekly_hours_viewed.sum()))
    k[1].metric("Weeks in Top 10", int(d.cumulative_weeks_in_top_10.max()))
    k[2].metric("Best rank", f"#{int(d.weekly_rank.min())}")
    k[3].metric("Countries charted", int(c[c.title == pick].country_name.nunique()))
    fig = go.Figure(go.Bar(x=d.week, y=d.weekly_hours_viewed, marker_color=BLUE,
                           customdata=d.weekly_rank,
                           hovertemplate="%{x|%d %b %Y}<br>%{y:,.0f} hours · rank #%{customdata}<extra></extra>"))
    fig.update_layout(title=f"{pick}: weekly hours viewed")
    st.plotly_chart(style(fig, 320), width="stretch")

    a, b = st.columns(2)
    run = (g.groupby(["title", "category"]).agg(weeks=("cumulative_weeks_in_top_10", "max"),
                                                hours=("weekly_hours_viewed", "sum"))
           .reset_index().nlargest(10, "weeks"))
    a.markdown("**Longest-running titles** (weeks in Top 10)")
    a.dataframe(run, hide_index=True, width="stretch",
                column_config={"hours": st.column_config.NumberColumn("Total hours", format="compact")})
    big = g.nlargest(10, "weekly_hours_viewed")[["title", "category", "week", "weekly_hours_viewed"]]
    b.markdown("**Biggest single weeks**")
    b.dataframe(big, hide_index=True, width="stretch",
                column_config={"week": st.column_config.DateColumn("Week", format="DD MMM YYYY"),
                               "weekly_hours_viewed": st.column_config.NumberColumn("Hours", format="compact")})

# ======================= 3. COUNTRIES =======================
with t3:
    a, b = st.columns([1, 2])
    country = a.selectbox("Country", sorted(c.country_name.unique()),
                          index=sorted(c.country_name.unique()).index("India")
                          if "India" in set(c.country_name) else 0)
    cw = c[(c.country_name == country) & (c.week == c.week.max())]
    with b:
        x, y = st.columns(2)
        for col, ctg in [(x, "TV"), (y, "Films")]:
            col.markdown(f"**{country}: Top 10 {ctg}** · week ending {c.week.max():%d %b %Y}")
            col.dataframe(cw[cw.category == ctg].sort_values("weekly_rank")
                          [["weekly_rank", "title", "cumulative_weeks_in_top_10"]],
                          hide_index=True, width="stretch",
                          column_config={"weekly_rank": "Rank", "title": "Title",
                                         "cumulative_weeks_in_top_10": "Weeks"})
    st.divider()
    recent = c[c.week >= c.week.max() - pd.Timedelta(weeks=12)]
    reach = (recent.groupby("title").agg(countries=("country_name", "nunique"),
                                         no1=("weekly_rank", lambda r: (r == 1).sum()))
             .sort_values("countries", ascending=False))
    pick = st.selectbox("Where did this title chart? (last 12 weeks, sorted by reach)", reach.index[:200])
    m = (recent[recent.title == pick].groupby("country_name")
         .agg(best=("weekly_rank", "min"), weeks=("week", "nunique")).reset_index())
    fig = go.Figure(go.Choropleth(
        locations=m.country_name, locationmode="country names", z=m.weeks,
        colorscale=SEQ, marker_line_color="white", marker_line_width=0.5,
        colorbar=dict(title="Weeks in<br>Top 10"), customdata=m.best,
        hovertemplate="%{location}<br>%{z} weeks · best rank #%{customdata}<extra></extra>"))
    fig.update_geos(showframe=False, showcoastlines=False, projection_type="natural earth",
                    landcolor="#efefef", showland=True, bgcolor="white")
    fig.update_layout(title=f"{pick}: charted in {len(m)} countries")
    st.plotly_chart(style(fig, 480), width="stretch")

    st.markdown("**Global hits**: titles in the most countries' Top 10 (last 12 weeks)")
    st.dataframe(reach.head(10).reset_index(), hide_index=True, width="stretch",
                 column_config={"title": "Title", "countries": "Countries charted",
                                "no1": "#1 country-weeks"})

# ======================= 4. CATALOG =======================
with t4:
    st.caption("Netflix catalog snapshot (7,787 titles, data up to early 2021).")
    k = st.columns(4)
    k[0].metric("Titles", f"{len(cat):,}")
    k[1].metric("Movies", f"{(cat.type == 'Movie').mean():.0%}")
    k[2].metric("Median movie length", f"{cat.minutes.median():.0f} min")
    k[3].metric("Countries of origin", cat.primary_country.nunique())

    a, b = st.columns(2)
    yr = cat.dropna(subset=["year_added"]).groupby(["year_added", "type"]).size().unstack(fill_value=0)
    yr = yr[yr.index >= 2015]
    fig = go.Figure()
    for t, col in [("Movie", BLUE), ("TV Show", ORANGE)]:
        fig.add_trace(go.Bar(x=yr.index.astype(int).astype(str), y=yr[t], name=t, marker_color=col,
                             hovertemplate="%{x}: %{y} " + t.lower() + "s added<extra></extra>"))
    fig.update_layout(title="Titles added per year", barmode="group")
    a.plotly_chart(style(fig), width="stretch")

    ctry = cat.primary_country.value_counts().head(10).sort_values()
    fig = go.Figure(go.Bar(x=ctry.values, y=ctry.index, orientation="h", marker_color=BLUE,
                           text=ctry.values, textposition="outside", cliponaxis=False,
                           hovertemplate="%{y}: %{x} titles<extra></extra>"))
    fig.update_layout(title="Top 10 countries of origin")
    fig.update_xaxes(range=[0, ctry.max() * 1.15])
    b.plotly_chart(style(fig), width="stretch")

    a, b = st.columns(2)
    gen = cat.genres.str.split(", ").explode().value_counts().head(12).sort_values()
    fig = go.Figure(go.Bar(x=gen.values, y=gen.index, orientation="h", marker_color=BLUE,
                           text=gen.values, textposition="outside", cliponaxis=False,
                           hovertemplate="%{y}: %{x} titles<extra></extra>"))
    fig.update_layout(title="Top genres")
    fig.update_xaxes(range=[0, gen.max() * 1.15])
    a.plotly_chart(style(fig, 420), width="stretch")

    mv = cat[cat.type == "Movie"].minutes.dropna()
    fig = go.Figure(go.Histogram(x=mv[mv <= 200], nbinsx=40, marker_color=BLUE,
                                 hovertemplate="%{x} min<br>%{y} movies<extra></extra>"))
    fig.update_layout(title="Movie length distribution", xaxis_title="Minutes")
    b.plotly_chart(style(fig, 420), width="stretch")

# ======================= 5. INSIGHTS =======================
with t5:
    q = g.assign(q=g.week.dt.to_period("Q").astype(str),
                 non_eng=g.category.str.contains("Non-English"))
    share = q.groupby("q").apply(lambda d: d.loc[d.non_eng, "weekly_hours_viewed"].sum()
                                 / d.weekly_hours_viewed.sum(), include_groups=False)
    a, b = st.columns(2)
    fig = go.Figure(go.Scatter(x=share.index, y=share.values, mode="lines+markers",
                               line=dict(color=ORANGE, width=2), marker=dict(size=8),
                               hovertemplate="%{x}: %{y:.0%} of Top 10 hours<extra></extra>"))
    fig.update_layout(title="Non-English share of Top 10 viewing (by quarter)")
    fig.update_yaxes(tickformat=".0%", rangemode="tozero")
    a.plotly_chart(style(fig), width="stretch")

    stay = (g.groupby(["category", "title"]).cumulative_weeks_in_top_10.max()
            .groupby("category").mean().reindex(list(CAT_COLORS)))
    fig = go.Figure(go.Bar(x=stay.index, y=stay.values, marker_color=[CAT_COLORS[k] for k in stay.index],
                           text=[f"{v:.1f}" for v in stay.values], textposition="outside", cliponaxis=False,
                           hovertemplate="%{x}: %{y:.1f} weeks on average<extra></extra>"))
    fig.update_layout(title="Staying power: average weeks a title stays in the Top 10")
    fig.update_yaxes(range=[0, stay.max() * 1.25])
    b.plotly_chart(style(fig), width="stretch")

    # decay: hours in week N relative to debut week
    first = g[g.cumulative_weeks_in_top_10 == 1][["title", "weekly_hours_viewed"]].rename(
        columns={"weekly_hours_viewed": "debut"})
    dec = g.merge(first, on="title")
    dec = dec[dec.cumulative_weeks_in_top_10 <= 8]
    dec["rel"] = dec.weekly_hours_viewed / dec.debut
    fig = go.Figure()
    for ctg, col in CAT_COLORS.items():
        d = dec[dec.category == ctg].groupby("cumulative_weeks_in_top_10").rel.median()
        fig.add_trace(go.Scatter(x=d.index, y=d.values, mode="lines+markers", name=ctg,
                                 line=dict(color=col, width=2), marker=dict(size=8),
                                 hovertemplate="Week %{x}: %{y:.0%} of debut week<extra>" + ctg + "</extra>"))
    fig.update_layout(title="How fast viewing drops: hours vs debut week (median)",
                      xaxis_title="Week in Top 10")
    fig.update_yaxes(tickformat=".0%")
    st.plotly_chart(style(fig, 420), width="stretch")
    st.info("Read it as: *in week N, a typical title gets X% of the hours it got in its debut week.* "
            "A steeper curve means audiences binge and move on; a flatter curve means longer-lasting "
            "interest. Values above 100% mean viewing grew after launch (word of mouth).")

st.caption("Data: Netflix Top 10 (netflix.com/tudum/top10), refreshed weekly · Netflix titles catalog "
           "(public dataset). Independent analysis, not affiliated with Netflix.")

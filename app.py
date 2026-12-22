"""
PortfolioLens — Overview (Streamlit entry point).

Run with:  streamlit run app.py
Every KPI and chart below is produced by a parameterized SQL query (see the
SQL Library page). Python only formats and plots the returned rows.
"""
from __future__ import annotations

import plotly.express as px
import streamlit as st

from app_common import (cached_query, download_button, empty_note, fmt_currency,
                        fmt_pct, setup_page, sidebar_filters)

setup_page("Overview")
f = sidebar_filters(show_benchmark=True)
cur = f["currency"]

st.title("PortfolioLens")
st.subheader(f"{f['portfolio_name']} · {f['portfolio_type']} · {cur}")

# --- Pull the analytics (all SQL) -------------------------------------------
val = cached_query("portfolio_value",
                   {"portfolio_id": f["portfolio_id"], "as_of_date": f["end"]})
perf = cached_query("performance",
                    {"portfolio_id": f["portfolio_id"], "start_date": f["start"],
                     "end_date": f["end"]})
bench = cached_query("benchmark_comparison",
                     {"portfolio_id": f["portfolio_id"], "benchmark_name": f["benchmark"],
                      "start_date": f["start"], "end_date": f["end"]})
conc = cached_query("concentration",
                    {"portfolio_id": f["portfolio_id"], "as_of_date": f["end"]})
turn = cached_query("turnover",
                    {"portfolio_id": f["portfolio_id"], "start_date": f["start"],
                     "end_date": f["end"]})
alloc = cached_query("allocation",
                     {"portfolio_id": f["portfolio_id"], "as_of_date": f["end"]})
top = cached_query("top_holdings",
                   {"portfolio_id": f["portfolio_id"], "as_of_date": f["end"], "top_n": 10})

portfolio_value = float(val.iloc[0]["portfolio_value"]) if not val.empty else 0.0
period_return = float(perf.iloc[-1]["cumulative_return"]) if not perf.empty else None
bench_return = float(bench.iloc[-1]["benchmark_cumulative_return"]) if not bench.empty else None
top_weight = float(conc.iloc[0]["largest_position_weight"]) if not conc.empty else None
turnover = float(turn.iloc[0]["turnover"]) if not turn.empty else None

# --- KPI row -----------------------------------------------------------------
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Portfolio value", fmt_currency(portfolio_value, cur))
c2.metric("Period return", fmt_pct(period_return))
c3.metric("Benchmark return", fmt_pct(bench_return))
c4.metric("Top holding weight", fmt_pct(top_weight))
c5.metric("Turnover", fmt_pct(turnover))

st.divider()

# --- Value trend + cumulative vs benchmark ----------------------------------
left, right = st.columns(2)
with left:
    st.markdown("**Portfolio value trend**")
    if not empty_note(perf, "No holdings in the selected date range."):
        fig = px.line(perf, x="date", y="portfolio_value",
                      labels={"date": "Date", "portfolio_value": f"Value ({cur})"})
        fig.update_layout(margin=dict(l=0, r=0, t=10, b=0), height=320)
        st.plotly_chart(fig, use_container_width=True)

with right:
    st.markdown("**Cumulative return vs benchmark**")
    if not empty_note(bench, "No overlapping portfolio/benchmark dates."):
        long = bench.melt(id_vars="date",
                          value_vars=["portfolio_cumulative_return",
                                      "benchmark_cumulative_return"],
                          var_name="series", value_name="cumulative_return")
        long["series"] = long["series"].map({
            "portfolio_cumulative_return": "Portfolio",
            "benchmark_cumulative_return": f["benchmark"]})
        fig = px.line(long, x="date", y="cumulative_return", color="series",
                      line_dash="series",
                      labels={"date": "Date", "cumulative_return": "Cumulative return",
                              "series": ""})
        fig.update_yaxes(tickformat=".0%")
        fig.update_layout(margin=dict(l=0, r=0, t=10, b=0), height=320,
                          legend=dict(orientation="h", y=1.1))
        st.plotly_chart(fig, use_container_width=True)

st.divider()

# --- Allocation + top holdings ----------------------------------------------
left, right = st.columns(2)
with left:
    st.markdown("**Asset allocation**")
    asset = alloc[alloc["dimension"] == "Asset Class"].copy()
    if not empty_note(asset, "No positions to allocate."):
        asset["pct"] = asset["weight"].map(lambda x: f"{x*100:.1f}%")
        fig = px.bar(asset.sort_values("weight"), x="weight", y="category",
                     orientation="h", text="pct",
                     labels={"weight": "Weight", "category": "Asset class"})
        fig.update_xaxes(tickformat=".0%")
        fig.update_layout(margin=dict(l=0, r=0, t=10, b=0), height=300)
        st.plotly_chart(fig, use_container_width=True)

with right:
    st.markdown("**Top holdings**")
    if not empty_note(top, "No holdings found."):
        show = top.copy()
        show["market_value"] = show["market_value"].map(lambda x: fmt_currency(x, cur))
        show["weight"] = show["weight"].map(fmt_pct)
        show["close_price"] = show["close_price"].map(lambda x: fmt_currency(x, cur))
        st.dataframe(
            show[["rank", "ticker", "security_name", "sector", "close_price",
                  "market_value", "weight"]],
            hide_index=True, use_container_width=True, height=300)
        download_button(top, f"top_holdings_pf{f['portfolio_id']}.csv")

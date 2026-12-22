"""Portfolio Analytics — allocation, concentration, turnover, and P&L."""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import plotly.express as px  # noqa: E402
import streamlit as st  # noqa: E402

from app_common import (cached_query, download_button, empty_note, fmt_currency,  # noqa: E402
                        fmt_pct, fmt_qty, setup_page, sidebar_filters)

setup_page("Portfolio Analytics")
f = sidebar_filters(show_benchmark=False, show_threshold=True)
cur = f["currency"]
pid, end = f["portfolio_id"], f["end"]

st.title("Portfolio Analytics")
st.subheader(f"{f['portfolio_name']} · as of {end}")

# --- Allocation (asset class + sector) --------------------------------------
alloc = cached_query("allocation", {"portfolio_id": pid, "as_of_date": end})
st.markdown("### Allocation")
ac, sc = st.columns(2)
for col, dim, lbl in ((ac, "Asset Class", "Asset class"), (sc, "Sector", "Sector")):
    with col:
        st.markdown(f"**By {lbl.lower()}**")
        sub = alloc[alloc["dimension"] == dim].copy()
        if not empty_note(sub, "No positions."):
            sub["pct"] = sub["weight"].map(lambda x: f"{x*100:.1f}%")
            fig = px.bar(sub.sort_values("weight"), x="weight", y="category",
                         orientation="h", text="pct",
                         labels={"weight": "Weight", "category": lbl})
            fig.update_xaxes(tickformat=".0%")
            fig.update_layout(margin=dict(l=0, r=0, t=10, b=0), height=320)
            st.plotly_chart(fig, use_container_width=True)

st.divider()

# --- Concentration -----------------------------------------------------------
st.markdown("### Concentration")
conc = cached_query("concentration", {"portfolio_id": pid, "as_of_date": end})
if not empty_note(conc, "No positions to analyze."):
    r = conc.iloc[0]
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Largest position", fmt_pct(r["largest_position_weight"]),
              help=f"Ticker {r['largest_position_ticker']}")
    k2.metric("Top-5 weight", fmt_pct(r["top5_weight"]))
    k3.metric("Top-10 weight", fmt_pct(r["top10_weight"]))
    k4.metric("Positions", int(r["position_count"]))

st.markdown(f"**Sectors above the {fmt_pct(f['threshold'], 0)} threshold**")
sect = cached_query("sector_concentration",
                    {"portfolio_id": pid, "as_of_date": end, "threshold": f["threshold"]})
if not empty_note(sect, "No sector exceeds the selected threshold."):
    show = sect.copy()
    show["market_value"] = show["market_value"].map(lambda x: fmt_currency(x, cur))
    show["weight"] = show["weight"].map(fmt_pct)
    st.dataframe(show, hide_index=True, use_container_width=True)

st.divider()

# --- Turnover ----------------------------------------------------------------
st.markdown("### Turnover")
turn = cached_query("turnover",
                    {"portfolio_id": pid, "start_date": f["start"], "end_date": end})
if not empty_note(turn, "No transactions in the selected period."):
    t = turn.iloc[0]
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Turnover", fmt_pct(t["turnover"]))
    k2.metric("Buy notional", fmt_currency(t["buy_notional"], cur))
    k3.metric("Sell notional", fmt_currency(t["sell_notional"], cur))
    k4.metric("Avg portfolio value", fmt_currency(t["average_portfolio_value"], cur))

st.divider()

# --- P&L (weighted-average cost) --------------------------------------------
st.markdown("### Profit & Loss")
pnl = cached_query("pnl", {"portfolio_id": pid, "as_of_date": end})
if not empty_note(pnl, "No priced positions with a buy history."):
    unreal = float(pnl["unrealized_pnl"].sum())
    realized = float(pnl["realized_pnl"].sum())
    cost = float(pnl["cost_basis"].sum())
    k1, k2, k3 = st.columns(3)
    k1.metric("Unrealized P&L", fmt_currency(unreal, cur))
    k2.metric("Realized P&L", fmt_currency(realized, cur))
    k3.metric("Return on cost", fmt_pct(unreal / cost if cost else None))

    show = pnl.copy()
    for c in ["avg_cost", "latest_price", "market_value", "cost_basis",
              "unrealized_pnl", "realized_pnl"]:
        show[c] = show[c].map(lambda x: fmt_currency(x, cur))
    show["current_qty"] = show["current_qty"].map(fmt_qty)
    st.dataframe(show, hide_index=True, use_container_width=True, height=340)
    download_button(pnl, f"pnl_pf{pid}.csv")

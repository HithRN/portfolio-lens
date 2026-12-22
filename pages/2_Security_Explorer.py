"""Security Explorer — price history, current position, weight, transactions."""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import plotly.express as px  # noqa: E402
import streamlit as st  # noqa: E402

from app_common import (cached_query, download_button, empty_note, fmt_currency,  # noqa: E402
                        fmt_pct, fmt_qty, setup_page, sidebar_filters)
from db.queries import get_portfolio_securities  # noqa: E402

setup_page("Security Explorer")
f = sidebar_filters(show_benchmark=False)
cur = f["currency"]
pid, start, end = f["portfolio_id"], f["start"], f["end"]

st.title("Security Explorer")

secs = get_portfolio_securities(pid)
if empty_note(secs, "This portfolio has no holdings."):
    st.stop()

labels = dict(zip(secs["security_id"], secs["ticker"] + " — " + secs["security_name"]))
security_id = st.selectbox("Security", secs["security_id"].tolist(),
                           format_func=lambda i: labels[i])

# --- Position + weight -------------------------------------------------------
dd = cached_query("security_drilldown",
                  {"portfolio_id": pid, "security_id": security_id, "as_of_date": end})
if not dd.empty:
    r = dd.iloc[0]
    st.subheader(f"{r['ticker']} — {r['security_name']}")
    st.write(f"{r['asset_class']}  |  {r['sector']}  |  {r['country']}")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Quantity held", fmt_qty(r["quantity"]))
    k2.metric("Latest price", fmt_currency(r["latest_price"], cur))
    k3.metric("Market value", fmt_currency(r["market_value"], cur))
    k4.metric("Portfolio weight", fmt_pct(r["portfolio_weight"]))

st.divider()

# --- Price history -----------------------------------------------------------
st.markdown("**Price history**")
ph = cached_query("price_history",
                  {"security_id": security_id, "start_date": start, "end_date": end})
if not empty_note(ph, "No prices in the selected range."):
    fig = px.line(ph, x="date", y="close_price",
                  labels={"date": "Date", "close_price": f"Close ({cur})"})
    fig.update_layout(margin=dict(l=0, r=0, t=10, b=0), height=320)
    st.plotly_chart(fig, use_container_width=True)

st.divider()

# --- Transactions for this security -----------------------------------------
st.markdown("**Transactions for this security in this portfolio**")
tx = cached_query("security_transactions",
                  {"portfolio_id": pid, "security_id": security_id,
                   "start_date": start, "end_date": end})
if not empty_note(tx, "No transactions for this security in the selected period."):
    show = tx.copy()
    show["price"] = show["price"].map(lambda x: fmt_currency(x, cur))
    show["notional"] = show["notional"].map(lambda x: fmt_currency(x, cur))
    show["quantity"] = show["quantity"].map(fmt_qty)
    st.dataframe(show, hide_index=True, use_container_width=True)
    download_button(tx, f"txns_pf{pid}_sec{security_id}.csv")

"""Transactions — filterable detail table with monthly buy/sell summaries."""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import plotly.express as px  # noqa: E402
import streamlit as st  # noqa: E402

from app_common import (cached_query, download_button, empty_note, fmt_currency,  # noqa: E402
                        fmt_qty, setup_page, sidebar_filters)

setup_page("Transactions")
f = sidebar_filters(show_benchmark=False)
cur = f["currency"]
pid, start, end = f["portfolio_id"], f["start"], f["end"]

st.title("Transactions")
st.subheader(f"{f['portfolio_name']} · {start} → {end}")

# --- Monthly buy/sell summary ------------------------------------------------
st.markdown("### Monthly buy / sell activity")
monthly = cached_query("transactions",
                       {"portfolio_id": pid, "start_date": start, "end_date": end})
if not empty_note(monthly, "No transactions in the selected period."):
    long = monthly.melt(id_vars="month", value_vars=["buy_notional", "sell_notional"],
                        var_name="side", value_name="notional")
    long["side"] = long["side"].map({"buy_notional": "Buy", "sell_notional": "Sell"})
    fig = px.bar(long, x="month", y="notional", color="side", barmode="group",
                 labels={"month": "Month", "notional": f"Notional ({cur})", "side": ""})
    fig.update_layout(margin=dict(l=0, r=0, t=10, b=0), height=300,
                      legend=dict(orientation="h", y=1.1))
    st.plotly_chart(fig, use_container_width=True)

    show = monthly.copy()
    for c in ["buy_notional", "sell_notional", "total_notional"]:
        show[c] = show[c].map(lambda x: fmt_currency(x, cur))
    st.dataframe(show, hide_index=True, use_container_width=True)

st.divider()

# --- Filterable detail -------------------------------------------------------
st.markdown("### Transaction detail")
detail = cached_query("transaction_list",
                      {"portfolio_id": pid, "start_date": start, "end_date": end})
if not empty_note(detail, "No transactions to show."):
    types = st.multiselect("Transaction type", ["BUY", "SELL"], default=["BUY", "SELL"])
    view = detail[detail["transaction_type"].isin(types)] if types else detail

    fmt = view.copy()
    fmt["price"] = fmt["price"].map(lambda x: fmt_currency(x, cur))
    fmt["notional"] = fmt["notional"].map(lambda x: fmt_currency(x, cur))
    fmt["quantity"] = fmt["quantity"].map(fmt_qty)
    st.dataframe(fmt, hide_index=True, use_container_width=True, height=380)
    st.write(f"{len(view):,} transactions")
    download_button(view, f"transactions_pf{pid}.csv")

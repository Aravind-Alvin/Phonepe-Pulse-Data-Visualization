"""PhonePe Pulse – Live Geo-Visualization Dashboard (Streamlit + Plotly)."""
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import utils as u

st.set_page_config(page_title="PhonePe Pulse Dashboard", page_icon="💜", layout="wide")

PURPLE = "#5f259f"
st.markdown(
    f"""
    <style>
      .block-container {{padding-top: 1.4rem;}}
      h1, h2, h3 {{color: {PURPLE};}}
      div[data-testid="stMetric"] {{
          background: rgba(95,37,159,0.07); border-left: 4px solid {PURPLE};
          padding: 10px 14px; border-radius: 8px;
      }}
    </style>
    """,
    unsafe_allow_html=True,
)


# ----------------------------------------------------------------------------
# Cached data access
# ----------------------------------------------------------------------------
@st.cache_data(show_spinner="Loading PhonePe Pulse data…")
def get_data():
    return u.load_all()


@st.cache_data(show_spinner=False)
def get_master(trans_type: str):
    return u.build_master(get_data(), trans_type)


@st.cache_data(show_spinner=False)
def get_district_master():
    return u.build_district_master(get_data())


@st.cache_data(show_spinner="Loading India map…", ttl=24 * 3600)
def get_geojson():
    return u.load_geojson()


data = get_data()
agg_txn, agg_user = data["aggregated_transaction"], data["aggregated_user"]
top_txn, top_user = data["top_transaction"], data["top_user"]
dist = get_district_master()

years = sorted(agg_txn["year"].unique())
type_options = ["All"] + sorted(agg_txn["trans_type"].unique())
brand_options = ["All"] + sorted(agg_user["brand"].unique())
state_options = ["All India"] + sorted(agg_txn["state_name"].unique())

# ----------------------------------------------------------------------------
# Sidebar – 13 dropdown selectors
# ----------------------------------------------------------------------------
st.sidebar.title("💜 PhonePe Pulse")
st.sidebar.caption("Choose facts & figures to display")

with st.sidebar:
    st.markdown("**Time period**")
    sel_year = st.selectbox("1 · Year", ["All"] + [str(y) for y in years], index=len(years))
    sel_quarter = st.selectbox("2 · Quarter", ["All", "1", "2", "3", "4"], index=0)

    st.markdown("**What to measure**")
    sel_metric = st.selectbox("3 · Metric", list(u.METRICS.keys()))
    sel_type = st.selectbox("4 · Transaction type", type_options)
    sel_growth = st.selectbox("5 · Growth basis", ["YoY", "QoQ"],
                              help="YoY = vs same quarter last year, QoQ = vs previous quarter")

    st.markdown("**Where**")
    sel_state = st.selectbox("6 · State / UT", state_options)
    if sel_state != "All India":
        d_opts = ["All districts"] + sorted(dist.loc[dist["state_name"] == sel_state, "district_name"].unique())
    else:
        d_opts = ["All districts"]
    sel_district = st.selectbox("7 · District", d_opts, disabled=(sel_state == "All India"))

    st.markdown("**Devices & display**")
    sel_brand = st.selectbox("8 · Device brand", brand_options)
    sel_map = st.selectbox("9 · Map style", ["Choropleth (state shapes)", "Bubble map"])
    sel_scale = st.selectbox("10 · Colour scale", ["Purples", "Viridis", "Plasma", "YlOrRd", "Blues", "Turbo"])
    sel_topn = st.selectbox("11 · Top N", [5, 10, 15, 20, 36], index=1)
    sel_order = st.selectbox("12 · Ranking order", ["Highest first", "Lowest first"])
    sel_chart = st.selectbox("13 · Trend chart type", ["Line", "Area", "Bar"])

metric_col = u.METRICS[sel_metric]
is_money = sel_metric in ("Transaction Amount (₹)", "Average Transaction Value (₹)")
asc = sel_order == "Lowest first"

master = get_master(sel_type)
scoped = u.scope(master, sel_year, sel_quarter)
scoped_geo = u.scope(master, sel_year, sel_quarter, sel_state)
if scoped.empty:
    st.warning("No data for this Year/Quarter combination (data covers 2018 Q1 – 2022 Q4). Please change the filters.")
    st.stop()
latest_period = int(scoped["period"].max())
latest_label = scoped.loc[scoped["period"] == latest_period, "period_label"].iloc[0]

geo_name = sel_state if sel_district == "All districts" else f"{sel_district}, {sel_state}"
period_name = (f"{sel_year if sel_year != 'All' else 'All years'}"
               f"{'' if sel_quarter == 'All' else ' Q' + sel_quarter}")

# ----------------------------------------------------------------------------
# Header + KPIs
# ----------------------------------------------------------------------------
st.title("PhonePe Pulse – Geo-Visualization Dashboard")
st.caption(f"Showing **{geo_name}** · **{period_name}** · transaction type: **{sel_type}** · "
           "Data: PhonePe Pulse (2018 Q1 – 2022 Q4)")


def kpi_frame():
    """Frame for KPI computation, honouring the state/district selection."""
    if sel_state != "All India" and sel_district != "All districts":
        f = dist[(dist["state_name"] == sel_state) & (dist["district_name"] == sel_district)]
        return u.scope(f, sel_year, sel_quarter)
    return scoped_geo


kf = kpi_frame()
# Full-history frame for the same geography (needed for growth look-backs)
if sel_state != "All India" and sel_district != "All districts":
    full_geo = dist[(dist["state_name"] == sel_state) & (dist["district_name"] == sel_district)]
elif sel_state != "All India":
    full_geo = master[master["state_name"] == sel_state]
else:
    full_geo = master
if sel_type != "All" and sel_district != "All districts" and sel_state != "All India":
    st.info("District-level data is not split by transaction type; district figures show all types.")

ts_full = u.period_series(full_geo)
ts_growth = ts_full.set_index("period")


def growth_at(col: str) -> float:
    """Growth of `col` at the latest period in scope, per the chosen basis."""
    lag = 1 if sel_growth == "QoQ" else 4
    idx = list(ts_growth.index)
    if latest_period not in idx or idx.index(latest_period) - lag < 0:
        return np.nan
    prev = ts_growth[col].iloc[idx.index(latest_period) - lag]
    cur = ts_growth.loc[latest_period, col]
    return np.nan if prev == 0 else cur / prev - 1


tot_counts = kf["trans_counts"].sum()
tot_amount = kf["amount"].sum()
users_latest = kf.loc[kf["period"] == kf["period"].max(), "registered_users"].sum() if not kf.empty else 0
avg_val = tot_amount / tot_counts if tot_counts else np.nan
tpu = tot_counts / users_latest if users_latest else np.nan

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Total transactions", u.fmt_num(tot_counts), u.fmt_pct(growth_at("trans_counts")))
c2.metric("Total payment value", u.fmt_inr(tot_amount), u.fmt_pct(growth_at("amount")))
c3.metric("Avg. transaction value", u.fmt_inr(avg_val), u.fmt_pct(growth_at("avg_value")))
c4.metric("Registered users", u.fmt_num(users_latest), u.fmt_pct(growth_at("registered_users")))
c5.metric("Txns per user", "–" if pd.isna(tpu) else f"{tpu:,.1f}", u.fmt_pct(growth_at("txn_per_user")))
st.caption(f"Deltas = {sel_growth} growth of the latest quarter in the selection ({latest_label}). "
           "Registered users is a cumulative figure (latest quarter in selection).")

tab_map, tab_trend, tab_type, tab_user, tab_dist, tab_data = st.tabs(
    ["🗺️ Geo Map", "📈 Trends & Growth", "💳 Transaction Types", "📱 Users & Devices",
     "🏙️ Districts & Top Lists", "🧾 Merged Data"])

# ----------------------------------------------------------------------------
# TAB 1 – Geo map
# ----------------------------------------------------------------------------
with tab_map:
    st.subheader(f"{sel_metric} by state – {period_name}")
    st_tbl = u.group_table(scoped, ["states", "state_name"])
    st_tbl["value"] = st_tbl[metric_col]
    st_tbl["Transactions"] = st_tbl["trans_counts"].map(u.fmt_num)
    st_tbl["Amount"] = st_tbl["amount"].map(u.fmt_inr)
    st_tbl["Users"] = st_tbl["registered_users"].map(u.fmt_num)
    st_tbl["Avg value"] = st_tbl["avg_value"].map(u.fmt_inr)
    hover = {"Transactions": True, "Amount": True, "Users": True, "Avg value": True, "value": False}

    left, right = st.columns([3, 2])
    with left:
        fig = None
        if sel_map.startswith("Choropleth"):
            gj = get_geojson()
            if gj is not None:
                key, mapping = u.match_states_to_geojson(gj, list(st_tbl["states"]))
                rows = []
                for _, r in st_tbl.iterrows():
                    for feat in mapping.get(r["states"], []):
                        rows.append({**r.to_dict(), "feature": feat})
                geo_df = pd.DataFrame(rows)
                if not geo_df.empty:
                    fig = px.choropleth(
                        geo_df, geojson=gj, locations="feature", featureidkey=f"properties.{key}",
                        color="value", color_continuous_scale=sel_scale, hover_name="state_name",
                        hover_data=hover, labels={"value": sel_metric})
                    fig.update_geos(fitbounds="locations", visible=False)
                    missing = [u.pretty_state(s) for s, f in mapping.items() if not f]
                    if missing:
                        st.caption("Not drawn on the shape map (no matching boundary in the GeoJSON): "
                                   + ", ".join(missing) + ". Switch to **Bubble map** to see every state.")
            if fig is None:
                st.warning("Couldn't load the India boundary file (no internet or file missing) – "
                           "showing the bubble map instead. Tip: save a states GeoJSON as `data/india_states.geojson`.")
        if fig is None:
            st_tbl[["lat", "lon"]] = st_tbl["states"].map(u.STATE_CENTROIDS).apply(pd.Series)
            bubble = st_tbl.dropna(subset=["lat", "lon"]).copy()
            bubble["size"] = bubble["value"].fillna(0).clip(lower=0)
            fig = px.scatter_geo(
                bubble, lat="lat", lon="lon", size="size", color="value", hover_name="state_name",
                hover_data=hover, color_continuous_scale=sel_scale, size_max=45,
                labels={"value": sel_metric})
            fig.update_geos(lataxis_range=[5, 38], lonaxis_range=[67, 99], showcountries=True,
                            countrycolor="#999", showland=True, landcolor="#f2eef7",
                            showocean=True, oceancolor="#eaf3fb", showframe=False)
        fig.update_layout(height=620, margin=dict(l=0, r=0, t=10, b=0),
                          coloraxis_colorbar=dict(title=""))
        st.plotly_chart(fig, use_container_width=True)

    with right:
        ranked = st_tbl.sort_values("value", ascending=asc).head(sel_topn)
        title = f"{'Bottom' if asc else 'Top'} {len(ranked)} states"
        bar = px.bar(ranked.iloc[::-1], x="value", y="state_name", orientation="h",
                     color="value", color_continuous_scale=sel_scale, title=title,
                     labels={"value": sel_metric, "state_name": ""})
        bar.update_layout(height=620, coloraxis_showscale=False, margin=dict(l=0, r=0, t=40, b=0))
        st.plotly_chart(bar, use_container_width=True)

    # State growth map-like ranking
    st.subheader(f"State growth ({sel_growth}) in {sel_metric} – {latest_label}")
    g = u.state_growth(master, metric_col, latest_period, sel_growth)
    if g.empty:
        st.info(f"Not enough history for {sel_growth} growth at {latest_label}.")
    else:
        g = g.sort_values("growth", ascending=asc).head(sel_topn)
        gb = px.bar(g, x="state_name", y="growth", color="growth", color_continuous_scale="RdYlGn",
                    labels={"growth": f"{sel_growth} growth", "state_name": ""})
        gb.update_yaxes(tickformat=".0%")
        gb.update_layout(height=380, coloraxis_showscale=False, margin=dict(l=0, r=0, t=10, b=0))
        st.plotly_chart(gb, use_container_width=True)

# ----------------------------------------------------------------------------
# TAB 2 – Trends & growth
# ----------------------------------------------------------------------------
with tab_trend:
    st.subheader(f"{sel_metric} over time – {geo_name}")
    ts = u.add_growth(u.period_series(full_geo), metric_col)
    fn = {"Line": px.line, "Area": px.area, "Bar": px.bar}[sel_chart]
    kw = {"markers": True} if sel_chart == "Line" else {}
    tfig = fn(ts, x="period_label", y=metric_col, labels={metric_col: sel_metric, "period_label": ""}, **kw)
    if sel_chart == "Line":
        tfig.update_traces(line_color=PURPLE)
    else:
        tfig.update_traces(marker_color=PURPLE)
    tfig.update_layout(height=380, margin=dict(l=0, r=0, t=10, b=0))
    st.plotly_chart(tfig, use_container_width=True)

    gcol = "yoy" if sel_growth == "YoY" else "qoq"
    gfig = go.Figure(go.Bar(x=ts["period_label"], y=ts[gcol],
                            marker_color=np.where(ts[gcol].fillna(0) >= 0, "#2e9d5b", "#d64545")))
    gfig.update_layout(title=f"{sel_growth} growth rate", yaxis_tickformat=".0%", height=330,
                       margin=dict(l=0, r=0, t=40, b=0))
    st.plotly_chart(gfig, use_container_width=True)

    valid = ts[ts[metric_col] > 0]
    if len(valid) >= 5:
        cg = u.cagr(valid[metric_col].iloc[0], valid[metric_col].iloc[-1], len(valid) - 1)
        k1, k2, k3 = st.columns(3)
        k1.metric("Compound annual growth (CAGR)", "–" if pd.isna(cg) else f"{cg:.0%}",
                  help=f"{valid['period_label'].iloc[0]} → {valid['period_label'].iloc[-1]}")
        k2.metric("Growth multiple", f"{valid[metric_col].iloc[-1] / valid[metric_col].iloc[0]:,.1f}×")
        best = ts.loc[ts[gcol].idxmax()] if ts[gcol].notna().any() else None
        k3.metric(f"Best {sel_growth} quarter", best["period_label"] if best is not None else "–",
                  u.fmt_pct(best[gcol]) if best is not None else None)

    st.subheader("Seasonality heat-map (year × quarter)")
    hm = ts.pivot(index="year", columns="quarter", values=metric_col)
    hfig = px.imshow(hm, color_continuous_scale=sel_scale, aspect="auto", text_auto=".2s",
                     labels=dict(x="Quarter", y="Year", color=sel_metric))
    hfig.update_layout(height=320, margin=dict(l=0, r=0, t=10, b=0))
    st.plotly_chart(hfig, use_container_width=True)

    st.subheader("Compare states over time")
    cmp_states = st.multiselect("Pick up to 6 states", state_options[1:],
                                default=["Maharashtra", "Karnataka", "Telangana", "Uttar Pradesh"], max_selections=6)
    if cmp_states:
        cm = master[master["state_name"].isin(cmp_states)].sort_values("period")
        cfig = px.line(cm, x="period_label", y=metric_col, color="state_name", markers=True,
                       labels={metric_col: sel_metric, "period_label": "", "state_name": "State"})
        cfig.update_layout(height=380, margin=dict(l=0, r=0, t=10, b=0))
        st.plotly_chart(cfig, use_container_width=True)

# ----------------------------------------------------------------------------
# TAB 3 – Transaction types
# ----------------------------------------------------------------------------
with tab_type:
    tt = u.scope(agg_txn, sel_year, sel_quarter, sel_state)
    st.subheader(f"Transaction categories – {geo_name}, {period_name}")
    if tt.empty:
        st.info("No data for this selection.")
    else:
        t_tbl = tt.groupby("trans_type", as_index=False)[["trans_counts", "amount"]].sum()
        t_tbl["avg_value"] = t_tbl["amount"] / t_tbl["trans_counts"]
        a, b = st.columns(2)
        with a:
            pie_col = "amount" if is_money else "trans_counts"
            pie = px.pie(t_tbl, names="trans_type", values=pie_col, hole=0.5,
                         color_discrete_sequence=px.colors.sequential.Purples_r,
                         title=f"Share of {'payment value' if is_money else 'transaction count'}")
            pie.update_layout(height=380, margin=dict(l=0, r=0, t=40, b=0))
            st.plotly_chart(pie, use_container_width=True)
        with b:
            bar = px.bar(t_tbl.sort_values("avg_value"), x="avg_value", y="trans_type", orientation="h",
                         title="Average ticket size (₹)", labels={"avg_value": "₹ per transaction", "trans_type": ""},
                         color_discrete_sequence=[PURPLE])
            bar.update_layout(height=380, margin=dict(l=0, r=0, t=40, b=0))
            st.plotly_chart(bar, use_container_width=True)

        mix = u.scope(agg_txn, "All", "All", sel_state).groupby(["period", "period_label", "trans_type"],
                                                               as_index=False)[["trans_counts", "amount"]].sum()
        mix = mix.sort_values("period")
        mcol = "amount" if is_money else "trans_counts"
        sfig = px.area(mix, x="period_label", y=mcol, color="trans_type", groupnorm="percent",
                       title=f"How the category mix evolved ({'value' if is_money else 'count'}, % share)",
                       labels={"period_label": "", mcol: "% share", "trans_type": "Type"},
                       color_discrete_sequence=px.colors.qualitative.Prism)
        sfig.update_layout(height=380, margin=dict(l=0, r=0, t=40, b=0))
        st.plotly_chart(sfig, use_container_width=True)

        st.dataframe(t_tbl.assign(trans_counts=t_tbl["trans_counts"].map(u.fmt_num),
                                  amount=t_tbl["amount"].map(u.fmt_inr),
                                  avg_value=t_tbl["avg_value"].map(u.fmt_inr))
                     .rename(columns={"trans_type": "Type", "trans_counts": "Transactions",
                                      "amount": "Amount", "avg_value": "Avg value"}),
                     hide_index=True, use_container_width=True)

# ----------------------------------------------------------------------------
# TAB 4 – Users & devices
# ----------------------------------------------------------------------------
with tab_user:
    st.subheader(f"Registered users & device brands – {geo_name}")
    st.caption("Brand-level data in PhonePe Pulse is available only up to 2022 Q1.")
    ub = u.scope(agg_user, sel_year, sel_quarter, sel_state)
    a, b = st.columns(2)
    with a:
        usr_state = u.group_table(scoped, ["state_name"]).sort_values("registered_users", ascending=asc).head(sel_topn)
        ufig = px.bar(usr_state.iloc[::-1], x="registered_users", y="state_name", orientation="h",
                      color="registered_users", color_continuous_scale=sel_scale,
                      title=f"{'Fewest' if asc else 'Most'} registered users ({latest_label})",
                      labels={"registered_users": "Registered users", "state_name": ""})
        ufig.update_layout(height=440, coloraxis_showscale=False, margin=dict(l=0, r=0, t=40, b=0))
        st.plotly_chart(ufig, use_container_width=True)
    with b:
        eng = u.group_table(scoped, ["state_name"]).dropna(subset=["txn_per_user"])
        eng = eng.sort_values("txn_per_user", ascending=asc).head(sel_topn)
        efig = px.bar(eng.iloc[::-1], x="txn_per_user", y="state_name", orientation="h",
                      color="txn_per_user", color_continuous_scale=sel_scale,
                      title="Engagement: transactions per registered user",
                      labels={"txn_per_user": "Txns / user", "state_name": ""})
        efig.update_layout(height=440, coloraxis_showscale=False, margin=dict(l=0, r=0, t=40, b=0))
        st.plotly_chart(efig, use_container_width=True)

    if ub.empty:
        st.info("No brand-level data for this period/state (brand data ends in 2022 Q1).")
    else:
        br = ub.groupby("brand", as_index=False)["user_counts"].sum().sort_values("user_counts", ascending=False)
        br["share"] = br["user_counts"] / br["user_counts"].sum()
        c, d = st.columns(2)
        with c:
            bfig = px.bar(br.head(sel_topn if sel_topn <= 20 else 20).iloc[::-1], x="user_counts", y="brand",
                          orientation="h", color="share", color_continuous_scale=sel_scale,
                          title="Registered users by device brand",
                          labels={"user_counts": "Users", "brand": "", "share": "Share"})
            bfig.update_layout(height=440, coloraxis_showscale=False, margin=dict(l=0, r=0, t=40, b=0))
            st.plotly_chart(bfig, use_container_width=True)
        with d:
            tm = px.treemap(br, path=["brand"], values="user_counts", color="share",
                            color_continuous_scale=sel_scale, title="Device market share (treemap)")
            tm.update_layout(height=440, margin=dict(l=0, r=0, t=40, b=0), coloraxis_showscale=False)
            st.plotly_chart(tm, use_container_width=True)

        if sel_brand != "All":
            bt = u.scope(agg_user[agg_user["brand"] == sel_brand], "All", "All", sel_state)
            bt = bt.groupby(["period", "period_label"], as_index=False).agg(
                users=("user_counts", "sum"))
            bfig2 = px.line(bt.sort_values("period"), x="period_label", y="users", markers=True,
                            title=f"{sel_brand} users over time – {sel_state}",
                            labels={"period_label": "", "users": "Users"}, color_discrete_sequence=[PURPLE])
            bfig2.update_layout(height=340, margin=dict(l=0, r=0, t=40, b=0))
            st.plotly_chart(bfig2, use_container_width=True)

# ----------------------------------------------------------------------------
# TAB 5 – Districts & top lists
# ----------------------------------------------------------------------------
with tab_dist:
    dscope = u.scope(dist, sel_year, sel_quarter, None if sel_state == "All India" else sel_state)
    st.subheader(f"Districts – {sel_state if sel_state != 'All India' else 'All India'}, {period_name}")
    d_tbl = u.group_table(dscope, ["state_name", "district_name"])
    d_tbl["label"] = d_tbl["district_name"] + " (" + d_tbl["state_name"] + ")"
    d_tbl["value"] = d_tbl[metric_col]
    d_rank = d_tbl.dropna(subset=["value"]).sort_values("value", ascending=asc).head(sel_topn)
    dfig = px.bar(d_rank.iloc[::-1], x="value", y="label", orientation="h", color="value",
                  color_continuous_scale=sel_scale,
                  title=f"{'Bottom' if asc else 'Top'} {len(d_rank)} districts by {sel_metric}",
                  labels={"value": sel_metric, "label": ""})
    dfig.update_layout(height=max(360, 34 * len(d_rank)), coloraxis_showscale=False,
                       margin=dict(l=0, r=0, t=40, b=0))
    st.plotly_chart(dfig, use_container_width=True)

    if sel_state != "All India" and sel_district != "All districts":
        dd = dist[(dist["state_name"] == sel_state) & (dist["district_name"] == sel_district)].sort_values("period")
        dt = px.line(dd, x="period_label", y=metric_col, markers=True,
                     title=f"{sel_district}: {sel_metric} over time", color_discrete_sequence=[PURPLE],
                     labels={metric_col: sel_metric, "period_label": ""})
        dt.update_layout(height=340, margin=dict(l=0, r=0, t=40, b=0))
        st.plotly_chart(dt, use_container_width=True)

    st.subheader("Top-10 lists published by PhonePe (top_transaction / top_user)")
    tl, tr = st.columns(2)
    with tl:
        tt_s = u.scope(top_txn, sel_year, sel_quarter, None if sel_state == "All India" else sel_state)
        tt_g = (tt_s.groupby(["state_name", "district_name"], as_index=False)[["trans_counts", "amount"]].sum()
                .sort_values("amount", ascending=False).head(sel_topn))
        st.markdown("**Top districts by transaction value**")
        st.dataframe(tt_g.assign(trans_counts=tt_g["trans_counts"].map(u.fmt_num), amount=tt_g["amount"].map(u.fmt_inr))
                     .rename(columns={"state_name": "State", "district_name": "District",
                                      "trans_counts": "Transactions", "amount": "Amount"}),
                     hide_index=True, use_container_width=True)
    with tr:
        tu_s = u.scope(top_user, sel_year, sel_quarter, None if sel_state == "All India" else sel_state)
        if not tu_s.empty:
            tu_s = tu_s[tu_s["period"] == tu_s["period"].max()]  # registered users are cumulative
        tu_g = (tu_s.groupby(["state_name", "district_name"], as_index=False)["registered_user_counts"].sum()
                .sort_values("registered_user_counts", ascending=False).head(sel_topn))
        st.markdown(f"**Top districts by registered users ({latest_label})**")
        st.dataframe(tu_g.assign(registered_user_counts=tu_g["registered_user_counts"].map(u.fmt_num))
                     .rename(columns={"state_name": "State", "district_name": "District",
                                      "registered_user_counts": "Registered users"}),
                     hide_index=True, use_container_width=True)

    if not d_tbl.empty:
        conc = d_tbl.sort_values("amount", ascending=False)
        top3 = conc["amount"].head(3).sum() / conc["amount"].sum() if conc["amount"].sum() else np.nan
        st.metric("Concentration: share of payment value from the top-3 districts",
                  "–" if pd.isna(top3) else f"{top3:.1%}")

# ----------------------------------------------------------------------------
# TAB 6 – Merged data
# ----------------------------------------------------------------------------
with tab_data:
    st.subheader("Merged state × quarter dataset")
    st.caption("aggregated_transaction (by selected type) ⨝ map_user (district users summed to state). "
               "District-level merge of map_transaction ⨝ map_user is also available below.")
    show = scoped_geo.sort_values(["period", "state_name"])[
        ["state_name", "period_label", "trans_counts", "amount", "registered_users", "avg_value", "txn_per_user"]]
    st.dataframe(show, hide_index=True, use_container_width=True)
    st.download_button("⬇️ Download state-level CSV", show.to_csv(index=False).encode(),
                       "phonepe_state_quarter_merged.csv", "text/csv")
    dshow = dscope.sort_values(["period", "state_name", "district_name"])[
        ["state_name", "district_name", "period_label", "trans_counts", "amount", "registered_users"]]
    st.download_button("⬇️ Download district-level CSV", dshow.to_csv(index=False).encode(),
                       "phonepe_district_quarter_merged.csv", "text/csv")

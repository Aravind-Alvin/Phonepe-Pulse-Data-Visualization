"""Data layer for the PhonePe Pulse dashboard (pure pandas, no Streamlit imports)."""
from __future__ import annotations

import difflib
import json
import re
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).parent / "data"

# ----------------------------------------------------------------------------
# Metric catalogue
# ----------------------------------------------------------------------------
METRICS = {
    "Transaction Count": "trans_counts",
    "Transaction Amount (₹)": "amount",
    "Average Transaction Value (₹)": "avg_value",
    "Registered Users": "registered_users",
    "Transactions per Registered User": "txn_per_user",
}

STATE_CENTROIDS = {
    "andaman-&-nicobar-islands": (11.7, 92.7), "andhra-pradesh": (15.9, 79.7),
    "arunachal-pradesh": (28.2, 94.7), "assam": (26.2, 92.9), "bihar": (25.1, 85.3),
    "chandigarh": (30.73, 76.78), "chhattisgarh": (21.3, 81.9),
    "dadra-&-nagar-haveli-&-daman-&-diu": (20.2, 73.0), "delhi": (28.65, 77.1),
    "goa": (15.3, 74.0), "gujarat": (22.3, 71.7), "haryana": (29.1, 76.1),
    "himachal-pradesh": (31.9, 77.2), "jammu-&-kashmir": (33.5, 75.3),
    "jharkhand": (23.6, 85.3), "karnataka": (15.3, 75.7), "kerala": (10.5, 76.3),
    "ladakh": (34.2, 77.6), "lakshadweep": (10.6, 72.6), "madhya-pradesh": (23.5, 78.6),
    "maharashtra": (19.7, 75.7), "manipur": (24.7, 93.9), "meghalaya": (25.5, 91.4),
    "mizoram": (23.2, 92.8), "nagaland": (26.1, 94.5), "odisha": (20.5, 84.4),
    "puducherry": (11.94, 79.8), "punjab": (31.1, 75.3), "rajasthan": (26.6, 73.8),
    "sikkim": (27.5, 88.5), "tamil-nadu": (11.1, 78.4), "telangana": (17.9, 79.1),
    "tripura": (23.7, 91.7), "uttar-pradesh": (26.8, 80.9), "uttarakhand": (30.1, 79.3),
    "west-bengal": (23.0, 87.9),
}

GEOJSON_URLS = [
    "https://gist.githubusercontent.com/jbrobst/56c13bbbf9d97d187fea01ca62ea5112/raw/e388c4cae20aa53cb5090210a42ebb9b765c0a36/india_states.geojson",
    "https://raw.githubusercontent.com/Subhash9325/GeoJson-Data-of-Indian-States/master/Indian_States",
]


# ----------------------------------------------------------------------------
# Formatting helpers
# ----------------------------------------------------------------------------
def pretty_state(s: str) -> str:
    return s.replace("-", " ").title().replace(" & ", " & ")


def pretty_district(s: str) -> str:
    s = re.sub(r"\s+district$", "", s.strip())
    return s.title()


def fmt_inr(v: float) -> str:
    """Indian-style compact currency: Lakh / Crore / Lakh Crore."""
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "–"
    a = abs(v)
    if a >= 1e12:
        return f"₹{v / 1e12:,.2f} L Cr"
    if a >= 1e7:
        return f"₹{v / 1e7:,.2f} Cr"
    if a >= 1e5:
        return f"₹{v / 1e5:,.2f} L"
    return f"₹{v:,.0f}"


def fmt_num(v: float) -> str:
    """Indian-style compact count: Thousand / Lakh / Crore."""
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "–"
    a = abs(v)
    if a >= 1e9:
        return f"{v / 1e9:,.2f} B"
    if a >= 1e7:
        return f"{v / 1e7:,.2f} Cr"
    if a >= 1e5:
        return f"{v / 1e5:,.2f} L"
    if a >= 1e3:
        return f"{v / 1e3:,.1f} K"
    return f"{v:,.0f}"


def fmt_metric(v: float, metric: str) -> str:
    if metric == "Transaction Amount (₹)" or metric == "Average Transaction Value (₹)":
        return fmt_inr(v)
    if metric == "Transactions per Registered User":
        return "–" if pd.isna(v) else f"{v:,.1f}"
    return fmt_num(v)


def fmt_pct(v: float) -> str | None:
    return None if v is None or pd.isna(v) else f"{v:+.1%}"


# ----------------------------------------------------------------------------
# Loading & merging
# ----------------------------------------------------------------------------
def _read(name: str) -> pd.DataFrame:
    df = pd.read_csv(DATA_DIR / f"{name}.csv")
    df = df.drop(columns=[c for c in df.columns if c.startswith("Unnamed")])
    df["period"] = df["year"] * 10 + df["quarter"]
    df["period_label"] = df["year"].astype(str) + " Q" + df["quarter"].astype(str)
    df["state_name"] = df["states"].map(pretty_state)
    if "district" in df.columns:
        df["district_name"] = df["district"].map(pretty_district)
    return df


def load_all() -> dict[str, pd.DataFrame]:
    """Load all six PhonePe Pulse CSVs."""
    return {n: _read(n) for n in [
        "aggregated_transaction", "aggregated_user",
        "map_transaction", "map_user", "top_transaction", "top_user"]}


def build_master(data: dict[str, pd.DataFrame], trans_type: str = "All") -> pd.DataFrame:
    """State x quarter master table.

    Merges aggregated_transaction (optionally filtered by transaction type) with
    map_user (district registered users summed to state level).
    """
    t = data["aggregated_transaction"]
    if trans_type != "All":
        t = t[t["trans_type"] == trans_type]
    keys = ["states", "state_name", "year", "quarter", "period", "period_label"]
    txn = t.groupby(keys, as_index=False)[["trans_counts", "amount"]].sum()
    usr = (data["map_user"].groupby(keys, as_index=False)["registered_user_counts"].sum()
           .rename(columns={"registered_user_counts": "registered_users"}))
    m = txn.merge(usr, on=keys, how="outer").fillna({"trans_counts": 0, "amount": 0, "registered_users": 0})
    return add_ratios(m)


def build_district_master(data: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """District x quarter table: map_transaction merged with map_user."""
    keys = ["states", "state_name", "district", "district_name", "year", "quarter", "period", "period_label"]
    mt = data["map_transaction"][keys + ["trans_counts", "amount"]]
    mu = data["map_user"][keys + ["registered_user_counts"]].rename(
        columns={"registered_user_counts": "registered_users"})
    d = mt.merge(mu, on=keys, how="outer").fillna({"trans_counts": 0, "amount": 0, "registered_users": 0})
    return add_ratios(d)


def add_ratios(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["avg_value"] = np.where(df["trans_counts"] > 0, df["amount"] / df["trans_counts"].replace(0, np.nan), np.nan)
    df["txn_per_user"] = np.where(df["registered_users"] > 0, df["trans_counts"] / df["registered_users"].replace(0, np.nan), np.nan)
    return df


# ----------------------------------------------------------------------------
# Scoping & aggregation
# ----------------------------------------------------------------------------
def scope(df: pd.DataFrame, year, quarter, state=None) -> pd.DataFrame:
    out = df
    if year != "All":
        out = out[out["year"] == int(year)]
    if quarter != "All":
        out = out[out["quarter"] == int(quarter)]
    if state and state != "All India":
        out = out[out["state_name"] == state]
    return out


def _derive(g: pd.DataFrame) -> pd.DataFrame:
    g = g.copy()
    g["avg_value"] = g["amount"] / g["trans_counts"].replace(0, np.nan)
    g["txn_per_user"] = g["trans_counts"] / g["registered_users"].replace(0, np.nan)
    return g


def period_series(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate to one row per period (sum across whatever geography is in df)."""
    g = df.groupby(["period", "period_label", "year", "quarter"], as_index=False)[
        ["trans_counts", "amount", "registered_users"]].sum().sort_values("period")
    return _derive(g).reset_index(drop=True)


def add_growth(ts: pd.DataFrame, col: str) -> pd.DataFrame:
    ts = ts.copy()
    ts["qoq"] = ts[col].pct_change(1)
    ts["yoy"] = ts[col].pct_change(4)
    return ts


def group_table(df: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    """Aggregate a scoped frame by geography.

    Transactions are summed over the scoped periods; registered users are a
    cumulative stock, so only the latest period in scope is used.
    """
    if df.empty:
        return pd.DataFrame(columns=by + ["trans_counts", "amount", "registered_users", "avg_value", "txn_per_user"])
    flows = df.groupby(by, as_index=False)[["trans_counts", "amount"]].sum()
    latest = df[df["period"] == df["period"].max()]
    stock = latest.groupby(by, as_index=False)["registered_users"].sum()
    return _derive(flows.merge(stock, on=by, how="left"))


def state_growth(master: pd.DataFrame, metric_col: str, period: int, basis: str) -> pd.DataFrame:
    """Growth of `metric_col` per state at `period`, vs previous quarter (QoQ) or same quarter last year (YoY)."""
    lag = 1 if basis == "QoQ" else 4
    periods = sorted(master["period"].unique())
    if period not in periods or periods.index(period) - lag < 0:
        return pd.DataFrame(columns=["state_name", "growth"])
    prev = periods[periods.index(period) - lag]
    cur = master[master["period"] == period].set_index("state_name")[metric_col]
    old = master[master["period"] == prev].set_index("state_name")[metric_col]
    g = (cur / old.replace(0, np.nan) - 1).rename("growth").reset_index()
    return g.replace([np.inf, -np.inf], np.nan).dropna()


def cagr(first: float, last: float, quarters: int) -> float:
    if first is None or first <= 0 or quarters <= 0:
        return np.nan
    return (last / first) ** (4 / quarters) - 1


# ----------------------------------------------------------------------------
# Geo helpers
# ----------------------------------------------------------------------------
def _norm(s: str) -> str:
    return re.sub(r"[^a-z]", "", str(s).lower().replace("&", "and"))


def load_geojson(timeout: int = 8) -> dict | None:
    """Local file first (data/india_states.geojson), otherwise download. Returns None on failure."""
    local = DATA_DIR / "india_states.geojson"
    if local.exists():
        try:
            return json.loads(local.read_text(encoding="utf-8"))
        except Exception:
            pass
    for url in GEOJSON_URLS:
        try:
            with urllib.request.urlopen(url, timeout=timeout) as r:
                gj = json.loads(r.read().decode("utf-8"))
            if gj.get("features"):
                return gj
        except Exception:
            continue
    return None


def match_states_to_geojson(gj: dict, states: list[str]) -> tuple[str, dict[str, list[str]]]:
    """Auto-detect which GeoJSON property holds state names and map each raw state key to feature name(s)."""
    feats = gj["features"]
    keys = [k for k, v in feats[0]["properties"].items() if isinstance(v, str)]
    state_norm = {_norm(pretty_state(s)): s for s in states}
    best_key, best_hits = None, -1
    for k in keys:
        names = {_norm(f["properties"].get(k, "")) for f in feats}
        hits = sum(1 for n in state_norm if n in names or difflib.get_close_matches(n, names, 1, 0.85))
        if hits > best_hits:
            best_key, best_hits = k, hits
    if best_key is None:
        return "", {}
    feat_names = {_norm(f["properties"].get(best_key, "")): f["properties"].get(best_key, "") for f in feats}
    overrides = {
        "dadra-&-nagar-haveli-&-daman-&-diu": [
            _norm(n) for n in ["Dadara & Nagar Havelli", "Dadra & Nagar Havelli", "Dadra and Nagar Haveli",
                               "Daman & Diu", "Daman and Diu", "Dadra & Nagar Haveli & Daman & Diu"]],
        "andaman-&-nicobar-islands": [_norm(n) for n in ["Andaman & Nicobar Island", "Andaman & Nicobar Islands"]],
    }
    mapping: dict[str, list[str]] = {}
    for raw in states:
        cands = overrides.get(raw, []) + [_norm(pretty_state(raw))]
        found = [feat_names[c] for c in cands if c in feat_names]
        if not found:
            close = difflib.get_close_matches(_norm(pretty_state(raw)), list(feat_names), 1, 0.85)
            found = [feat_names[c] for c in close]
        mapping[raw] = list(dict.fromkeys(found))
    return best_key, mapping

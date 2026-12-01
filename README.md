# PhonePe Pulse – Geo-Visualization Dashboard (Streamlit)

Interactive dashboard on the PhonePe Pulse data (2018 Q1 – 2022 Q4): state choropleth / bubble map,
KPIs with QoQ/YoY growth, CAGR, transaction-type mix, device brands, district drill-down and top-10 lists.

## Run locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Files
| File | Purpose |
|---|---|
| `app.py` | Streamlit UI (6 tabs, 13 dropdowns) |
| `utils.py` | Data loading, merging, growth/CAGR, GeoJSON matching, formatting |
| `data/*.csv` | The six pre-processed PhonePe Pulse files |
| `.streamlit/config.toml` | Theme + XSRF protection |

## Deploy on Streamlit Community Cloud
1. Push this folder to a public GitHub repo.
2. Go to https://share.streamlit.io → *New app* → pick the repo, branch `main`, main file `app.py`.
3. Deploy, then paste the repo and app URLs into `REPORT.md`.

## Map note
The shape map downloads an India-states GeoJSON at runtime. To make it fully offline/self-contained, save any
India-states GeoJSON as `data/india_states.geojson` (it is used first). If neither is available the app falls
back to the bubble map automatically.

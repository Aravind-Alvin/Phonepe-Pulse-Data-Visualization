# PhonePe Pulse – Live Geo-Visualization Dashboard
**Project report**

| | |
|---|---|
| GitHub repository | `<paste your GitHub repo link here>` |
| Streamlit app | `<paste your Streamlit Community Cloud link here>` |
| Tech stack | Python, Pandas, Plotly, Streamlit |
| Data | PhonePe Pulse, 2018 Q1 – 2022 Q4, 36 states/UTs, 732 districts |

## 1. Problem statement
Build an interactive, secure and user-friendly geo-visualization dashboard on the PhonePe Pulse data, with at least
10 dropdown options, growth-rate/KPI tracking and written insights. Tableau/Power BI were suggested, but the
deliverable requested here is a **Streamlit** dashboard.

## 2. Approach
1. **Merge the six files.** `aggregated_transaction` (state × type) and `map_user` (district registered users summed
   to state) were joined on state/year/quarter into a state-quarter master table. `map_transaction` and `map_user`
   were joined on state/district/year/quarter into a district master. `aggregated_user` (brands) and the `top_*`
   files feed the device and top-10 views.
2. **Derived metrics.** Average transaction value (amount ÷ count), transactions per registered user, QoQ and YoY
   growth, CAGR and growth multiples.
3. **Geo layer.** State choropleth (GeoJSON, auto-matched to the data's state names, including the merged
   Dadra & Nagar Haveli and Daman & Diu) with an automatic bubble-map fallback.
4. **Dashboard.** Six tabs: Geo Map, Trends & Growth, Transaction Types, Users & Devices, Districts & Top Lists,
   Merged Data (with CSV download).
5. **Quality notes.** No missing values; state totals in `aggregated_transaction` equal the sums of
   `map_transaction` (ratio = 1.0 for all 720 state-quarters). Registered users are cumulative, so the dashboard uses
   the latest quarter in the selection rather than summing across quarters. Brand data exists only up to 2022 Q1.

## 3. Dashboard features
**13 dropdowns:** Year, Quarter, Metric (5 options), Transaction type, Growth basis (YoY/QoQ), State/UT, District,
Device brand, Map style, Colour scale, Top N, Ranking order, Trend chart type.

**KPIs:** total transactions, payment value, average ticket size, registered users, transactions per user, each with
QoQ/YoY growth; plus CAGR, growth multiple, best-growth quarter, top-3 district concentration.

**Security and efficiency:** read-only data, no user-supplied text is evaluated or stored, all inputs are fixed
dropdowns, XSRF protection enabled, `st.cache_data` for loading and merging, one small outbound request (GeoJSON,
cached 24 h).

## 4. Insights (from the supplied data)
**Hyper-growth, now maturing.** Quarterly payment value grew from ₹0.17 lakh crore (2018 Q1) to ₹18.9 lakh crore
(2022 Q4), about 110×; transaction count grew about 90× (13.4 crore to 1.2 billion). Compound annual growth is about
169% for value and 158% for count, against about 60% for registered users, so usage per user rose far faster than
the user base. YoY value growth slowed from 183% (2021 Q2) to 63% (2022 Q4), and QoQ growth was 7% in 2022 Q3 and
14% in 2022 Q4, a clear sign of maturation.

**Seasonality.** Q4 has repeatedly been a strong quarter (QoQ +26% in 2021 Q4 versus +23% in Q3 2021, and +14% versus
+7% in 2022), consistent with festive-season spending, although 2020 Q3 and 2020 Q4 growth were also high as activity
recovered during the pandemic year.

**Concentration.** In 2022 the top 5 states (Telangana, Maharashtra, Karnataka, Andhra Pradesh, Rajasthan) account for
about 54% of payment value and the top 10 about 80%. Telangana leads by value (about ₹9.3 lakh crore, 14.5%), followed by
Maharashtra and Karnataka. Maharashtra leads by count (5.75 billion) and by registered users (5.6 crore at 2022 Q4),
followed by Uttar Pradesh (4.6 crore) and Karnataka (3.6 crore). At district level, Hyderabad (7.4% of national value),
Bengaluru Urban (6.0%), Pune (3.5%) and Jaipur (3.3%) lead; the top 10 districts of 732 hold about 29% of value.
Telangana's ranking above Maharashtra is a feature of the supplied data, and the dashboard reports it as is.

**Under-penetrated markets.** Uttar Pradesh is 2nd in users but has only about 57 transactions per user versus about
71 in Telangana (highest), 39 in Madhya Pradesh and 38 in Karnataka. Lakshadweep (2.5), Mizoram (5.2), Tripura (7.7)
and Nagaland (7.7) have the lowest engagement. These are the clearest activation opportunities.

**Fastest and slowest growth (YoY value, 2022 Q4).** Meghalaya (+134%), Andaman & Nicobar (+106%), Telangana (+103%),
Madhya Pradesh (+98%) and Chandigarh (+94%) lead; Puducherry (+7%), Lakshadweep (+7%), Jammu & Kashmir (+14%) and
Mizoram (+15%) trail, and Andhra Pradesh (+23%) is the notable slowdown among large states.

**Category shift.** Merchant payments went from 10% of transactions in 2018 to 53% in 2022, now the largest category by
count, while recharge and bill payments fell from 37% to 9%. Peer-to-peer still dominates value (78% in 2022, 88% in
2018), with the highest average ticket (about ₹3,337 versus about ₹577 for merchant payments), so P2P drives value and
merchant payments drive volume.

**Devices (to 2022 Q1).** Xiaomi leads (23.7%), then Vivo (20.7%), Samsung (17.7%), Oppo (13.2%) and Realme (8.8%).
Since 2018 Q1, Xiaomi fell from 25.4% and Samsung from 20.5%, while Vivo rose from 12.6%, so the Android base is
shifting toward Vivo, Oppo and Realme.

## 5. Recommendations
- Prioritise engagement campaigns in high-user, low-usage states such as Uttar Pradesh and Bihar.
- Invest in merchant acceptance and incentives, since merchant payments are the fastest-growing category.
- Track YoY growth rather than raw totals; the growth rate is the earliest signal of saturation in leading states.
- Watch Q4 closely for festive-season upside, though the data shows this is not consistent every year.
- Pilot cheaper-device-friendly (lite) experiences, given the Vivo/Oppo/Realme share gain.

## 6. Limitations and future work
Brand data ends at 2022 Q1; district-level data is not split by transaction type; there is no pincode level in the
supplied files. Possible extensions: forecasting (e.g. Prophet), per-capita metrics with census data, and pulling the
live PhonePe Pulse GitHub repo on a schedule.

## 7. How to run / deploy
See `README.md`. Locally: `pip install -r requirements.txt && streamlit run app.py`.

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import re
import io
from datetime import datetime

# ---------------------------
# Page & Styling
# ---------------------------
st.set_page_config(page_title="📊 Amazon PPC Pro Dashboard", layout="wide")

st.markdown(
    """
    <style>
        .main h1 { color: #2E8B57; font-size: 40px; text-align: center; }
        .kpi-card { 
            background: linear-gradient(135deg, #00b09b 0%, #96c93d 100%);
            color: white; padding: 18px; border-radius: 16px; box-shadow: 0 8px 24px rgba(0,0,0,.08);
            height: 100%; 
        }
        .kpi-title { font-size: .95rem; opacity: .9; margin-bottom: .35rem }
        .kpi-value { font-size: 1.6rem; font-weight: 700; margin-bottom: .15rem }
        .kpi-delta { font-size: .9rem; opacity: .95 }
        .section { border-radius: 18px; padding: 14px 16px; background: #ffffff; box-shadow: 0 8px 24px rgba(0,0,0,.06); }
    </style>
    """,
    unsafe_allow_html=True,
)
st.markdown("<h1>📊 Amazon PPC Performance – Pro</h1>", unsafe_allow_html=True)
st.caption("Auto-refreshes weekly. Force refresh available in the sidebar.")
st.markdown("---")

# ---------------------------
# Helpers
# ---------------------------
ALIASES = {
    "week": ["week", "date", "week_start", "week_end", "week_date"],
    "total_sales": ["total sales", "sales", "revenue", "total_sales"],
    "total_orders": ["total orders", "orders", "total_orders"],
    "total_units": ["total units", "units"],
    "organic_orders": ["organic orders", "orders organic", "org orders"],
    "ppc_orders": ["ppc orders", "ad orders", "sponsored orders"],
    "ppc_spend": ["ppc spend", "ad spend", "sponsored spend", "spend"],
    "ppc_sales": ["ppc sales", "ad sales", "sponsored sales"],
    "acos": ["acos"],
    "tacos": ["tacos", "blended acos"],
    "conversion": ["conversion", "cr", "conv", "conversion rate"],
    "avg_price": ["average selling price", "asp", "avg price"],
    "organic_share": ["organic sales share", "organic share %", "organic share"],
    "ppc_share": ["ppc sales share", "ppc share %", "ppc share"],
    "sessions": ["sessions", "traffic"],
    "campaign": ["campaign", "campaign_name"],
    "keyword": ["keyword", "target", "search term"],
    "clicks": ["clicks"],
    "impressions": ["impressions", "impr"],
    "cpc": ["cpc", "avg cpc"],
}

def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    mapping = {}
    cols_lower = {c: re.sub(r'\s+', ' ', str(c)).strip().lower() for c in df.columns}
    for key, names in ALIASES.items():
        for c, low in cols_lower.items():
            # exact match or contained forms
            for n in names:
                if low == n or low.replace(" ", "") == n.replace(" ", "") or low in n or n in low:
                    mapping[c] = key
    out = df.copy()
    for old, new in mapping.items():
        out.rename(columns={old: new}, inplace=True)
    return out

def to_number(s):
    if pd.isna(s):
        return np.nan
    if isinstance(s, (int, float, np.number)):
        return s
    s = str(s).strip()
    if s.upper() in ["#DIV/0!", "NA", "N/A", "INF", "NONE", ""]:
        return np.nan
    s = s.replace(",", "").replace("₹", "").replace("$", "")
    if s.endswith("%"):
        try:
            return float(s[:-1])
        except Exception:
            return np.nan
    try:
        return float(s)
    except Exception:
        return np.nan

def wow(current, previous):
    if previous in [None, 0, np.nan] or pd.isna(previous) or previous == 0:
        return None
    return round((current - previous) * 100.0 / previous, 2)

# ---------------------------
# Data loaders (cached weekly)
# ---------------------------
@st.cache_data(ttl=60 * 60 * 24 * 7, show_spinner=False)
def load_csv_from_bytes(file_bytes: bytes) -> pd.DataFrame:
    # robust read from bytes (UploadedFile.read())
    try:
        return pd.read_csv(io.BytesIO(file_bytes), encoding="utf-8", errors="ignore")
    except Exception:
        # fallback to pandas default attempt
        return pd.read_csv(io.BytesIO(file_bytes))

@st.cache_data(ttl=60 * 60 * 24 * 7, show_spinner=False)
def load_csv_from_url(url: str) -> pd.DataFrame:
    return pd.read_csv(url)

# ---------------------------
# Sidebar controls
# ---------------------------
with st.sidebar:
    st.header("⚙️ Controls")
    st.write("**Source**")
    src = st.radio("Choose data source", ["Upload CSV", "Google Sheet CSV URL"], horizontal=True)

    uploaded = None
    sheet_url = None
    if src == "Upload CSV":
        uploaded = st.file_uploader("Upload Weekly Data CSV", type=["csv"])
    else:
        sheet_url = st.text_input("Paste published CSV link (Google Sheets > File > Share > Publish)")

    currency = st.selectbox("Currency", ["USD", "PKR"])
    fx = st.number_input(
        "USD ➜ PKR (optional)",
        min_value=0.0,
        value=0.0,
        help="Agar PKR select ho aur yahan 0 hai to values USD hi rahengi.",
    )

    st.write("")
    force = st.button("🔄 Force Refresh (clear cache)")
    if force:
        load_csv_from_bytes.clear()
        load_csv_from_url.clear()
        st.rerun()

# ---------------------------
# Load raw dataframe
# ---------------------------
if src == "Upload CSV":
    if uploaded is None:
        st.info("Please upload your weekly CSV to continue. Sample CSV available below.")
        st.download_button(
            "📥 Download sample_amazon_ppc.csv",
            data=(
                b"Week,Total Sales,Total Orders,Total Units,Organic Orders,PPC Orders,PPC Spend,PPC Sales,ACOS,TACOS,Conversion,Average Selling Price,Organic Sales Share,PPC Sales Share,Sessions\n"
                b"2025-05-25,372,24,25,10,14,84.10,208.32,37.68,22.61,19.05,14.88,41.67,58.33,126\n"
                b"2025-06-01,505.92,32,34,18,14,85.17,208.32,40.88,16.83,26.23,14.88,56.25,43.75,122\n"
                b"2025-06-08,372,24,25,12,12,82.92,193.44,42.86,22.29,16.44,14.88,50.00,50.00,146\n"
            ),
            file_name="sample_amazon_ppc.csv",
            mime="text/csv",
        )
        st.stop()
    try:
        raw = load_csv_from_bytes(uploaded.read())
    except Exception as e:
        st.error(f"Error reading uploaded file: {e}")
        st.stop()
else:
    if not sheet_url:
        st.warning("Paste a valid published CSV URL to continue.")
        st.stop()
    try:
        raw = load_csv_from_url(sheet_url)
    except Exception as e:
        st.error(f"Failed to read URL: {e}")
        st.stop()

# quick raw preview for debugging
st.markdown("### 🔎 Raw uploaded data (first 5 rows)")
st.dataframe(raw.head())

# ---------------------------
# Prepare & clean
# ---------------------------
df = normalize_columns(raw)

# 🚑 Remove duplicate columns
df = df.loc[:, ~df.columns.duplicated()]

# preview normalized columns
st.markdown("### 🔎 Normalized columns & preview")
col_preview = pd.DataFrame({
    "original_columns": list(raw.columns),
    "normalized_guess": [ (lambda c: next((v for v,k in [(c,k) for k in df.columns if True] ), "")) (c) for c in raw.columns ]
})
# show normalized mapping by showing normalized df head and actual columns
st.write("Normalized DataFrame columns:", list(df.columns))
st.dataframe(df.head())

# numeric conversion
num_cols_candidate = [
    "total_sales","total_orders","total_units","organic_orders","ppc_orders",
    "ppc_spend","ppc_sales","acos","tacos","conversion","avg_price",
    "organic_share","ppc_share","sessions","clicks","impressions","cpc"
]
for c in num_cols_candidate:
    if c in df.columns:
        df[c] = df[c].apply(to_number)

# week/date handling (robust)
if "week" in df.columns:
    # try typical parse first, then dayfirst fallback
    df["_week_dt"] = pd.to_datetime(df["week"], errors="coerce")
    if df["_week_dt"].isna().all():
        df["_week_dt"] = pd.to_datetime(df["week"], dayfirst=True, errors="coerce")
    # if still all NaT, try extract YYYY-MM-DD inside string
    if df["_week_dt"].isna().all():
        extracted = df["week"].astype(str).str.extract(r"(\d{4}-\d{2}-\d{2})")[0]
        df["_week_dt"] = pd.to_datetime(extracted, errors="coerce")
    # final fallback to index
    if df["_week_dt"].isna().all():
        df["_week_dt"] = pd.RangeIndex(len(df))
else:
    # if no week column, create sequential week index
    df["_week_dt"] = pd.RangeIndex(len(df))

# infer week_start and year_week for labels if datetime
if pd.api.types.is_datetime64_any_dtype(df["_week_dt"]):
    df["week_start"] = df["_week_dt"].dt.to_period("W-MON").apply(lambda r: r.start_time)
    df["year_week"] = df["week_start"].dt.strftime("%Y-W%U")
else:
    df["week_start"], df["year_week"] = df["_week_dt"], df["_week_dt"].astype(str)

df.sort_values(by="week_start", inplace=True, ignore_index=True)

# currency conversion helper
def cv(v):
    if currency == "PKR" and fx and fx > 0:
        return v * fx
    return v

# ---------------------------
# Sidebar Filters (post-load)
# ---------------------------
with st.sidebar:
    if pd.api.types.is_datetime64_any_dtype(df["week_start"]):
        min_d, max_d = df["week_start"].min().date(), df["week_start"].max().date()
        date_range = st.date_input("Date / Week Range", [min_d, max_d])
    else:
        date_range = None

    roll = st.slider("Smoothing (weeks – rolling mean)", min_value=1, max_value=6, value=1, step=1)
    target_acos = st.number_input("Target ACOS %", min_value=0.0, value=30.0, step=0.5)
    target_tacos = st.number_input("Target TACOS %", min_value=0.0, value=15.0, step=0.5)

if date_range and len(date_range) == 2 and pd.api.types.is_datetime64_any_dtype(df["week_start"]):
    start, end = pd.to_datetime(date_range[0]), pd.to_datetime(date_range[1])
    mask = (df["week_start"] >= start) & (df["week_start"] <= end)
    dff = df.loc[mask].copy()
else:
    dff = df.copy()

if dff.empty:
    st.warning("Selected range me data empty hai. Check your date format or expand the date range.")
    st.stop()

# ---------------------------
# Derived metrics
# ---------------------------
for m in ["total_sales", "ppc_spend", "ppc_sales", "total_orders", "total_units", "acos", "tacos", "conversion"]:
    if m in dff.columns:
        dff[m + "_sm"] = dff[m].rolling(roll, min_periods=1).mean()

roas = np.nan
if {"ppc_sales", "ppc_spend"}.issubset(dff.columns):
    spend_sum = dff["ppc_spend"].sum()
    roas = (dff["ppc_sales"].sum() / spend_sum) if spend_sum and spend_sum != 0 else np.nan

cpo = np.nan
if {"ppc_orders", "ppc_spend"}.issubset(dff.columns):
    orders_sum = dff["ppc_orders"].sum()
    cpo = (dff["ppc_spend"].sum() / orders_sum) if orders_sum and orders_sum != 0 else np.nan

latest_row = dff.iloc[-1]
prev_row = dff.iloc[-2] if len(dff) > 1 else latest_row

sg = wow(latest_row.get("total_sales", np.nan), prev_row.get("total_sales", np.nan))
og = wow(latest_row.get("total_orders", np.nan), prev_row.get("total_orders", np.nan))
ug = wow(latest_row.get("total_units", np.nan), prev_row.get("total_units", np.nan))

avg_acos = dff["acos"].mean() if "acos" in dff.columns else np.nan
avg_tacos = dff["tacos"].mean() if "tacos" in dff.columns else np.nan
avg_conv = dff["conversion"].mean() if "conversion" in dff.columns else np.nan

agg_last4 = dff.tail(4)
last4_sales_ma = agg_last4["total_sales"].mean() if "total_sales" in dff.columns else np.nan
sales_vs_4wma = wow(latest_row.get("total_sales", np.nan), last4_sales_ma) if last4_sales_ma and not pd.isna(last4_sales_ma) else None

# ---------------------------
# KPI Grid
# ---------------------------
k1, k2, k3, k4, k5, k6, k7, k8 = st.columns(8)
with k1:
    st.markdown(f"<div class='kpi-card'><div class='kpi-title'>Total Sales</div><div class='kpi-value'>{'₨' if currency=='PKR' and fx>0 else '$'}{cv(dff.get('total_sales', pd.Series([0])).sum()):,.2f}</div><div class='kpi-delta'>{'—' if sg is None else ('↑ ' if sg>=0 else '↓ ')+str(abs(sg))+'% WoW'}</div></div>", unsafe_allow_html=True)
with k2:
    st.markdown(f"<div class='kpi-card'><div class='kpi-title'>Total Orders</div><div class='kpi-value'>{int(dff.get('total_orders', pd.Series([0])).sum()):,}</div><div class='kpi-delta'>{'—' if og is None else ('↑ ' if og>=0 else '↓ ')+str(abs(og))+'% WoW'}</div></div>", unsafe_allow_html=True)
with k3:
    st.markdown(f"<div class='kpi-card'><div class='kpi-title'>Total Units</div><div class='kpi-value'>{int(dff.get('total_units', pd.Series([0])).sum()):,}</div><div class='kpi-delta'>{'—' if ug is None else ('↑ ' if ug>=0 else '↓ ')+str(abs(ug))+'% WoW'}</div></div>", unsafe_allow_html=True)
with k4:
    st.markdown(f"<div class='kpi-card'><div class='kpi-title'>Avg ACOS</div><div class='kpi-value'>{'' if pd.isna(avg_acos) else f'{avg_acos:.2f}%'}</div><div class='kpi-delta'>Target {int(target_acos)}%</div></div>", unsafe_allow_html=True)
with k5:
    st.markdown(f"<div class='kpi-card'><div class='kpi-title'>Avg TACOS</div><div class='kpi-value'>{'' if pd.isna(avg_tacos) else f'{avg_tacos:.2f}%'}</div><div class='kpi-delta'>Target {int(target_tacos)}%</div></div>", unsafe_allow_html=True)
with k6:
    st.markdown(f"<div class='kpi-card'><div class='kpi-title'>Conv. Rate</div><div class='kpi-value'>{'' if pd.isna(avg_conv) else f'{avg_conv:.2f}%'}</div><div class='kpi-delta'>Weekly avg</div></div>", unsafe_allow_html=True)
with k7:
    roas_txt = "—" if pd.isna(roas) else f"{roas:.2f}x"
    st.markdown(f"<div class='kpi-card'><div class='kpi-title'>ROAS</div><div class='kpi-value'>{roas_txt}</div><div class='kpi-delta'>PPC Sales / Spend</div></div>", unsafe_allow_html=True)
with k8:
    sv4 = "—" if sales_vs_4wma is None else ("↑ " if sales_vs_4wma >= 0 else "↓ ") + f"{abs(sales_vs_4wma)}% vs 4WMA"
    st.markdown(f"<div class='kpi-card'><div class='kpi-title'>Momentum</div><div class='kpi-value'>{sv4}</div><div class='kpi-delta'>Latest vs last 4 weeks</div></div>", unsafe_allow_html=True)

st.markdown("---")

# ---------------------------
# Charts & Tabs
# ---------------------------
tab1, tab2, tab3, tab4 = st.tabs(["📈 Trends", "📊 Breakdown", "🧭 Drilldowns", "🔍 Insights"])

with tab1:
    if "total_sales" in dff.columns:
        ycol = "total_sales_sm" if "total_sales_sm" in dff.columns else "total_sales"
        fig = px.line(dff, x="week_start", y=dff[ycol].apply(cv), markers=True, title="Weekly Sales Trend")
        fig.update_layout(yaxis_title=f"Sales ({'PKR' if currency=='PKR' and fx>0 else 'USD'})", xaxis_title="Week")
        st.plotly_chart(fig, use_container_width=True)

    if {"ppc_spend", "ppc_sales"}.issubset(dff.columns):
        tmp = dff.copy()
        tmp["ppc_spend_cv"] = tmp["ppc_spend"].apply(cv)
        tmp["ppc_sales_cv"] = tmp["ppc_sales"].apply(cv)
        fig = px.line(tmp, x="week_start", y=["ppc_spend_cv", "ppc_sales_cv"], markers=True, title="PPC Spend vs PPC Sales")
        fig.update_layout(yaxis_title=f"Amount ({'PKR' if currency=='PKR' and fx>0 else 'USD'})", xaxis_title="Week")
        st.plotly_chart(fig, use_container_width=True)

    cols_rat = [c for c in ["acos", "tacos"] if c in dff.columns]
    if cols_rat:
        ycols = [c + "_sm" if c + "_sm" in dff.columns else c for c in cols_rat]
        fig = px.line(dff, x="week_start", y=ycols, markers=True, title="ACOS & TACOS Trend (%)")
        fig.update_layout(xaxis_title="Week", yaxis_title="Percent")
        st.plotly_chart(fig, use_container_width=True)

with tab2:
    cols_orders = [c for c in ["total_orders", "organic_orders", "ppc_orders"] if c in dff.columns]
    if cols_orders:
        fig = px.bar(dff, x="week_start", y=cols_orders, barmode="group", title="Orders Breakdown (Organic vs PPC)")
        fig.update_layout(xaxis_title="Week", yaxis_title="Orders")
        st.plotly_chart(fig, use_container_width=True)

    if {"organic_share", "ppc_share"}.issubset(dff.columns):
        last = dff.iloc[-1]
        fig = px.pie(names=["Organic Sales", "PPC Sales"], values=[last["organic_share"], last["ppc_share"]],
                     title="Sales Share (Latest Week)", hole=0.35)
        st.plotly_chart(fig, use_container_width=True)

    if "total_sales" in dff.columns:
        top5 = dff.nlargest(5, "total_sales")[["week_start", "total_sales"]].copy()
        top5["total_sales"] = top5["total_sales"].apply(cv)
        fig = px.bar(top5, x="week_start", y="total_sales", title="Top 5 Weeks by Sales", text="total_sales")
        fig.update_layout(yaxis_title=f"Sales ({'PKR' if currency=='PKR' and fx>0 else 'USD'})")
        st.plotly_chart(fig, use_container_width=True)

with tab3:
    if "campaign" in dff.columns:
        st.subheader("Campaign Performance")
        cmps = sorted([c for c in dff["campaign"].dropna().unique()])
        sel_cmp = st.multiselect("Select campaign(s)", options=cmps, default=cmps[:3] if cmps else [])
        dfd = dff[dff["campaign"].isin(sel_cmp)] if sel_cmp else dff.copy()
        if not dfd.empty:
            agg_cols = {k: "sum" for k in ["total_sales", "ppc_spend", "ppc_sales", "total_orders", "ppc_orders"] if k in dfd.columns}
            if "acos" in dfd.columns:
                agg_cols["acos"] = "mean"
            cmp_tbl = dfd.groupby("campaign").agg(agg_cols).reset_index()
            if {"ppc_sales", "ppc_spend"}.issubset(cmp_tbl.columns):
                cmp_tbl["roas"] = cmp_tbl["ppc_sales"] / cmp_tbl["ppc_spend"].replace(0, np.nan)
            st.dataframe(cmp_tbl, use_container_width=True)

    if "keyword" in dff.columns:
        st.subheader("Keyword/Target Performance")
        cols = [c for c in ["ppc_sales", "ppc_spend", "ppc_orders", "clicks", "impressions", "cpc"] if c in dff.columns]
        if cols:
            topk = dff.groupby("keyword")[cols].sum().sort_values(by=cols[0], ascending=False).head(50).reset_index()
            if {"ppc_sales", "ppc_spend"}.issubset(topk.columns):
                topk["roas"] = topk["ppc_sales"] / topk["ppc_spend"].replace(0, np.nan)
            st.dataframe(topk, use_container_width=True)

with tab4:
    st.subheader("Automated Insights & Alerts")
    ins = []
    if "acos" in dff.columns and not dff["acos"].dropna().empty:
        if avg_acos > target_acos:
            ins.append("⚠️ **ACOS** high. Keywords/bids ko optimize karein, negative keywords add karein.")
        else:
            ins.append("✅ **ACOS** within target. Scaling opportunities maujood.")
    if "tacos" in dff.columns and not dff["tacos"].dropna().empty:
        if avg_tacos > target_tacos:
            ins.append("⚠️ **TACOS** elevated. Product page CRO/organic ranking par kaam karein.")
        else:
            ins.append("✅ **TACOS** healthy. Paid + organic balance theek lag raha hai.")
    if sg is not None:
        if sg >= 0:
            ins.append(f"📈 Sales WoW **+{sg}%**. Achhi momentum — top campaigns scale karein.")
        else:
            ins.append(f"📉 Sales WoW **{sg}%**. Budgets/bids review karein, low CTR/CR ad groups optimize karein.")
    if {"ppc_spend", "ppc_sales"}.issubset(dff.columns):
        spend = dff["ppc_spend"].sum()
        sales_ppc = dff["ppc_sales"].sum()
        if spend > 0 and sales_ppc / spend < 2:
            ins.append("🧐 **ROAS < 2x**. Bids reduce ya underperforming targets pause karein.")
        elif spend > 0 and sales_ppc / spend >= 3:
            ins.append("🚀 **ROAS ≥ 3x**. Scale candidates mil rahe hain — budgets & bids cautiously increase.")
    if pd.api.types.is_datetime64_any_dtype(dff["week_start"]) and "total_sales" in dff.columns:
        last_week = dff["week_start"].iloc[-1]
        same_week_last_year = last_week - pd.DateOffset(years=1)
        ref = dff.loc[dff["week_start"] == same_week_last_year, "total_sales"]
        if not ref.empty:
            ins.append(f"📅 Seasonality: current week sales vs same week last year **{wow(dff['total_sales'].iloc[-1], ref.iloc[0])}%**.")
    if not ins:
        st.info("No specific alerts — metrics look stable.")
    else:
        for i in ins:
            st.write("- " + i)

# ---------------------------
# Data Preview & Export
# ---------------------------
with st.expander("🔎 Data Preview"):
    st.dataframe(dff.drop(columns=[c for c in ["_week_dt"] if c in dff.columns]), use_container_width=True)

csv_bytes = dff.to_csv(index=False).encode("utf-8")
st.download_button("📥 Download filtered CSV", data=csv_bytes, file_name="ppc_filtered.csv", mime="text/csv")

kpi_payload = {
    "total_sales": float(dff.get("total_sales", pd.Series([0])).sum()) if "total_sales" in dff.columns else None,
    "total_orders": int(dff.get("total_orders", pd.Series([0])).sum()) if "total_orders" in dff.columns else None,
    "total_units": int(dff.get("total_units", pd.Series([0])).sum()) if "total_units" in dff.columns else None,
    "avg_acos": None if pd.isna(avg_acos) else float(avg_acos),
    "avg_tacos": None if pd.isna(avg_tacos) else float(avg_tacos),
    "avg_conversion": None if pd.isna(avg_conv) else float(avg_conv),
    "roas": None if pd.isna(roas) else float(roas),
    "sales_vs_wow": None if sg is None else float(sg),
    "sales_vs_4wma": None if sales_vs_4wma is None else float(sales_vs_4wma),
}
st.download_button(
    label="📤 Export KPI JSON",
    data=pd.Series(kpi_payload).to_json(),
    file_name="ppc_kpis.json",
    mime="application/json",
)

st.markdown("---")
st.caption("Tip: Deploy on Streamlit Community Cloud and use *cache ttl = 7 days* for weekly auto-refresh. Use the sidebar's Force Refresh after you update the Google Sheet/CSV to see changes immediately.")

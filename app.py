# app.py — NiftyScope: Market Moves at a Glance (final)
# Clean top spacing, upload-aware, explanations, more chart types.

import re, io
import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px

st.set_page_config(page_title="NiftyScope — Market Moves at a Glance", page_icon="📈", layout="wide")

# ===== Global CSS (zero top gap + polished cards) =====
st.markdown("""
<style>
/* 1) Remove Streamlit chrome */
[data-testid="stHeader"], [data-testid="stToolbar"] { display:none !important; }
#MainMenu, header, footer { visibility:hidden !important; }

/* 2) Kill every top padding/margin source (works across Streamlit versions) */
html, body { margin:0 !important; padding:0 !important; }
[data-testid="stAppViewContainer"]                { padding-top:0 !important; margin-top:0 !important; }
[data-testid="stAppViewContainer"] .main          { padding-top:0 !important; margin-top:0 !important; }
main .block-container                             { padding-top:0 !important; margin-top:0 !important; }
.block-container                                  { padding-top:0 !important; margin-top:0 !important; }
section.main                                      { padding-top:0 !important; margin-top:0 !important; }
section.main > div:first-child                    { margin-top:0 !important; }
[data-testid="stVerticalBlock"]                   { padding-top:0 !important; margin-top:0 !important; }
/* Safety pull for the hero in some themes */
.hero { margin-top:-12px !important; }

/* 3) Background */
@keyframes bgmove { 0%{background-position:0% 50%} 50%{background-position:100% 50%} 100%{background-position:0% 50%} }
.stApp { background:linear-gradient(135deg,#0ea5e9,#6366f1,#ec4899);
         background-size:300% 300%; animation:bgmove 22s ease infinite; color:#e5e7eb; }

/* 4) Cards */
.section { background:rgba(17,24,39,.92); border:1px solid rgba(255,255,255,.10);
           border-radius:16px; padding:14px; margin-top:.55rem; box-shadow:0 8px 20px rgba(0,0,0,.28); }
.hero    { position:relative; z-index:1; margin:.10rem 0 .35rem;
           background:linear-gradient(135deg,rgba(255,255,255,.10),rgba(255,255,255,.03));
           border:1px solid rgba(255,255,255,.15); border-radius:16px; padding:14px; }
.hero-title { font-size:28px; font-weight:900; margin:0; color:#fff; }
.hero-sub   { color:#e2e8f0; margin-top:2px; font-size:13px; }
.badge { display:inline-block; margin-right:8px; padding:3px 8px; border:1px solid rgba(255,255,255,.15);
         border-radius:999px; font-size:12px; color:#e5e7eb; background:rgba(255,255,255,.06); }

/* 5) Tiles */
.tile { background:linear-gradient(135deg,rgba(255,255,255,.10),rgba(255,255,255,.04));
        border:1px solid rgba(255,255,255,.10); border-radius:12px; padding:10px; }
.tile h4  { margin:0; font-size:11px; text-transform:uppercase; color:#cbd5e1; }
.tile .val{ font-size:22px; font-weight:800; color:#fff; margin-top:4px; }

/* 6) Banner */
.banner { margin:.30rem 0 .10rem; padding:6px 10px; border:1px dashed rgba(255,255,255,.25);
          border-radius:10px; background:rgba(255,255,255,.06); font-size:12px; color:#e5e7eb; }
.status-ok{color:#34d399;font-weight:700} .status-warn{color:#fbbf24;font-weight:700}

/* 7) Tables & charts rounding */
[data-testid="stDataFrame"] div[role="table"] { border-radius:10px; overflow:hidden; }
.js-plotly-plot, .plot-container { border-radius:12px; }

/* 8) Tight headings */
h2, h3, h4 { margin-bottom:.3rem !important; }
</style>
""", unsafe_allow_html=True)


# ===== CONSTANTS =====
TOPN = 10  # fixed Top-10 everywhere

# ===== Sidebar =====
with st.sidebar:
    st.header("📂 Load Prices")
    price_file = st.file_uploader("Upload Prices (CSV)", type=["csv"])
    st.caption("Required: Date, Symbol (or Ticker), Close. Optional: Open, High, Low, Volume, Sector.")
    use_sample_if_fail = st.toggle("Fallback to sample data if upload fails", value=True)
    st.divider()
    show_breadth = st.toggle("Show market breadth on landing graph", value=True)

# ===== Helpers =====
def _to_num(x):
    if pd.isna(x): return np.nan
    if isinstance(x, (int, float)): return float(x)
    x = re.sub(r"[^0-9.\\-]", "", str(x))
    try: return float(x)
    except: return np.nan

@st.cache_data(show_spinner=False)
def _demo_prices() -> pd.DataFrame:
    rng = pd.date_range("2024-02-01", "2025-01-31", freq="B")
    rows=[]
    for sym, sector, base in [
        ("RELIANCE","Energy",2500), ("HDFCBANK","Financials",1550),
        ("TCS","IT - Software",3600), ("INFY","IT - Software",1500),
        ("ICICIBANK","Banks",1450), ("AIRTEL","Telecom",1200),
        ("ITC","Consumer Staples",430), ("ONGC","Energy",190),
        ("LT","Industrials",3550), ("KOTAKBANK","Banks",1780),
        ("BAJFINANCE","Financials",6900), ("ADANIENT","Industrials",3000),
        ("ASIANPAINT","Consumer Discretionary",2900), ("MARUTI","Consumer Discretionary",11000),
    ]:
        p = base*np.cumprod(1+np.random.normal(0.0003,0.012,len(rng)))
        for d, px in zip(rng,p):
            o=px*(1+np.random.normal(0,0.002)); c=px*(1+np.random.normal(0,0.003))
            hi=max(o,c)*(1+abs(np.random.normal(0.002,0.003)))
            lo=min(o,c)*(1-abs(np.random.normal(0.002,0.003)))
            rows.append([d, sym, o, hi, lo, c, int(abs(np.random.normal(2e6,5e5))), sector])
    return pd.DataFrame(rows, columns=["Date","Symbol","Open","High","Low","Close","Volume","Sector"])

def _smart_read_csv(filelike: io.BytesIO) -> pd.DataFrame:
    errors=[]
    for kwargs in [dict(sep=None, engine="python"), dict(sep=",", engine="python"), dict(sep=";", engine="python")]:
        try:
            return pd.read_csv(filelike, **kwargs)
        except Exception as e:
            errors.append(f"{kwargs}: {e}")
            filelike.seek(0)
    raise ValueError("Could not read CSV:\n" + "\n".join(errors))

def load_prices(filelike: io.BytesIO | None, use_sample_if_fail=True):
    meta = {"source": "Sample", "message": "Using built-in demo dataset.", "ok": True}
    if filelike is None:
        return _demo_prices(), meta
    try:
        raw = _smart_read_csv(filelike)
        cols = {c.lower().strip(): c for c in raw.columns}
        def pick(*names):
            for n in names:
                if n in cols: return cols[n]
            return None
        c_date=pick("date","timestamp"); c_sym=pick("symbol","ticker"); c_close=pick("close","adj close","adj_close")
        c_open=pick("open"); c_high=pick("high"); c_low=pick("low"); c_vol=pick("volume","vol"); c_sector=pick("sector","industry")
        if not all([c_date,c_sym,c_close]): raise ValueError(f"Missing required columns. Found: {list(raw.columns)}")

        dt = pd.to_datetime(raw[c_date], errors="coerce", infer_datetime_format=True)
        if dt.isna().any():
            dt2=pd.to_datetime(raw[c_date], errors="coerce", dayfirst=True, infer_datetime_format=True)
            dt=dt.fillna(dt2)

        df = pd.DataFrame({
            "Date": dt,
            "Symbol": raw[c_sym].astype(str).str.strip().str.upper(),
            "Open": raw[c_open].map(_to_num) if c_open else np.nan,
            "High": raw[c_high].map(_to_num) if c_high else np.nan,
            "Low":  raw[c_low].map(_to_num)  if c_low  else np.nan,
            "Close":raw[c_close].map(_to_num),
            "Volume":raw[c_vol].map(_to_num)  if c_vol  else np.nan,
            "Sector":(raw[c_sector].astype(str).str.strip().replace({"nan": np.nan}) if c_sector else np.nan),
        })
        meta.update({"source": "Uploaded CSV", "message": "Using your uploaded file.", "ok": True, "raw_columns": list(raw.columns)})
        return df, meta
    except Exception as e:
        if use_sample_if_fail:
            meta.update({"source":"Sample (fallback)","message":f"Upload failed → {e}", "ok": False})
            return _demo_prices(), meta
        else:
            st.error(f"Upload failed: {e}")
            st.stop()

# ===== Data =====
prices, meta = load_prices(price_file, use_sample_if_fail=use_sample_if_fail)
prices["Sector"] = prices["Sector"].fillna("Unknown")
prices = prices.dropna(subset=["Date","Symbol","Close"]).sort_values(["Symbol","Date"]).reset_index(drop=True)
if prices.empty: st.stop()

# ===== HERO =====
st.markdown(
    "<div class='hero'>"
    "<div class='badge'>NiftyScope</div><div class='badge'>Client Demo</div>"
    "<h1 class='hero-title'>📊 Market Moves at a Glance</h1>"
    "<div class='hero-sub'>Winners, losers, risk, sectors and co-movement — in one view.</div>"
    "</div>", unsafe_allow_html=True
)

# ===== DATA STATUS =====
min_d_all, max_d_all = prices["Date"].min().date(), prices["Date"].max().date()
st.markdown(
    f"<div class='banner'>Dataset: "
    f"<span class='{ 'status-ok' if meta['ok'] else 'status-warn' }'>{meta['source']}</span> — {meta['message']} "
    f"• Rows: {len(prices):,} • Symbols: {prices['Symbol'].nunique()} • Date range: {min_d_all} → {max_d_all}</div>",
    unsafe_allow_html=True
)

# ===== Date range filter (applies to everything) =====
with st.sidebar:
    sel = st.date_input("Select period", value=(min_d_all, max_d_all), min_value=min_d_all, max_value=max_d_all)
    if isinstance(sel, tuple) and len(sel)==2:
        start_date, end_date = pd.to_datetime(sel[0]), pd.to_datetime(sel[1])
    else:
        start_date, end_date = pd.to_datetime(min_d_all), pd.to_datetime(max_d_all)

prices = prices[(prices["Date"]>=start_date) & (prices["Date"]<=end_date)].copy()
if prices.empty:
    st.error("No data in the selected period. Try widening the dates."); st.stop()

# ===== Metrics & transforms =====
def yearly_return_by_symbol(df):
    first = df.groupby("Symbol")["Close"].first()
    last  = df.groupby("Symbol")["Close"].last()
    return (last/first - 1).dropna().sort_values(ascending=False)

def volatility_by_symbol(df):
    d = df.sort_values(["Symbol","Date"]).copy()
    d["ret"] = d.groupby("Symbol")["Close"].pct_change()
    return d.groupby("Symbol")["ret"].std().fillna(0.0).sort_values(ascending=False)

def cumulative_return_series(df):
    d = df.sort_values(["Symbol","Date"]).copy()
    d["ret"] = d.groupby("Symbol")["Close"].pct_change().fillna(0.0)
    d["cum"] = (1 + d["ret"]).groupby(d["Symbol"]).cumprod() - 1
    return d

def sector_avg_return(df):
    first = df.groupby("Symbol").first(); last = df.groupby("Symbol").last()
    return ((last["Close"]/first["Close"]) - 1).groupby(last["Sector"].fillna("Unknown")).mean().sort_values(ascending=False)

def corr_matrix(df, limit=12):
    picks = df["Symbol"].value_counts().head(limit).index.tolist()
    wide = df[df["Symbol"].isin(picks)].pivot_table(index="Date", columns="Symbol", values="Close").pct_change().dropna(how="all")
    return wide.corr().fillna(0.0)

def market_breadth(df):
    d = df.sort_values(["Symbol","Date"]).copy()
    d["ret"] = d.groupby("Symbol")["Close"].pct_change()
    daily = d.pivot_table(index="Date", columns="Symbol", values="ret")
    return ((daily > 0).sum(axis=1) / daily.shape[1]).rename("Breadth").reset_index()

# aggregates for KPI
yr = yearly_return_by_symbol(prices)
greens = int((yr >= 0).sum()); reds = int((yr < 0).sum())
avg_close = float(prices["Close"].mean())
avg_vol = float(prices["Volume"].dropna().mean()) if "Volume" in prices else np.nan

# ===== Landing Graph =====
st.markdown("<div class='section'>", unsafe_allow_html=True)
st.subheader("Market Pulse — Equal-Weighted Return (smoothed)")
cum = cumulative_return_series(prices)
daily_rets = cum.pivot_table(index="Date", columns="Symbol", values="ret").fillna(0)
ew_index = (1 + daily_rets.mean(axis=1)).cumprod() - 1
df_idx = ew_index.rename("EqualWeightedReturn").to_frame()
df_idx["EW_Smoothed"] = df_idx["EqualWeightedReturn"].rolling(7, min_periods=1).mean()
fig_idx = px.line(df_idx.reset_index(), x="Date", y="EW_Smoothed", labels={"EW_Smoothed":"Return"})
if show_breadth:
    br = market_breadth(prices)
    br["Breadth_Smoothed"] = br["Breadth"].rolling(5, min_periods=1).mean()
    fig_idx.add_scatter(x=br["Date"], y=br["Breadth_Smoothed"], name="Market Breadth (Advancing %)", yaxis="y2")
    fig_idx.update_layout(yaxis2=dict(overlaying="y", side="right", title="Breadth (0-1)", range=[0,1]))
fig_idx.update_layout(height=290, margin=dict(l=8,r=8,t=6,b=6), legend_title_text="")
st.plotly_chart(fig_idx, use_container_width=True)
with st.expander("ℹ️ Show explanation"):
    st.write("Whole market movement if all stocks have equal weight. Breadth line = share of stocks that rose each day.")
st.markdown("</div>", unsafe_allow_html=True)

# ===== KPIs =====
k1, k2, k3, k4 = st.columns(4, gap="small")
k1.markdown(f"<div class='tile'><h4>Symbols</h4><div class='val'>{prices['Symbol'].nunique()}</div></div>", unsafe_allow_html=True)
k2.markdown(f"<div class='tile'><h4>Green / Red</h4><div class='val'><span style='color:#34d399;font-weight:800'>{greens}</span> / <span style='color:#f87171;font-weight:800'>{reds}</span></div></div>", unsafe_allow_html=True)
k3.markdown(f"<div class='tile'><h4>Avg Close</h4><div class='val'>{avg_close:,.2f}</div></div>", unsafe_allow_html=True)
k4.markdown(f"<div class='tile'><h4>Avg Volume</h4><div class='val'>{'—' if np.isnan(avg_vol) else f'{avg_vol:,.0f}'}</div></div>", unsafe_allow_html=True)

# ===== Companies + Daily Movers (tables only) =====
st.write("")
cols = st.columns((2.2, 1.2), gap="large")

with cols[0]:
    st.subheader("Companies — Latest Close")
    latest = prices.sort_values("Date").groupby("Symbol").tail(1)
    table = latest[["Symbol","Close","Sector"]].rename(columns={"Symbol":"Company","Close":"Market Price"})
    st.dataframe(table.sort_values("Company").reset_index(drop=True), use_container_width=True, height=360)
    with st.expander("ℹ️ Show explanation"):
        st.write("Directory of companies in the dataset with latest price and sector.")

with cols[1]:
    st.subheader("Top Daily Movers (latest day)")
    tmp = prices.sort_values(["Symbol","Date"]).copy()
    tmp["ret_d"] = tmp.groupby("Symbol")["Close"].pct_change()
    last_day = tmp.groupby("Symbol").tail(1)[["Symbol","ret_d"]].dropna()
    gainers_d = last_day.sort_values("ret_d", ascending=False).head(10).reset_index(drop=True)
    losers_d  = last_day.sort_values("ret_d", ascending=True ).head(10).reset_index(drop=True)
    c1, c2 = st.columns(2, gap="small")
    with c1:
        st.markdown("**Gainers (Today)**")
        g = gainers_d.copy(); g["Change %"] = (g["ret_d"]*100).round(2).astype(str)+"%"
        st.dataframe(g[["Symbol","Change %"]], use_container_width=True, height=150)
    with c2:
        st.markdown("**Losers (Today)**")
        l = losers_d.copy(); l["Change %"] = (l["ret_d"]*100).round(2).astype(str)+"%"
        st.dataframe(l[["Symbol","Change %"]], use_container_width=True, height=150)
    with st.expander("ℹ️ Show explanation"):
        st.write("Biggest up and down movers for the most recent day inside your selected date range.")

# ===== Winners & Losers (charts only) =====
st.markdown("<div class='section'>", unsafe_allow_html=True)
st.subheader("Top 10 Winners & Losers — Total Return in Selected Period")
yr = yearly_return_by_symbol(prices)  # recompute after filter
gainers = yr.sort_values(ascending=False).head(TOPN).rename("Return").reset_index()
losers  = yr.sort_values(ascending=True ).head(TOPN).rename("Return").reset_index()
cA, cB = st.columns(2, gap="large")
with cA:
    fig = px.bar(gainers, x="Symbol", y="Return", text="Return")
    fig.update_traces(texttemplate="%{y:.2%}")
    fig.update_layout(height=310, margin=dict(l=8,r=8,t=6,b=6))
    st.plotly_chart(fig, use_container_width=True)
    with st.expander("ℹ️ Show explanation"):
        st.write("Best performers for the whole selected period. Taller bar = bigger profit vs the start date.")
with cB:
    fig = px.bar(losers, x="Symbol", y="Return", text="Return")
    fig.update_traces(texttemplate="%{y:.2%}")
    fig.update_layout(height=310, margin=dict(l=8,r=8,t=6,b=6))
    st.plotly_chart(fig, use_container_width=True)
    with st.expander("ℹ️ Show explanation"):
        st.write("Worst performers for the same period. More negative bar = bigger loss vs the start date.")
st.markdown("</div>", unsafe_allow_html=True)

# ===== New: Risk vs Return (Scatter) =====
st.markdown("<div class='section'>", unsafe_allow_html=True)
st.subheader("Risk vs Return — Scatter (each dot = stock)")
ret_series = yearly_return_by_symbol(prices).rename("Return")
vol_series = volatility_by_symbol(prices).rename("Volatility")
rr = pd.concat([ret_series, vol_series], axis=1).dropna().reset_index().rename(columns={"index":"Symbol"})
fig_rr = px.scatter(rr, x="Volatility", y="Return", text="Symbol", hover_data=["Symbol","Volatility","Return"])
fig_rr.update_traces(textposition="top center")
fig_rr.update_layout(height=420, margin=dict(l=8,r=8,t=6,b=6))
st.plotly_chart(fig_rr, use_container_width=True)
with st.expander("ℹ️ Show explanation"):
    st.write("Each dot is a stock. Right = more volatile (riskier). Up = higher total return. "
             "Top-right is high risk/high return; bottom-left is low risk/low return.")
st.markdown("</div>", unsafe_allow_html=True)

# ===== New: Market-wide Daily Return Distribution (Histogram) =====
st.markdown("<div class='section'>", unsafe_allow_html=True)
st.subheader("Daily Return Distribution — Whole Universe (Histogram)")
cum_tmp = cumulative_return_series(prices)
daily_matrix = cum_tmp.pivot_table(index="Date", columns="Symbol", values="ret")
all_daily = daily_matrix.stack().dropna().rename("DailyReturn").reset_index(drop=True)
fig_hist = px.histogram(all_daily, x="DailyReturn", nbins=60)
fig_hist.update_layout(height=360, margin=dict(l=8,r=8,t=6,b=6))
st.plotly_chart(fig_hist, use_container_width=True)
with st.expander("ℹ️ Show explanation"):
    st.write("How big and how often daily moves happen across all stocks. A wider histogram = more frequent big jumps.")
st.markdown("</div>", unsafe_allow_html=True)

# ===== New: Sector Boxplot (Daily Returns) =====
st.markdown("<div class='section'>", unsafe_allow_html=True)
st.subheader("Sector Spread — Boxplot of Daily Returns")
daily_long = daily_matrix.reset_index().melt(id_vars="Date", var_name="Symbol", value_name="Ret").dropna()
daily_long = daily_long.merge(prices[["Symbol","Sector"]].drop_duplicates(), on="Symbol", how="left")
top_sec = daily_long["Sector"].value_counts().head(6).index.tolist()
daily_long = daily_long[daily_long["Sector"].isin(top_sec)]
fig_box = px.box(daily_long, x="Sector", y="Ret", points=False)
fig_box.update_layout(height=420, margin=dict(l=8,r=8,t=6,b=40), xaxis_tickangle=-10)
st.plotly_chart(fig_box, use_container_width=True)
with st.expander("ℹ️ Show explanation"):
    st.write("For each sector, the box shows typical daily moves; whiskers cover most days; points outside are outliers.")
st.markdown("</div>", unsafe_allow_html=True)

# ===== New: Sector Treemap (Activity vs Performance) =====
st.markdown("<div class='section'>", unsafe_allow_html=True)
st.subheader("Sector Treemap — Volume Share & Avg Return")
vol_sector = prices.groupby("Sector")["Volume"].sum(min_count=1).fillna(0).rename("TotalVolume")
sec_ret = sector_avg_return(prices).rename("AvgReturn")
treemap_df = pd.concat([vol_sector, sec_ret], axis=1).fillna(0).reset_index().rename(columns={"index":"Sector"})
fig_tree = px.treemap(treemap_df, path=["Sector"], values="TotalVolume", color="AvgReturn",
                      color_continuous_scale="RdYlGn", hover_data={"TotalVolume":":,", "AvgReturn":":.2%"})
fig_tree.update_layout(height=430, margin=dict(l=8,r=8,t=6,b=6))
st.plotly_chart(fig_tree, use_container_width=True)
with st.expander("ℹ️ Show explanation"):
    st.write("Bigger rectangles = more trading volume in the period. Greener = better average return.")
st.markdown("</div>", unsafe_allow_html=True)

# ===== New: Grouped Bar — Monthly Sector Returns (Top 5 sectors) =====
st.markdown("<div class='section'>", unsafe_allow_html=True)
st.subheader("Monthly Sector Performance — Grouped Bars (Top 5 sectors)")
p = prices.sort_values(["Symbol","Date"]).copy()
p["ret_d"] = p.groupby("Symbol")["Close"].pct_change()
p["Month"] = p["Date"].dt.to_period("M").dt.to_timestamp()
sym_mo = p.groupby(["Symbol","Sector","Month"])["ret_d"].apply(lambda s: (1+s).prod()-1).reset_index(name="MonthlyRet")
sec_mo = sym_mo.groupby(["Sector","Month"])["MonthlyRet"].mean().reset_index()
top5 = sec_mo.groupby("Sector")["MonthlyRet"].count().sort_values(ascending=False).head(5).index
sec_mo = sec_mo[sec_mo["Sector"].isin(top5)]
fig_grp = px.bar(sec_mo, x="Month", y="MonthlyRet", color="Sector", barmode="group")
fig_grp.update_layout(height=420, margin=dict(l=8,r=8,t=6,b=6), legend_title_text="")
st.plotly_chart(fig_grp, use_container_width=True)
with st.expander("ℹ️ Show explanation"):
    st.write("Each month compares sectors side-by-side. Above zero = monthly gain; below zero = monthly loss.")
st.markdown("</div>", unsafe_allow_html=True)

# ===== Volatility =====
st.markdown("<div class='section'>", unsafe_allow_html=True)
st.subheader("Risk Lens — Top 10 by Volatility")
vol = volatility_by_symbol(prices).head(10).rename("Volatility").reset_index()
fig = px.bar(vol, x="Symbol", y="Volatility", text="Volatility")
fig.update_traces(texttemplate="%{y:.2%}")
fig.update_layout(height=360, margin=dict(l=8,r=8,t=6,b=6))
st.plotly_chart(fig, use_container_width=True)
with st.expander("ℹ️ Show explanation"):
    st.write("How jumpy each stock is day-to-day. Higher bar = more ups & downs (riskier).")

# ===== Sector performance =====
st.markdown("<div class='section'>", unsafe_allow_html=True)
st.subheader("Sector Heat — Average Return by Sector")
sret = sector_avg_return(prices).rename("AvgReturn").reset_index().rename(columns={"index":"Sector"})
sret.columns=["Sector","AvgReturn"]
fig = px.bar(sret, x="Sector", y="AvgReturn", text="AvgReturn")
fig.update_traces(texttemplate="%{y:.2%}")
fig.update_layout(height=360, margin=dict(l=8,r=8,t=6,b=40), xaxis_tickangle=-12)
st.plotly_chart(fig, use_container_width=True)
with st.expander("ℹ️ Show explanation"):
    st.write("Which industries did best on average in your chosen period. Taller bar = stronger sector.")

# ===== Correlation heatmap =====
st.markdown("<div class='section'>", unsafe_allow_html=True)
st.subheader("Co-Movement Map — Correlation of Daily % Changes (Top 12)")
cm = corr_matrix(prices, limit=12)
fig = px.imshow(cm, color_continuous_scale="RdBu", zmin=-1, zmax=1, aspect="auto")
fig.update_layout(height=430, margin=dict(l=8,r=8,t=6,b=6))
st.plotly_chart(fig, use_container_width=True)
with st.expander("ℹ️ Show explanation"):
    st.write("How stocks move together. Red = same direction; Blue = opposite. Use lower correlation to diversify.")

# NiftyScope — Market Moves at a Glance

- Interactive Streamlit dashboard for NIFTY-style universes: winners/losers, daily movers, risk vs return, sector views, correlation, and more.  
- Upload your CSV and the whole app updates instantly.

## ✨ Features
- Upload-aware (CSV): `Date, Symbol (or Ticker), Close` (+ optional `Open, High, Low, Volume, Sector`)
- Market pulse (equal-weight index) with breadth overlay
- Top daily movers (tables)
- Top 10 winners/losers (bars)
- Risk vs Return (scatter), Return histogram
- Sector boxplot, Sector treemap, Monthly grouped bars
- Volatility rank, Sector performance, Correlation heatmap
- Plain-English explanations under every visual

## CSV format
- Required: Date, Symbol (or Ticker), Close
- Optional: Open, High, Low, Volume, Sector (comma or semicolon delimited).

## Deploy (Streamlit Community Cloud)

- Push this repo to GitHub.
- Go to https://share.streamlit.io
- Select this repo, branch main, file app.py.
- Deploy. Changes are auto-deployed on git push

# 🌐 Streamlit publish (super short)
- Go to **share.streamlit.io → New app**  
- Repo: `niftyscope`, Branch: `main`, Main file: `app.py` → **Deploy**.

If you want, I can also give you a one-line PowerShell to create the whole repo skeleton automatically.

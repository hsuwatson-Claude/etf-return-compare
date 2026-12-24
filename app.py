# ETF 報酬比較（線上版）：抓最新收盤 → 塞進 page.html → 整個視窗顯示。畫面和計算邏輯都在 page.html。
import json
import pathlib
import re

import streamlit as st

import data

st.set_page_config(page_title="ETF vs 0050 還原累積報酬", page_icon="📈", layout="wide")
# 把 Streamlit 自己的邊框和工具列藏起來，讓 page.html 佔滿整個視窗
st.html("""<style>
header[data-testid="stHeader"], [data-testid="stToolbar"]{display:none}
iframe[data-testid="stIFrame"], iframe[srcdoc]{position:fixed;inset:0;width:100vw!important;height:100dvh!important;border:0;z-index:10}
</style>""")


@st.cache_resource
def last_good():
    return {}


@st.cache_data(ttl=1800, show_spinner="正在抓最新收盤價…")
def load():
    """回傳（月底 CSV, 每日 CSV, 是不是最新）。抓不到就用上次成功的，再沒有就用 data/ 的備用檔。"""
    keep = last_good()
    try:
        keep["csv"] = data.fetch()
        return *keep["csv"], True
    except Exception as e:
        print("抓資料失敗，改用舊資料：", repr(e))
        return *(keep.get("csv") or data.backup()), False


monthly, daily, fresh = load()
# 網址參數（分享某個畫面用）：?p=3Y&show=0050,00735。只留英數字和逗號，避免網址夾帶程式碼
view = {k: re.sub(r"[^0-9A-Za-z,]", "", st.query_params[k])[:80] for k in ("p", "show") if k in st.query_params}
page = (pathlib.Path(__file__).parent / "page.html").read_text(encoding="utf-8")
for key, text in {"%%MONTHLY%%": monthly.strip(), "%%DAILY%%": daily.strip(),
                  "%%VIEW%%": json.dumps({**view, "fresh": fresh})}.items():
    page = page.replace(key, text)
st.iframe(page, height=800)

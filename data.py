# 這份說了算：ETF 線上版的資料怎麼抓、怎麼算還原價。
# 資料來源：FinMind 免費版 TaiwanStockPrice、TaiwanStockDividendResult（證交所日資料）
# app.py 會自動呼叫 fetch()。手動執行 python data.py = 更新 data/ 裡的備用 CSV。
#
# 要人工處理的：新的拆股要加進 SPLIT；新增 ETF 要加進 TICKERS、INC、LISTING（成立日、發行價請對公開說明書），page.html 也要加。
import pathlib
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

HERE = pathlib.Path(__file__).parent / "data"
U = "https://api.finmindtrade.com/api/v4/data"
TICKERS = ["0050", "00735", "00875", "00935", "00947", "00981A"]
SPLIT = {("0050", "2025-06-18"): 4}                      # 0050 1 拆 4
INC = {"00735": ("2018-05-29", 20.0), "00875": ("2020-03-23", 20.0),   # 成立日、發行價（公開說明書）
       "00935": ("2023-10-23", 15.0), "00947": ("2024-05-31", 15.0),
       "00981A": ("2025-05-15", 10.0)}                  # 00981A：成立日對過 MoneyDJ、money-link，發行價對過募集新聞，沒對到公開說明書
START = "2018-05-29"                                     # 0050 的比較起點 = 00735 成立日
LISTING = [("2018-06-11", "00735 上市日（比較起點）"), ("2020-03-30", "00875 上市日（比較起點）"), ("2023-11-01", "00935 上市日（比較起點）"), ("2024-06-12", "00947 上市日（比較起點）"), ("2025-05-27", "00981A 上市日（比較起點）")]


def get(ds, sid):
    r = requests.get(U, params=dict(dataset=ds, data_id=sid, start_date="2010-01-01"), timeout=20).json()
    if r.get("status") != 200:
        raise RuntimeError(f"{ds} {sid}: {r.get('msg')}")
    return pd.DataFrame(r["data"])


def series(sid, p, d):
    p = p.set_index("date").close
    dv = (d.set_index("date").stock_and_cache_dividend if len(d) else pd.Series(dtype=float)).reindex(p.index).fillna(0)
    prev = p.shift()
    for (s, day), k in SPLIT.items():
        if s == sid and day in prev.index:
            prev[day] = prev[day] / k
    r = (p + dv) / prev
    r.iloc[0] = 1
    # 沒有人盯著看，所以自己擋：一天漲跌超過 30% 多半是沒登記的拆股，寧可不更新也不要秀錯的數字
    bad = r[(r < 0.7) | (r > 1.3)]
    if len(bad):
        raise RuntimeError(f"{sid} 在 {bad.index[0]} 單日變動超過 30%，可能是新的拆股，請檢查 SPLIT")
    return pd.DataFrame({"close": p, "div": dv, "adj": r.cumprod() * p.iloc[0]})   # adj：配息再投入的還原價


def build(frames):
    """frames = {代號: series()}，回傳（月底 CSV 文字, 每日 CSV 文字）"""
    last = min(df.index[-1] for df in frames.values())   # 有的 ETF 先更新、有的還沒，就停在大家都有的那天
    monthly, daily = [], []
    for sid, df in frames.items():
        df = df[df.index <= last]
        if sid == "0050":
            monthly.append(dict(date=START, ticker=sid, close=df.close[START], div=0, adj=df.adj[START], note="00735 成立日（比較起點）", kind=""))
        else:
            d0, ipo = INC[sid]
            monthly.append(dict(date=d0, ticker=sid, close=ipo, div=0, adj=ipo, note="成立日・發行價", kind=""))
        m = df[df.index >= START].copy()
        m["ym"] = m.index.str[:7]
        for ym, g in m.groupby("ym"):
            day = g.index[-1]
            note = "最新收盤" if day == last else ""
            if sid == "0050" and ym < "2025-06":
                note = (note + " 分割前價格(1拆4)").strip()
            monthly.append(dict(date=day, ticker=sid, close=g.close.iloc[-1], div=round(g["div"].sum(), 4), adj=round(g.adj.iloc[-1], 6), note=note, kind=""))
        for day, lab in LISTING:
            if day in df.index:
                monthly.append(dict(date=day, ticker=sid, close=df.close[day], div=0, adj=round(df.adj[day], 6), note=lab, kind="listing"))
        # 每日：最新月份往前 6 個月的 1 號起（夠 6 個月期間用）
        y, mo = int(last[:4]), int(last[5:7]) - 6
        while mo < 1:
            mo += 12; y -= 1
        dd = df[df.index >= f"{y}-{mo:02d}-01"]
        daily.append(pd.DataFrame({"date": dd.index, "ticker": sid, "close": dd.close.values, "div": dd["div"].values, "adj": dd.adj.round(6).values}))
    mo_df = pd.DataFrame(monthly).sort_values(["ticker", "date"], kind="stable")
    return tuple(x.to_csv(index=False, lineterminator="\n") for x in (mo_df, pd.concat(daily)))


def fetch():
    jobs = [(ds, t) for t in TICKERS for ds in ("TaiwanStockPrice", "TaiwanStockDividendResult")]
    with ThreadPoolExecutor(6) as ex:
        got = dict(zip(jobs, ex.map(lambda j: get(*j), jobs)))
    return build({t: series(t, got["TaiwanStockPrice", t], got["TaiwanStockDividendResult", t]) for t in TICKERS})


def backup():
    return tuple((HERE / f).read_text(encoding="utf-8") for f in ("monthly_closes.csv", "daily_closes.csv"))


if __name__ == "__main__":
    for name, text in zip(("monthly_closes.csv", "daily_closes.csv"), fetch()):
        (HERE / name).write_text(text, encoding="utf-8", newline="\n")
        print(name, "最新日期", max(l.split(",")[0] for l in text.splitlines()[1:]))

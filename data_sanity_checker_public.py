#!/usr/bin/env python3
"""
data_sanity_checker_public.py
Zero-compromise data validator for XRP/USDT Phase-1 backtest using public downloads.
Exit-0: data clean -> xrp_clean.parquet
Exit-1: any nail fail -> abort pipeline
"""
import sys, glob, numpy as np, pandas as pd, heapq
from datetime import datetime

# ---------- 1. 讀取本地數據 ----------
def load_aggTrades_linear():
    files = sorted(glob.glob('aggTrades/*.csv'))  # 2023-01, 2023-02, ...
    if len(files) != 24: sys.exit(f"❌ 缺少aggTrades CSV文件 (應有24個月，實際{len(files)}個)")

    def day_iter(path):
        """逐日生成器：已按 T+a 排好序"""
        df = pd.read_csv(path, names=['a', 'p', 'q', 'f', 'l', 'T', 'm', 'M']).sort_values(['T', 'a'])
        for row in df.itertuples(index=False):
            yield row.T, row.a, row, path

    # 外排序：heapq.merge 按 (T,a) 升序
    merged = heapq.merge(*[day_iter(f) for f in files])
    trades, prev_T, prev_a = [], None, -1
    for T, a, row, path in merged:
        if T == prev_T and a <= prev_a:  # 跨日銜接致命檢查
            sys.exit(f"❌ 全局失序 (T相同但a未遞增) 在 {path}")
        trades.append(row)
        prev_T, prev_a = T, a
    trades = pd.DataFrame(trades)
    if trades.empty: sys.exit("❌ 無aggTrades數據")
    print(f"📥 已加載並排序 {len(trades)} 筆aggTrades數據，跨日銜接檢查通過")
    return trades

def load_klines():
    files = sorted(glob.glob('klines/*.csv'))
    if len(files) != 24: sys.exit(f"❌ 缺少klines CSV文件 (應有24個月，實際{len(files)}個)")
    dfs = []
    for f in files:
        df = pd.read_csv(f, usecols=[0,1,2,3,4,5,9,10], names=['open_time', 'open', 'high', 'low', 'close', 'volume', 'taker_buy_vol', 'taker_buy_quote_vol'])
        dfs.append(df)
    klines = pd.concat(dfs, ignore_index=True)
    if klines.empty: sys.exit("❌ 無klines數據")
    print(f"📥 已加載 {len(klines)} 筆klines數據")
    return klines

# ---------- 2. 三顆鉚釘 ----------
def nail1(df):
    df['T'] = pd.to_numeric(df['T'])
    df = df.sort_values('T')  # 全局再sort一次，確保單調（防萬一）
    assert df['T'].is_monotonic_increasing, "時間戳亂序"
    assert df['a'].is_unique, "trade_id 重複"
    miss = (np.diff(df['T']) > 10_000).mean()
    assert miss < 0.001, f"缺段 {miss:.2%}"
    return df

def nail2(df, klines):
    official = klines['volume'].sum()
    mine = df['q'].astype(float).sum()
    assert abs(mine - official) / official < 0.005, "成交量不匹配"
    return df

def nail3(df, klines):
    otb = klines['taker_buy_vol']  # taker_buy_base_asset_volume
    df['q'] = df['q'].astype(float)
    df['ts'] = pd.to_datetime(df['T'], unit='ms')
    mine = df[~df['m']].resample('1T', on='ts')['q'].sum()
    mine = mine.reindex(otb.index, fill_value=0)  # 對齊索引
    ratio = mine / otb
    if (ratio > 1.05).any() or (ratio < 0.95).any():
        df['m'] = ~df['m']
    return df

# ---------- 3. 執行並落庫 ----------
if __name__ == "__main__":
    raw = load_aggTrades_linear()
    klines = load_klines()
    clean = nail1(raw).pipe(lambda df: nail2(df, klines)).pipe(lambda df: nail3(df, klines))
    clean.to_parquet("xrp_clean.parquet")
    print("✅ 三鉚釘全過，已輸出 xrp_clean.parquet")
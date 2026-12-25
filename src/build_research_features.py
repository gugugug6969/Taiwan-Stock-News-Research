"""Build the selected five-group daily feature set from imported raw market tables."""
from __future__ import annotations
import argparse
import math
from datetime import datetime, timezone
from pathlib import Path
from research_db import connect

VERSION = "market-features-v2-adjusted-price"

def mean(xs):
    return sum(xs) / len(xs) if xs else None

def stdev(xs):
    if len(xs) < 2:
        return None
    m = mean(xs)
    return math.sqrt(sum((x-m)**2 for x in xs) / len(xs))

def pct_change(now, before):
    return (now / before - 1.0) * 100.0 if before not in (None, 0) and now is not None else None

def rsi_wilder(values, period):
    out = [None] * len(values)
    if len(values) <= period:
        return out
    gains, losses = [], []
    for i in range(1, period + 1):
        d = values[i] - values[i-1]
        gains.append(max(d, 0.0)); losses.append(max(-d, 0.0))
    avg_gain, avg_loss = mean(gains), mean(losses)
    out[period] = 100.0 if avg_loss == 0 and avg_gain > 0 else (50.0 if avg_loss == 0 else 100-100/(1+avg_gain/avg_loss))
    for i in range(period+1, len(values)):
        d = values[i] - values[i-1]
        avg_gain = (avg_gain*(period-1)+max(d,0.0))/period
        avg_loss = (avg_loss*(period-1)+max(-d,0.0))/period
        out[i] = 100.0 if avg_loss == 0 and avg_gain > 0 else (50.0 if avg_loss == 0 else 100-100/(1+avg_gain/avg_loss))
    return out

def rolling(values, end, window):
    start = end-window+1
    return values[start:end+1] if start >= 0 else []

def build(conn, symbol="006208"):
    etf = conn.execute("SELECT trade_date,close,adjusted_close,volume FROM etf_daily_prices WHERE symbol=? ORDER BY trade_date",(symbol,)).fetchall()
    # Never mix raw and adjusted prices in one indicator series.
    missing_adjusted = [r["trade_date"] for r in etf if r["adjusted_close"] is None]
    if missing_adjusted:
        raise RuntimeError(
            f"Adjusted close (還原收盤價) is missing on {len(missing_adjusted)} rows; "
            "refusing to calculate technical indicators from a mixed/unadjusted series. "
            "Import a complete 006208 adjusted-price history first."
        )
    vix = {r["trade_date"]: float(r["close_value"]) for r in conn.execute(
        "SELECT trade_date,close_value FROM market_index_daily WHERE index_code='TAIWAN_VIX'")}
    taiex_rows = conn.execute("SELECT trade_date,close FROM taiex_daily ORDER BY trade_date").fetchall()
    taiex = {r["trade_date"]: float(r["close"]) for r in taiex_rows}
    ms = {r["trade_date"]: r for r in conn.execute(
        "SELECT trade_date,margin_balance,margin_change,short_balance,short_change FROM etf_margin_short_daily WHERE symbol=?",(symbol,))}
    if not etf:
        raise RuntimeError("No 006208 rows in etf_daily_prices.")
    dates = [r["trade_date"] for r in etf]
    closes = [float(r["adjusted_close"]) for r in etf]
    volumes = [float(r["volume"]) for r in etf]
    rsi6, rsi14 = rsi_wilder(closes,6), rsi_wilder(closes,14)
    vix_dates = sorted(vix)
    vix_values = [vix[d] for d in vix_dates]
    vix_pos = {d:i for i,d in enumerate(vix_dates)}
    taiex_dates = sorted(taiex)
    taiex_values = [taiex[d] for d in taiex_dates]
    taiex_pos = {d:i for i,d in enumerate(taiex_dates)}
    now = datetime.now(timezone.utc).isoformat()
    output=[]
    for i, date in enumerate(dates):
        # VIX level, trailing 252-observation empirical percentile, and 5-session change.
        vi = vix_pos.get(date)
        v = vix.get(date)
        vp = None
        vc5 = None
        if vi is not None:
            vw = rolling(vix_values, vi, 252)
            if len(vw) == 252:
                vp = sum(x <= v for x in vw) / 252 * 100.0
            if vi >= 5:
                vc5 = pct_change(vix_values[vi], vix_values[vi-5])
        # 006208 技術指標使用還原收盤價（Adjusted Close），避免除權息造成價格跳空。\n        # Bollinger(20,2), population standard deviation.
        w20 = rolling(closes, i, 20)
        bb_pctb = bb_bw = None
        if len(w20) == 20:
            mid, sd = mean(w20), stdev(w20)
            upper, lower = mid+2*sd, mid-2*sd
            bb_pctb = (closes[i]-lower)/(upper-lower) if upper != lower else None
            bb_bw = (upper-lower)/mid if mid else None
        # Financing and short balance percentage changes; net daily change is financing change less short change.
        m = ms.get(date)
        margin_pct = short_pct = net_change = None
        if m:
            if m["margin_balance"] is not None and i > 0:
                prev = ms.get(dates[i-1])
                if prev and prev["margin_balance"] not in (None,0):
                    margin_pct = pct_change(float(m["margin_balance"]),float(prev["margin_balance"]))
            if m["short_balance"] is not None and i > 0:
                prev = ms.get(dates[i-1])
                if prev and prev["short_balance"] not in (None,0):
                    short_pct = pct_change(float(m["short_balance"]),float(prev["short_balance"]))
            if m["margin_change"] is not None and m["short_change"] is not None:
                net_change = float(m["margin_change"])-float(m["short_change"])
        # TAIEX return and 20-session volatility of daily returns.
        ti = taiex_pos.get(date)
        tr5 = tr20 = tv20 = None
        if ti is not None:
            if ti >= 5: tr5 = pct_change(taiex_values[ti],taiex_values[ti-5])
            if ti >= 20: tr20 = pct_change(taiex_values[ti],taiex_values[ti-20])
            if ti >= 20:
                rets=[(taiex_values[j]/taiex_values[j-1]-1)*100 for j in range(ti-19,ti+1) if taiex_values[j-1] != 0]
                if len(rets)==20: tv20=stdev(rets)
        # Volume ratios compare recent average activity with longer baseline averages.
        w5, w20, w60 = rolling(volumes,i,5),rolling(volumes,i,20),rolling(volumes,i,60)
        vr5 = mean(w5)/mean(w20) if len(w5)==5 and len(w20)==20 and mean(w20) else None
        vr20 = mean(w20)/mean(w60) if len(w20)==20 and len(w60)==60 and mean(w60) else None
        vchg5 = pct_change(volumes[i],volumes[i-5]) if i>=5 else None
        output.append((date,v,vp,vc5,rsi6[i],rsi14[i],bb_pctb,bb_bw,
            margin_pct,short_pct,net_change,tr5,tr20,tv20,vr5,vr20,vchg5,VERSION,now))
    conn.executemany("""INSERT INTO research_features_daily
    (trade_date,vix_close,vix_percentile_252,vix_change_5d_pct,etf_rsi_6,etf_rsi_14,
     etf_bb_percent_b,etf_bb_bandwidth,margin_balance_change_pct,short_balance_change_pct,
     margin_short_net_change,taiex_return_5d_pct,taiex_return_20d_pct,taiex_volatility_20d,
     etf_volume_ratio_5d,etf_volume_ratio_20d,etf_volume_change_5d_pct,feature_version,calculated_at_utc)
    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    ON CONFLICT(trade_date) DO UPDATE SET
     vix_close=excluded.vix_close,vix_percentile_252=excluded.vix_percentile_252,
     vix_change_5d_pct=excluded.vix_change_5d_pct,etf_rsi_6=excluded.etf_rsi_6,
     etf_rsi_14=excluded.etf_rsi_14,etf_bb_percent_b=excluded.etf_bb_percent_b,
     etf_bb_bandwidth=excluded.etf_bb_bandwidth,margin_balance_change_pct=excluded.margin_balance_change_pct,
     short_balance_change_pct=excluded.short_balance_change_pct,margin_short_net_change=excluded.margin_short_net_change,
     taiex_return_5d_pct=excluded.taiex_return_5d_pct,taiex_return_20d_pct=excluded.taiex_return_20d_pct,
     taiex_volatility_20d=excluded.taiex_volatility_20d,etf_volume_ratio_5d=excluded.etf_volume_ratio_5d,
     etf_volume_ratio_20d=excluded.etf_volume_ratio_20d,etf_volume_change_5d_pct=excluded.etf_volume_change_5d_pct,
     feature_version=excluded.feature_version,calculated_at_utc=excluded.calculated_at_utc""",output)
    conn.commit()
    return len(output)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--db",type=Path,default=None)
    ap.add_argument("--symbol",default="006208")
    args=ap.parse_args()
    conn=connect(args.db) if args.db else connect()
    try:
        count=build(conn,args.symbol)
        print(f"Built {count} daily feature rows for {args.symbol} ({VERSION}).")
    finally:
        conn.close()

if __name__=="__main__":
    main()

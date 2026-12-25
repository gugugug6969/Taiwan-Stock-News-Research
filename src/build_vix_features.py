"""Calculate point-in-time-safe technical features for daily market indices."""
from __future__ import annotations
import argparse, math, sqlite3
from pathlib import Path
from research_db import connect

CODE = "TAIWAN_VIX"

def mean(xs):
    return sum(xs)/len(xs) if xs else None

def std(xs):
    if len(xs)<2: return None
    m=mean(xs)
    return math.sqrt(sum((x-m)**2 for x in xs)/len(xs))

def rsi_wilder(values, period):
    out=[None]*len(values)
    if len(values)<=period: return out
    gains=[]; losses=[]
    for i in range(1,period+1):
        d=values[i]-values[i-1]; gains.append(max(d,0)); losses.append(max(-d,0))
    ag=mean(gains); al=mean(losses)
    out[period]=100.0 if al==0 and ag>0 else (50.0 if al==0 and ag==0 else 100-100/(1+ag/al))
    for i in range(period+1,len(values)):
        d=values[i]-values[i-1]
        ag=(ag*(period-1)+max(d,0))/period
        al=(al*(period-1)+max(-d,0))/period
        out[i]=100.0 if al==0 and ag>0 else (50.0 if al==0 and ag==0 else 100-100/(1+ag/al))
    return out

def build_features(rows):
    vals=[r[1] for r in rows]; n=len(vals)
    r6=rsi_wilder(vals,6); r14=rsi_wilder(vals,14)
    result=[]
    for i,(date,v) in enumerate(rows):
        def win(p): return vals[max(0,i-p+1):i+1] if i+1>=p else []
        w20=win(20); w60=win(60); w252=win(252)
        m20=mean(w20) if len(w20)==20 else None
        s20=std(w20) if len(w20)==20 else None
        upper=m20+2*s20 if m20 is not None else None
        lower=m20-2*s20 if m20 is not None else None
        pctb=(v-lower)/(upper-lower) if upper is not None and upper!=lower else None
        bw=(upper-lower)/m20 if upper is not None and m20 not in (None,0) else None
        z20=(v-m20)/s20 if s20 not in (None,0) else None
        m60=mean(w60) if len(w60)==60 else None
        s60=std(w60) if len(w60)==60 else None
        z60=(v-m60)/s60 if s60 not in (None,0) else None
        pct=(sum(x<=v for x in w252)/len(w252)*100) if len(w252)==252 else None
        def chg(p):
            return (v/vals[i-p]-1)*100 if i>=p and vals[i-p]!=0 else None
        result.append((date,r6[i],r14[i],
            mean(win(5)) if len(win(5))==5 else None,m20,m60,
            m20,upper,lower,pctb,bw,chg(1),chg(5),chg(20),z20,z60,pct))
    return result

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--db",type=Path,default=None)
    args=ap.parse_args()
    conn=connect(args.db) if args.db else connect()
    try:
        rows=[(r["trade_date"],float(r["close_value"])) for r in conn.execute(
            "SELECT trade_date,close_value FROM market_index_daily WHERE index_code=? ORDER BY trade_date",(CODE,))]
        if not rows: raise SystemExit("No TAIWAN_VIX rows found; import the CSV first.")
        features=build_features(rows)
        conn.executemany("""INSERT INTO market_index_features
        (index_code,trade_date,rsi_6,rsi_14,sma_5,sma_20,sma_60,bb20_middle,bb20_upper,
         bb20_lower,bb20_percent_b,bb20_bandwidth,change_1d,change_5d,change_20d,zscore_20,zscore_60,percentile_252)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(index_code,trade_date) DO UPDATE SET
        rsi_6=excluded.rsi_6,rsi_14=excluded.rsi_14,sma_5=excluded.sma_5,
        sma_20=excluded.sma_20,sma_60=excluded.sma_60,bb20_middle=excluded.bb20_middle,
        bb20_upper=excluded.bb20_upper,bb20_lower=excluded.bb20_lower,
        bb20_percent_b=excluded.bb20_percent_b,bb20_bandwidth=excluded.bb20_bandwidth,
        change_1d=excluded.change_1d,change_5d=excluded.change_5d,change_20d=excluded.change_20d,
        zscore_20=excluded.zscore_20,zscore_60=excluded.zscore_60,percentile_252=excluded.percentile_252""",
        [(CODE,*r) for r in features])
        conn.commit()
        print(f"Calculated {len(features)} rows for {CODE}; warm-up NULLs are intentional.")
    finally: conn.close()

if __name__=="__main__": main()

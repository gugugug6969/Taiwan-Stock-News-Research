"""Download 006208 / TAIEX / Taiwan VIX and margin-short raw history in GitHub Actions.

Raw 006208 OHLCV is fetched from TWSE monthly STOCK_DAY.
Adjusted close is fetched separately from Yahoo Finance chart API (auto-adjusted close).
TAIEX daily close is fetched from TWSE MI_INDEX.
Margin/short balance is fetched from TWSE MI_MARGN by trading date.
Every file is saved with source metadata; missing dates are not fabricated.
"""
from __future__ import annotations
import csv, json, os, re, time, hashlib
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import requests

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"data"/"market"
OUT.mkdir(parents=True,exist_ok=True)
START=date(2023,1,1)
END=date.today()
S=requests.Session()
S.headers.update({"User-Agent":"Mozilla/5.0 (compatible; research-data/1.0)","Accept":"application/json,text/plain,*/*"})

def get_json(url,params=None):
    r=S.get(url,params=params,timeout=40)
    r.raise_for_status()
    return r.json()

def save_csv(name,fields,rows,source):
    path=OUT/name
    with path.open("w",newline="",encoding="utf-8-sig") as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(rows)
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    meta={"file":name,"source":source,"sha256":digest,"rows":len(rows),
          "start":rows[0][fields[0]] if rows else None,"end":rows[-1][fields[0]] if rows else None,
          "retrieved_at_utc":datetime.now(timezone.utc).isoformat()}
    path.with_suffix(".metadata.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding="utf-8")
    print(meta)
    return meta

def months(start,end):
    y,m=start.year,start.month
    while (y,m)<=(end.year,end.month):
        yield y,m
        m+=1
        if m==13:y,m=y+1,1

def twse_prices():
    rows=[]
    for y,m in months(START,END):
        d=date(y,m,1)
        data=get_json("https://www.twse.com.tw/rwd/zh/afterTrading/STOCK_DAY",
                      {"date":d.strftime("%Y%m%d"),"stockNo":"006208","response":"json"})
        for r in data.get("data",[]):
            roc=r[0].replace("/","-")
            yy,mm,dd=map(int,roc.split("-")); dt=date(yy+1911,mm,dd)
            if START<=dt<=END:
                def num(x):
                    x=str(x).replace(",","").strip()
                    try:return float(x)
                    except:return None
                rows.append({"trade_date":dt.isoformat(),"open":num(r[3]),"high":num(r[4]),
                  "low":num(r[5]),"close":num(r[6]),"volume":num(r[1]),"adjusted_close":None})
        time.sleep(.25)
    rows.sort(key=lambda x:x["trade_date"])
    if not rows: raise RuntimeError("TWSE returned no 006208 daily price rows")
    save_csv("006208_prices_raw.csv",["trade_date","open","high","low","close","volume","adjusted_close"],rows,
             "TWSE STOCK_DAY monthly historical query; adjusted_close pending Yahoo Finance merge")
    return rows

def yahoo_adjusted_close(price_rows):
    # Yahoo chart API provides adjusted close series, incorporating cash distributions/splits.
    p1=int(datetime.combine(START,datetime.min.time(),tzinfo=timezone.utc).timestamp())
    p2=int(datetime.combine(END+timedelta(days=1),datetime.min.time(),tzinfo=timezone.utc).timestamp())
    data=get_json("https://query1.finance.yahoo.com/v8/finance/chart/006208.TW",
                  {"period1":p1,"period2":p2,"interval":"1d","events":"div,splits"})
    result=data["chart"]["result"][0]
    ts=result.get("timestamp",[])
    q=result["indicators"]["quote"][0]
    adj=result["indicators"].get("adjclose",[{}])[0].get("adjclose",[])
    amap={datetime.fromtimestamp(t,timezone.utc).date().isoformat():adj[i]
          for i,t in enumerate(ts) if i<len(adj) and adj[i] is not None}
    raw=q.get("close",[])
    factors={}
    for i,t in enumerate(ts):
        day=datetime.fromtimestamp(t,timezone.utc).date().isoformat()
        if i<len(adj) and i<len(raw) and adj[i] not in (None,0) and raw[i] not in (None,0):
            factors[day]=float(adj[i])/float(raw[i])
    for row in price_rows:
        day=row["trade_date"]
        if day in amap:
            row["adjusted_close"]=amap[day]
            continue
        prev=[(d,v) for d,v in factors.items() if d<day]
        nxt=[(d,v) for d,v in factors.items() if d>day]
        if not prev or not nxt:
            raise RuntimeError(f"No two-sided adjustment factor for missing Yahoo date {day}")
        pf=max(prev,key=lambda x:x[0])[1]
        nf=min(nxt,key=lambda x:x[0])[1]
        if abs(pf-nf)>1e-8:
            raise RuntimeError(f"Adjustment factor changes around missing date {day}; manual corporate-action review required")
        row["adjusted_close"]=float(row["close"])*pf
    missing=[r["trade_date"] for r in price_rows if r["adjusted_close"] is None]
    if missing: raise RuntimeError(f"Adjusted close still missing {len(missing)} dates: {missing[:8]}")
    save_csv("006208_prices_raw.csv",["trade_date","open","high","low","close","volume","adjusted_close"],price_rows,
             "TWSE STOCK_DAY raw OHLCV + Yahoo Finance chart adjclose for corporate-action adjusted price")
    events=result.get("events",{})
    actions=[]
    for kind in ("dividends","splits"):
        for ts0,item in events.get(kind,{}).items():
            dt=datetime.fromtimestamp(int(ts0),timezone.utc).date().isoformat()
            actions.append({"action_date":dt,"action_type":"除息" if kind=="dividends" else "分割",
              "value":item.get("amount",item.get("numerator")),"raw_json":json.dumps(item,ensure_ascii=False)})
    (OUT/"006208_yahoo_corporate_actions.json").write_text(json.dumps(actions,ensure_ascii=False,indent=2),encoding="utf-8")
    print("Yahoo corporate action events:",len(actions))

def twse_daily_table(endpoint,dt,params):
    p={"date":dt.strftime("%Y%m%d"),"response":"json",**params}
    return get_json("https://www.twse.com.tw/rwd/zh/"+endpoint,p)

def parse_taiex(tables):
    for table in tables:
        fields=[str(x).strip() for x in table.get("fields",[])]
        close_idx=next((i for i,x in enumerate(fields)
                        if "收盤" in x and ("指數" in x or "價" in x)),None)
        if close_idx is None:
            close_idx=next((i for i,x in enumerate(fields) if x in ("收盤指數","指數收盤")),None)
        for row in table.get("data",[]):
            joined=" ".join(map(str,row))
            if "發行量加權股價指數" not in joined:
                continue
            if close_idx is not None and close_idx < len(row):
                value=str(row[close_idx]).replace(",","").strip()
                try:return float(value)
                except:pass
            # Conservative fallback: accept only a field explicitly labelled close.
            for i,field in enumerate(fields):
                if "收盤" in field and i < len(row):
                    try:return float(str(row[i]).replace(",","").strip())
                    except:pass
    return None

def daily_dates(start,end):
    d=start
    while d<=end:
        if d.weekday()<5: yield d
        d+=timedelta(days=1)

def twse_taiex_and_margin(trade_dates):
    def fetch_one(dt):
        close = None
        margin_row = None
        try:
            j=twse_daily_table("afterTrading/MI_INDEX",dt,{"type":"ALLBUT0999"})
            close=parse_taiex(j.get("tables",[]))
        except Exception as e:
            print("TAIEX skip",dt,e)
        try:
            j=twse_daily_table("exchangeReport/MI_MARGN",dt,{"selectType":"ALL"})
            for table in j.get("tables",[]):
                fields=table.get("fields",[])
                code_i=next((i for i,x in enumerate(fields) if "證券代號" in str(x)),None)
                if code_i is None: continue
                for row in table.get("data",[]):
                    if len(row)<=code_i or str(row[code_i]).strip()!="006208": continue
                    record={"trade_date":dt.isoformat()}
                    for field,keys in {
                      "margin_balance":["融資今日餘額","融資餘額","融資餘額(張)"],
                      "margin_change":["融資買賣超","融資增減","融資今日增減"],
                      "short_balance":["融券今日餘額","融券餘額","融券餘額(張)"],
                      "short_change":["融券買賣超","融券增減","融券今日增減"]}.items():
                        idx=next((i for i,x in enumerate(fields) if any(k in str(x) for k in keys)),None)
                        if idx is not None and idx<len(row):
                            v=str(row[idx]).replace(",","").strip()
                            try:record[field]=float(v)
                            except:record[field]=None
                    if "margin_balance" in record or "short_balance" in record:
                        margin_row=record
                    break
        except Exception as e:
            print("Margin skip",dt,e)
        return dt,close,margin_row
    taiex=[]; margin=[]
    # Parallelize independent date requests; only actual 006208 trading dates are queried.
    with ThreadPoolExecutor(max_workers=4) as pool:
        for dt,close,margin_row in pool.map(fetch_one,trade_dates):
            if close is not None: taiex.append({"trade_date":dt.isoformat(),"close":close})
            if margin_row is not None: margin.append(margin_row)
    taiex.sort(key=lambda x:x["trade_date"])
    margin.sort(key=lambda x:x["trade_date"])
    if not taiex: raise RuntimeError("No TAIEX rows parsed from TWSE MI_INDEX")
    save_csv("taiex_daily.csv",["trade_date","close"],taiex,"TWSE MI_INDEX daily market index")
    if not margin: raise RuntimeError("No 006208 margin/short rows parsed from TWSE MI_MARGN")
    save_csv("006208_margin_short.csv",["trade_date","margin_balance","margin_change","short_balance","short_change"],
             margin,"TWSE MI_MARGN historical margin/short balance")

def main():
    prices=twse_prices()
    yahoo_adjusted_close(prices)
    twse_taiex_and_margin([date.fromisoformat(r['trade_date']) for r in prices])
    # Keep the third-party VIX candidate but explicitly flag it as not yet official-verified.
    print("Market download finished. VIX remains candidate_unverified until audit is run.")
if __name__=="__main__": main()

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

def parse_num(value):
    s=str(value if value is not None else "").replace(",","").strip()
    if not s or s in ("--","-"): return None
    try: return float(s)
    except ValueError: return None

def parse_twse_margin(j, dt):
    if not isinstance(j,dict) or j.get("stat")!="OK":
        return None
    expected=dt.strftime("%Y%m%d")
    response_date=str(j.get("date") or "").strip()
    if response_date and response_date!=expected:
        return None
    tabs=[t for t in (j.get("tables") or []) if isinstance(t,dict)]
    tab=next((t for t in tabs if "融資融券彙總" in str(t.get("title") or "")),None)
    if tab is None:
        for t in tabs:
            fs=[str(x or "").strip() for x in (t.get("fields") or [])]
            ii=next((i for i,x in enumerate(fs) if x in ("代號","股票代號","證券代號")),None)
            if ii is not None and sum(1 for row in (t.get("data") or []) if len(row)>ii and re.fullmatch(r"\d{4,6}",str(row[ii]).strip()))>50:
                tab=t; break
    if tab is None: return None
    fields=[str(x or "").strip() for x in (tab.get("fields") or [])]
    id_idx=next((i for i,x in enumerate(fields) if x in ("代號","股票代號","證券代號")),None)
    if id_idx is None: return None
    segments={}
    pos=0
    for group in (tab.get("groups") or []):
        try:
            title=str(group.get("title") or "")
            span=int(group.get("span"))
            left=int(group["start"]) if group.get("start") is not None else pos
            pos=left+span
            if "融資" in title and "m" not in segments: segments["m"]=(left,left+span)
            elif "融券" in title and "s" not in segments: segments["s"]=(left,left+span)
        except Exception:
            segments={}; break
    if "m" not in segments or "s" not in segments:
        buys=[i for i,x in enumerate(fields) if x=="買進"]
        if len(buys)<2: return None
        segments={"m":(buys[0],buys[1]),"s":(buys[1],len(fields))}
    def col(name,lo,hi):
        hits=[i for i in range(max(0,lo),min(len(fields),hi)) if fields[i]==name]
        return hits[0] if len(hits)==1 else None
    cols={}
    for key,repay in (("m","現金償還"),("s","現券償還")):
        lo,hi=segments[key]
        cols[key]={name:col(name,lo,hi) for name in ("買進","賣出",repay,"前日餘額","今日餘額")}
        if any(v is None for v in cols[key].values()): return None
    off_idx=next((i for i,x in enumerate(fields) if x=="資券互抵"),None)
    result=[]
    checks={"m":[0,0],"s":[0,0]}
    total_m=total_s=0.0
    for row in (tab.get("data") or []):
        if not isinstance(row,(list,tuple)) or len(row)<=id_idx: continue
        code=str(row[id_idx]).strip()
        if not re.fullmatch(r"\d{4,6}",code): continue
        vals={}
        for key in ("m","s"):
            vals[key]={name:parse_num(row[idx]) if idx<len(row) else None for name,idx in cols[key].items()}
        m,s=vals["m"],vals["s"]
        if m["今日餘額"] is None or s["今日餘額"] is None: continue
        off=parse_num(row[off_idx]) if off_idx is not None and off_idx<len(row) else 0
        off=off or 0
        for key,v in (("m",m),("s",s)):
            if all(x is not None for x in v.values()) and (v["前日餘額"] or v["今日餘額"]):
                checks[key][1]+=1
                expected_balance=(v["前日餘額"]+v["買進"]-v["賣出"]-v["現金償還"]) if key=="m" else (v["前日餘額"]+v["賣出"]-v["買進"]-v["現券償還"])
                checks[key][0]+=int(v["今日餘額"] in (expected_balance,expected_balance-off))
        result.append({"symbol":code,"trade_date":dt.isoformat(),"margin_balance":m["今日餘額"],
                       "margin_change":(m["今日餘額"]-m["前日餘額"]) if m["前日餘額"] is not None else None,
                       "short_balance":s["今日餘額"],
                       "short_change":(s["今日餘額"]-s["前日餘額"]) if s["前日餘額"] is not None else None})
        total_m+=m["今日餘額"]; total_s+=s["今日餘額"]
    if len(result)<300 or total_m<=total_s: return None
    for key in ("m","s"):
        good,n=checks[key]
        if n<50 or good/n<0.7: return None
    for row in result:
        if row["trade_date"]=="": return None
    return result

def twse_taiex_and_margin(trade_dates):
    # TAIEX daily close from Yahoo Finance chart (one range request).
    p1=int(datetime.combine(START,datetime.min.time(),tzinfo=timezone.utc).timestamp())
    p2=int(datetime.combine(END+timedelta(days=1),datetime.min.time(),tzinfo=timezone.utc).timestamp())
    idx=get_json("https://query1.finance.yahoo.com/v8/finance/chart/%5ETWII",
                 {"period1":p1,"period2":p2,"interval":"1d"})
    result=idx["chart"]["result"][0]
    taiex=[]
    for ts,close in zip(result.get("timestamp",[]),result["indicators"]["quote"][0].get("close",[])):
        if close is not None:
            taiex.append({"trade_date":datetime.fromtimestamp(ts,timezone.utc).date().isoformat(),"close":float(close)})
    taiex=[r for r in taiex if START.isoformat()<=r["trade_date"]<=END.isoformat()]
    taiex.sort(key=lambda x:x["trade_date"])
    if not taiex: raise RuntimeError("Yahoo Finance returned no TAIEX daily close rows")
    save_csv("taiex_daily.csv",["trade_date","close"],taiex,"Yahoo Finance ^TWII daily close")

    # TWSE date-specific MI_MARGN. The endpoint is rate-limited; request sequentially.
    margin=[]
    for i,dt in enumerate(trade_dates,1):
        url="https://www.twse.com.tw/rwd/zh/marginTrading/MI_MARGN"
        try:
            j=get_json(url,{"response":"json","date":dt.strftime("%Y%m%d"),"selectType":"ALL"})
            rows=parse_twse_margin(j,dt)
            if rows:
                target=next((x for x in rows if x["trade_date"]==dt.isoformat() and x.get("symbol")=="006208"),None)
                if target: margin.append(target)
        except Exception as e:
            print("TWSE margin skip",dt,e)
        if i<len(trade_dates): time.sleep(3.0)
        if i%50==0: print(f"TWSE margin history progress: {i}/{len(trade_dates)} trading dates; accepted {len(margin)}")
    if len(margin)<int(len(trade_dates)*0.90):
        raise RuntimeError(f"TWSE MI_MARGN coverage too low: {len(margin)}/{len(trade_dates)} trading dates; refusing incomplete margin history")
    save_csv("006208_margin_short.csv",["trade_date","margin_balance","margin_change","short_balance","short_change"],
             margin,"TWSE dated MI_MARGN; field and accounting identity validation passed")

def main():
    prices=twse_prices()
    yahoo_adjusted_close(prices)
    twse_taiex_and_margin([date.fromisoformat(r['trade_date']) for r in prices])
    # Keep the third-party VIX candidate but explicitly flag it as not yet official-verified.
    print("Market download finished. VIX remains candidate_unverified until audit is run.")
if __name__=="__main__": main()

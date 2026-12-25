"""Audit the candidate Taiwan VIX CSV and compare it with TAIFEX index-zone response.
This script only reports differences; it never upgrades data to verified automatically.
"""
from __future__ import annotations
import argparse,csv,datetime as dt,json,urllib.request
from pathlib import Path
URL="https://www.taifex.com.tw/indes/index.aspx/GetStockDayPrices"
def official(start,end):
    body={"syid":"TAIWANVIX","flag":"MS","startDate":start.strftime("%Y/%m/%d"),"endDate":end.strftime("%Y/%m/%d")}
    req=urllib.request.Request(URL,data=json.dumps(body).encode(),headers={"Content-Type":"application/json","User-Agent":"Mozilla/5.0"})
    with urllib.request.urlopen(req,timeout=60) as r: outer=json.loads(r.read().decode())
    data=json.loads(outer["d"])
    if (data.get("startDate"),data.get("endDate"))!=(start.strftime("%Y%m%d"),end.strftime("%Y%m%d")):
        raise RuntimeError("TAIFEX echoed a different date range")
    return {dt.datetime.strptime(x["Time"],"%Y%m%d").date():round(float(x["Price"]),2) for x in data["TrendData"]}
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--csv",type=Path,default=Path("data/market/taiwan_vix_daily.csv"))
    p.add_argument("--start",default="2023-01-01");p.add_argument("--end",default="2026-12-24")
    a=p.parse_args(); start=dt.date.fromisoformat(a.start); end=dt.date.fromisoformat(a.end)
    local={}
    with a.csv.open(encoding="utf-8-sig",newline="") as f:
        for x in csv.DictReader(f):
            d=dt.date.fromisoformat(x["trade_date"])
            if start<=d<=end: local[d]=round(float(x["close_value"]),2)
    remote=official(start,end)
    same=sorted(set(local)&set(remote)); diffs=[(d,local[d],remote[d]) for d in same if local[d]!=remote[d]]
    missing_official=sorted(set(local)-set(remote)); missing_local=sorted(set(remote)-set(local))
    print(f"local={len(local)} official={len(remote)} overlap={len(same)} exact_match={len(same)-len(diffs)}")
    print(f"local_only={len(missing_official)} official_only={len(missing_local)} differences={len(diffs)}")
    for d,x,y in diffs[:100]: print(f"DIFF {d}: community={x} official_index_zone={y}")
    for d in missing_official[:100]: print(f"LOCAL_ONLY {d}: {local[d]}")
    for d in missing_local[:100]: print(f"OFFICIAL_ONLY {d}: {remote[d]}")
    ordered=sorted(remote.items())
    repeats=[(ordered[i][0],ordered[i-1][0],ordered[i][1]) for i in range(1,len(ordered)) if ordered[i][1]==ordered[i-1][1]]
    print(f"official consecutive repeated values={len(repeats)} (requires manual cross-check; not automatically errors)")
    print("IMPORTANT: index-zone endpoint can repeat stale values. This report does not certify the series.")
if __name__=="__main__":main()

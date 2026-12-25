from __future__ import annotations
import hashlib, json, re, sys, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from src.research_db import connect, add_source, add_news, utc_now

ROOT=Path(__file__).resolve().parents[1]
CONFIG=ROOT/"config"/"news_sources.json"
RAW=ROOT/"raw"/"rss"
OUT=ROOT/"data"/"records"

def text_of(node, names):
    for name in names:
        found=node.find(name)
        if found is not None and found.text:
            return found.text.strip()
    return ""

def parse_datetime(value, zone):
    if not value: return None, "unknown"
    try:
        dt=parsedate_to_datetime(value)
        if dt.tzinfo is None: dt=dt.replace(tzinfo=ZoneInfo(zone))
        return dt.astimezone(timezone.utc), "verified"
    except Exception:
        try:
            dt=datetime.fromisoformat(value.replace("Z","+00:00"))
            if dt.tzinfo is None: dt=dt.replace(tzinfo=ZoneInfo(zone))
            return dt.astimezone(timezone.utc), "verified"
        except Exception:
            return None, "unknown"

def parse_feed(payload):
    root=ET.fromstring(payload)
    items=root.findall(".//item")
    if items: return [(text_of(x,["title"]),text_of(x,["link"]),text_of(x,["description"]),text_of(x,["pubDate"])) for x in items]
    ns={"atom":"http://www.w3.org/2005/Atom"}
    entries=root.findall(".//atom:entry",ns)
    result=[]
    for x in entries:
        link=x.find("atom:link",ns)
        result.append((text_of(x,["{http://www.w3.org/2005/Atom}title"]),
          link.attrib.get("href","") if link is not None else "",
          text_of(x,["{http://www.w3.org/2005/Atom}summary"]),
          text_of(x,["{http://www.w3.org/2005/Atom}published","{http://www.w3.org/2005/Atom}updated"])))
    return result

def main():
    cfg=json.loads(CONFIG.read_text(encoding="utf-8"))
    now=datetime.now(timezone.utc)
    run_id=hashlib.sha256(now.isoformat().encode()).hexdigest()[:24]
    conn=connect()
    conn.execute("INSERT INTO collection_runs(run_id,run_type,started_at_utc,status,notes) VALUES(?,?,?,?,?)",
                 (run_id,"daily_incremental",now.isoformat(),"running","Fixed RSS feeds; records require separate eligibility review"))
    OUT.mkdir(parents=True,exist_ok=True)
    total=0
    for source in cfg["sources"]:
        sid=source["source_id"]
        add_source(conn,sid,source["source_name"],source["market_track"],"rss",source["url"],
                   "RSS published timestamp; timezone assumed only if feed timestamp is naive",
                   "Candidate discovery source; RSS history is not complete archive")
        attempted=utc_now()
        try:
            req=urllib.request.Request(source["url"],headers={"User-Agent":"TaiwanStockNewsResearch/1.0 (academic research; contact: repository issues)"})
            with urllib.request.urlopen(req,timeout=30) as response:
                payload=response.read()
            digest=hashlib.sha256(payload).hexdigest()
            day=now.strftime("%Y%m%d")
            folder=RAW/day
            folder.mkdir(parents=True,exist_ok=True)
            (folder/(sid+".xml")).write_bytes(payload)
            parsed=parse_feed(payload)
            saved=[]
            for title,url,summary,pub in parsed:
                if not title or not url: continue
                dt,quality=parse_datetime(pub,source["publisher_timezone"])
                published_utc=dt.isoformat() if dt else None
                published_taipei=dt.astimezone(ZoneInfo("Asia/Taipei")).isoformat() if dt else None
                item={"source_id":sid,"market_track":source["market_track"],"title":title,
                      "summary":re.sub("<[^>]+>"," ",summary)[:4000],"article_url":url,
                      "source_published_raw":pub or None,"published_at_source":pub or None,
                      "published_at_utc":published_utc,"published_at_taipei":published_taipei,
                      "available_at_utc":None,"collected_at_utc":utc_now(),"collection_run_id":run_id,
                      "raw_response_path":str((folder/(sid+".xml")).relative_to(ROOT)),
                      "raw_response_sha256":digest,"adapter_version":"rss-1.0",
                      "eligibility_status":"pending","eligibility_reason":"Awaiting strict Taiwan trading-window and research-scope review",
                      "timestamp_quality":quality}
                rid=add_news(conn,item)
                saved.append({"record_id":rid,**item})
            total+=len(saved)
            with (OUT/(day+".jsonl")).open("a",encoding="utf-8") as f:
                for row in saved: f.write(json.dumps(row,ensure_ascii=False)+"\\n")
            conn.execute("INSERT INTO source_coverage(coverage_id,source_id,window_start_taipei,window_end_taipei,attempted_at_utc,status,records_found,response_sha256) VALUES(?,?,?,?,?,?,?,?)",
                         (hashlib.sha256((run_id+sid).encode()).hexdigest()[:24],sid,"","",attempted,"success" if saved else "zero_results",len(saved),digest))
        except Exception as exc:
            conn.execute("INSERT INTO source_coverage(coverage_id,source_id,window_start_taipei,window_end_taipei,attempted_at_utc,status,records_found,error_detail) VALUES(?,?,?,?,?,?,?,?)",
                         (hashlib.sha256((run_id+sid).encode()).hexdigest()[:24],sid,"","",attempted,"failed",0,str(exc)[:1000]))
            print(f"ERROR {sid}: {exc}",file=sys.stderr)
    conn.execute("UPDATE collection_runs SET finished_at_utc=?,status=?,notes=? WHERE run_id=?",
                 (utc_now(),"completed","RSS poll complete; records remain pending review. Candidate records: "+str(total),run_id))
    conn.commit()
    print(json.dumps({"run_id":run_id,"candidate_records":total},ensure_ascii=False))
    conn.close()

if __name__=="__main__": main()

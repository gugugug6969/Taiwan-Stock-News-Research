"""Export the SQLite feature table as a bilingual CSV for direct review."""
import csv, sqlite3
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
db=ROOT/"data"/"research.sqlite3"
out=ROOT/"data"/"market"/"research_features_daily_zh_en.csv"
conn=sqlite3.connect(db)
rows=conn.execute("SELECT * FROM research_features_daily ORDER BY trade_date").fetchall()
cols=[x[0] for x in conn.execute("SELECT * FROM research_features_daily LIMIT 0").description]
zh={
"trade_date":"交易日期 Trade Date","vix_close":"台灣VIX收盤值 TAIWAN VIX Close",
"vix_percentile_252":"VIX歷史百分位252日 VIX Percentile 252D","vix_change_5d_pct":"VIX五日變化率 VIX Change 5D %",
"etf_rsi_6":"006208相對強弱指標6日 RSI 6","etf_rsi_14":"006208相對強弱指標14日 RSI 14",
"etf_bb_percent_b":"006208布林通道位置 Bollinger %B","etf_bb_bandwidth":"006208布林通道寬度 Bollinger Bandwidth",
"margin_balance_change_pct":"融資餘額變化率 Margin Balance Change %","short_balance_change_pct":"融券餘額變化率 Short Balance Change %",
"margin_short_net_change":"融資增減減融券增減 Margin Change - Short Change",
"taiex_return_5d_pct":"加權指數五日報酬率 TAIEX Return 5D %","taiex_return_20d_pct":"加權指數二十日報酬率 TAIEX Return 20D %",
"taiex_volatility_20d":"加權指數二十日波動率 TAIEX Volatility 20D",
"etf_volume_ratio_5d":"006208五日二十日均量比 Volume Ratio 5D/20D",
"etf_volume_ratio_20d":"006208二十日六十日均量比 Volume Ratio 20D/60D",
"etf_volume_change_5d_pct":"006208成交量五日變化率 Volume Change 5D %",
"feature_version":"特徵版本 Feature Version","calculated_at_utc":"計算時間 UTC"}
with out.open("w",newline="",encoding="utf-8-sig") as f:
 w=csv.writer(f); w.writerow([zh.get(c,c) for c in cols]); w.writerows(rows)
print(f"Exported {len(rows)} feature rows -> {out}")
conn.close()

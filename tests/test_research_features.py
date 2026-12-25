import sqlite3
import unittest
from datetime import date, timedelta
from src.research_db import SCHEMA
from src.build_research_features import build

class ResearchFeatureTests(unittest.TestCase):
    def setUp(self):
        self.conn=sqlite3.connect(":memory:")
        self.conn.row_factory=sqlite3.Row
        self.conn.executescript(SCHEMA.read_text(encoding="utf-8"))
        start=date(2023,1,2)
        for i in range(300):
            d=(start+timedelta(days=i)).isoformat()
            close=50.0+i*0.05
            self.conn.execute("""INSERT INTO etf_daily_prices
                (symbol,trade_date,close,adjusted_close,volume,source_name,collected_at_utc)
                VALUES('006208',?,?,?,?,?,?)""",(d,close,close,1000000+i*1000,"test","2026-01-01T00:00:00Z"))
            self.conn.execute("""INSERT INTO taiex_daily
                (trade_date,close,source_name,collected_at_utc) VALUES(?,?,?,?)""",
                (d,15000+i*10,"test","2026-01-01T00:00:00Z"))
            self.conn.execute("""INSERT INTO market_index_daily
                (index_code,trade_date,close_value,source_name,source_url,verification_status,collected_at_utc)
                VALUES('TAIWAN_VIX',?,?,?,?,?,?)""",
                (d,20.0+(i%20)*0.2,"test","https://example.invalid","candidate_unverified","2026-01-01T00:00:00Z"))
            self.conn.execute("""INSERT INTO etf_margin_short_daily
                (symbol,trade_date,margin_balance,margin_change,short_balance,short_change,source_name,collected_at_utc)
                VALUES('006208',?,?,?,?,?,?,?)""",
                (d,100000+i*100,100,10000+i*10,10,"test","2026-01-01T00:00:00Z"))
        self.conn.commit()

    def tearDown(self):
        self.conn.close()

    def test_builds_all_feature_rows_and_expected_values(self):
        count=build(self.conn)
        self.assertEqual(count,300)
        row=self.conn.execute("SELECT * FROM research_features_daily WHERE trade_date=(SELECT MAX(trade_date) FROM research_features_daily)").fetchone()
        self.assertIsNotNone(row["etf_rsi_14"])
        self.assertIsNotNone(row["etf_bb_percent_b"])
        self.assertIsNotNone(row["vix_percentile_252"])
        self.assertIsNotNone(row["taiex_return_20d_pct"])
        self.assertIsNotNone(row["etf_volume_ratio_20d"])
        self.assertAlmostEqual(row["margin_balance_change_pct"],(129900/129800-1)*100,places=5)

    def test_refuses_missing_adjusted_close(self):
        self.conn.execute("UPDATE etf_daily_prices SET adjusted_close=NULL WHERE trade_date=(SELECT MIN(trade_date) FROM etf_daily_prices)")
        self.conn.commit()
        with self.assertRaisesRegex(RuntimeError,"還原收盤價"):
            build(self.conn)

if __name__=="__main__":
    unittest.main()

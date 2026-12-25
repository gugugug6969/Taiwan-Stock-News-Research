import tempfile, unittest
from pathlib import Path
from src.research_db import connect, add_source, add_news, annotate_sentiment, summarize_track, utc_now

class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.conn=connect(Path(self.tmp.name)/"test.sqlite3")
        add_source(self.conn,"test_a","Test A","A","test","https://example.com")
    def tearDown(self):
        self.conn.close(); self.tmp.cleanup()
    def add_item(self, suffix):
        return add_news(self.conn,{"source_id":"test_a","market_track":"A","title":"title "+suffix,
            "article_url":"https://example.com/"+suffix,"collected_at_utc":utc_now(),
            "published_at_taipei":"2023-01-03T08:00:00+08:00","eligibility_status":"eligible"})
    def test_sentiment_and_summary(self):
        rid=self.add_item("one")
        annotate_sentiment(self.conn,rid,"中偏多","test","test","1","1","test")
        result=summarize_track(self.conn,"2023-01-03","A","2023-01-02T13:30:00+08:00","2023-01-03T09:00:00+08:00")
        self.assertEqual(result["sentiment_mean"],0.5)
        self.assertEqual(result["counts"]["中偏多"],1)
    def test_no_news_is_null_not_neutral(self):
        result=summarize_track(self.conn,"2023-01-03","B","2023-01-02T13:30:00+08:00","2023-01-03T09:00:00+08:00")
        self.assertIsNone(result["sentiment_mean"])
        self.assertIsNone(result["sentiment_sum"])
        self.assertEqual(result["summary_status"],"no_eligible_news")
    def test_reject_unknown_label(self):
        rid=self.add_item("two")
        with self.assertRaises(ValueError):
            annotate_sentiment(self.conn,rid,"沒有","x","test","1","1","x")

if __name__=="__main__": unittest.main()

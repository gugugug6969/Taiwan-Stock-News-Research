import unittest
from src.build_vix_features import build_features, rsi_wilder

class TaiwanVixFeatureTests(unittest.TestCase):
    def test_rsi_range_and_warmup(self):
        values=[float(x) for x in range(1,31)]
        r=rsi_wilder(values,6)
        self.assertIsNone(r[5])
        self.assertAlmostEqual(r[6],100.0)

    def test_feature_alignment_and_warmup(self):
        rows=[(f"2023-01-{i:02d}",float(20+i)) for i in range(1,31)]
        out=build_features(rows)
        self.assertEqual(len(out),len(rows))
        self.assertEqual(out[-1][0],rows[-1][0])
        self.assertIsNone(out[18][6])  # BB20 middle unavailable before 20 observations
        self.assertIsNotNone(out[19][6])
        self.assertIsNone(out[-1][-1]) # 252-day percentile warm-up

    def test_flat_series_rsi_is_neutral(self):
        self.assertEqual(rsi_wilder([20.0]*10,6)[6],50.0)

if __name__=="__main__":
    unittest.main()

from pathlib import Path
import unittest,json
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
class DatasetChecks(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.df=pd.read_csv(ROOT/'data/calls.csv.gz')
  cls.h=pd.read_csv(ROOT/'data/hourly.csv')
  cls.m=json.loads((ROOT/'results/metrics.json').read_text())
 def test_size_unique(self):
  self.assertGreaterEqual(len(self.df),50000)
  self.assertEqual(self.df.request_id.nunique(),len(self.df))
  self.assertGreaterEqual(self.df.accepted.sum(),50000)
 def test_aggregate(self):
  self.assertEqual(len(self.h),2160)
  self.assertEqual(self.h.attempts.sum(),len(self.df))
  self.assertEqual(self.h.accepted.sum(),self.df.accepted.sum())
 def test_no_chronological_overlap(self):
  self.assertLess(pd.Timestamp(self.m['train_end']),pd.Timestamp(self.m['validation_end']))
  self.assertLess(pd.Timestamp(self.m['validation_end']),pd.Timestamp(self.m['test_start']))
  self.assertEqual(sum(self.m[k] for k in ('train','validation','test')),len(self.h)-168)
 def test_metrics_match_artifact(self):
  self.assertEqual(self.m['rows'],len(self.df))
  self.assertLess(self.m['scores']['HistGradientBoosting']['test']['WAPE_pct'],20)
  self.assertLess(self.m['scores']['HistGradientBoosting']['test']['WAPE_pct'],self.m['scores']['Seasonal naive']['test']['WAPE_pct'])
 def test_notebook_outputs(self):
  nb=json.loads((ROOT/'notebooks/MLPay_EDA.ipynb').read_text())
  self.assertEqual(nb['nbformat'],4)
  self.assertEqual(sum('image/png' in o.get('data',{}) for c in nb['cells'] for o in c.get('outputs',[])),8)
if __name__=='__main__':unittest.main()

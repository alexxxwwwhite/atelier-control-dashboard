import importlib.util, json, sys, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from history import build

class DataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=json.loads((ROOT/'site/source-data.js').read_text().split('=',1)[1].strip().rstrip(';'))
        cls.history=json.loads((ROOT/'site/plan-history.json').read_text())
    def test_real_sources_and_rows(self):
        self.assertEqual(len(self.data['sources']),6)
        self.assertGreater(len(self.data['units']),20)
        self.assertGreater(len(self.data['financial']),100)
        for channel in ('wb','ozon'):
            self.assertTrue(any(r['row']==73 and r['channel']==channel and r['period']==self.data['asOf'][:7] for r in self.data['financial']))
    def test_empty_plan_stays_missing(self):
        h=build(self.data,[])
        wb=next(r for r in h if r['channel']=='wb' and r['period']==self.data['asOf'][:7])
        self.assertIsNone(wb['revenuePlan'])
        self.assertIsNone(wb['marginPlan'])
        kit=next(r for r in h if r['channel']=='kit')
        self.assertIsNone(kit['revenueFact'])
        self.assertIsNone(kit['marginFact'])
    def test_archive_and_direction(self):
        rows=self.history['rows']
        outer=next(r for r in rows if r['channel']=='ozon' and r['direction']=='outer' and r['period']=='2026-10')
        self.assertEqual(outer['revenuePlan'],5900000)
        self.assertEqual(outer['marginPlan'],1180000)
        current=next(r for r in rows if r['channel']=='ozon' and r['direction']=='outer' and r['period']==self.data['asOf'][:7])
        expected=sum(u['margin'] for u in self.data['units'] if u['channel']=='ozon' and u['period']==self.data['asOf'][:7] and any(p['sku']==u['sku'] and p['group']=='outer' for p in self.data['catalog']) and isinstance(u['margin'],(int,float)))
        self.assertAlmostEqual(current['marginFact'],expected)
    def test_unique_history_keys(self):
        rows=self.history['rows'];keys=[(r['period'],r['channel'],r['direction']) for r in rows]
        self.assertEqual(len(keys),len(set(keys)))
    def test_personal_data_not_packaged(self):
        forbidden={'goal','cushion','loanInitial','loanRemaining','ownFunds','borrowedFunds','personalSources'}
        self.assertFalse(forbidden.intersection(self.data))
        self.assertNotIn('owner-finance-vault',(ROOT/'site/index.html').read_text())
        self.assertNotIn('owner-link.js',(ROOT/'site/index.html').read_text())
    def test_missing_tax_is_not_zero(self):
        self.assertNotIn('(rMonthlyValue(43)??0)',(ROOT/'site/real.js').read_text())

if __name__=='__main__':unittest.main()

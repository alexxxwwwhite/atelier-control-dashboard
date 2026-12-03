import copy, json, sys, tempfile, unittest
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from sync_core import source_period,discover_unit_sheet,validate_unit,financial_columns,merge_history
from report_health import report,TITLE
import refresh

class PeriodTests(unittest.TestCase):
    def test_december_and_year_rollover(self):
        for period,date in [('2026-12','2026-12-02'),('2027-01','2027-01-02')]:
            self.assertEqual(source_period([[],[],[period,date,'Ozon','orders','',12]]),(period,date))
        self.assertEqual(discover_unit_sheet(['Юнит ВБ ноябрь','Юнит ВБ декабрь'],'wb','2026-12'),'Юнит ВБ декабрь')
        self.assertEqual(discover_unit_sheet(['Юнит Озон январь 2027'],'ozon','2027-01'),'Юнит Озон январь 2027')
    def test_missing_is_not_wrong_month(self):
        self.assertIsNone(discover_unit_sheet(['Юнит ВБ ноябрь'],'wb','2026-12'))
        with self.assertRaises(ValueError):discover_unit_sheet(['Юнит ВБ декабрь','Юнит ВБ декабрь 2026'],'wb','2026-12')
        table={'values':[[],[],[],[],[],[],[None,11],[None]*22]}
        with self.assertRaises(ValueError):validate_unit(table,'wb','2026-12')
    def test_mixed_snapshot_rejected(self):
        with self.assertRaises(ValueError):source_period([[],[],['2026-12','2026-11-30','','','',0]])
        with self.assertRaises(ValueError):source_period([[],[],['2026-12','2026-12-01','','','',0],['2026-12','2026-12-02','','','',0]])
    def test_financial_headers_support_december_and_new_year(self):
        t={'values':[['Показатели',None,None,'ИТОГО ЯНВАРЬ','WB','OZON','ИТОГО ДЕКАБРЬ','WB','OZON'],[],['ВЫРУЧКА']]}
        self.assertEqual(financial_columns(t,'2026-12'),[('2026-01',3),('2026-12',6)])
        self.assertEqual(financial_columns(t,'2027-01'),[('2027-01',3)])
    def test_history_retries_do_not_duplicate_or_relabel(self):
        old={'importedAt':'old','financial':[{'period':'2026-11','value':99}], 'units':[{'period':'2026-11','channel':'wb','sku':'1','asOf':'2026-11-29','sourceSheet':'old','margin':0}], 'catalog':[{'sku':'1'}]}
        new={'financialPeriods':['2026-12'],'financial':[{'period':'2026-12','value':10}], 'units':[{'period':'2026-12','channel':'wb','sku':'1','asOf':'2026-12-02','sourceSheet':'new','margin':None}],'unitSnapshots':[{'period':'2026-12','channel':'wb','asOf':'2026-12-02'}],'catalog':[{'sku':'1'}]}
        merged=merge_history(old,copy.deepcopy(new));merged['importedAt']='new'
        repeated=merge_history(merged,copy.deepcopy(new))
        self.assertEqual(len(repeated['units']),2)
        self.assertEqual(repeated['units'][0]['asOf'],'2026-11-29')
        self.assertEqual(repeated['units'][0]['margin'],0)
        self.assertIsNone(repeated['units'][1]['margin'])
        self.assertEqual(len(repeated['financial']),2)

class AlertTests(unittest.TestCase):
    def test_one_issue_per_outage_then_recovery(self):
        calls=[];issues=[]
        def api(method,path,payload=None):
            calls.append((method,path,payload))
            if method=='GET':return issues
            if method=='POST':issues.append({'number':1,**payload})
            return {}
        status={'status':'error','warnings':['Нет отчёта WB']}
        report(status,api);self.assertEqual(sum(c[0]=='POST' for c in calls),1)
        report(status,api);self.assertEqual(sum(c[0]=='POST' for c in calls),1)
        report({'status':'ok'},api)
        self.assertEqual(calls[-1][2]['state'],'closed')

class TransactionTests(unittest.TestCase):
    def test_partial_failure_keeps_last_success_and_archives(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);site=root/'site';archive=site/'archive';archive.mkdir(parents=True)
            previous='window.SOURCE_DATA = '+json.dumps({'importedAt':'2026-11-30T10:00:00Z','asOf':'2026-11-29'})+';'
            (site/'source-data.js').write_text(previous);(site/'plan-history.json').write_text('{"rows":[]}')
            (archive/'2026-11.json').write_text('original')
            def fail_after_partial_write():
                (site/'source-data.js').write_text('incomplete')
                (archive/'2026-11.json').write_text('bad replacement')
                (archive/'2026-12.json').write_text('incomplete')
                raise ValueError('validation failed')
            with patch.object(refresh,'ROOT',root),patch.object(refresh,'main',fail_after_partial_write):
                with self.assertRaises(ValueError):refresh.run_transaction()
            self.assertEqual((site/'source-data.js').read_text(),previous)
            self.assertEqual((archive/'2026-11.json').read_text(),'original')
            self.assertFalse((archive/'2026-12.json').exists())
            status=json.loads((site/'sync-status.json').read_text())
            self.assertEqual(status['status'],'error')
            self.assertEqual(status['lastSuccessAt'],'2026-11-30T10:00:00Z')

if __name__=='__main__':unittest.main()

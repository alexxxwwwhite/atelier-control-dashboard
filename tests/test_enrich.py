import json,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from enrich import enrich

class EnrichTests(unittest.TestCase):
    def test_dated_inventory_and_private_fields(self):
        catalog=[{'sku':'01-001-1-01','id':'01-001-1-01','name':'Комплект черный','group':'sets','segment':'lingerie'}]
        stock=[{'sku':'01-001-1-01','channel':'ozon','kind':'Итого','count':5,'variant':'','incoming':0,'asOf':'2026-12-02'}]
        raw={'current':{'values':[]},'funnel':{'values':[]},'stock':{'values':[[],[],['2026-12-02','Ozon','01-001-1-01','name','Итого','Все',5,0],['2026-12-02','Ozon','01-001-1-01','name','Склад','Москва_РФЦ',5,0],['2026-12-02','Ozon','01-001-1-01','name','Цвет/размер','S',5,0]]},'ozonInventory':{'values':[[],[],[0,99,None,None,None,'01-001-1-01','01-001-1-01-S','name',123,None,None,'Москва','Москва_РФЦ',99]]},'ozonOrders':{'values':[[],[],['private-address','private-order-id']]}}
        data={'catalog':catalog,'stock':stock,'asOf':'2026-12-02'}
        result=enrich(raw,data,{})
        self.assertEqual(len(result['clusterInventory']),1)
        self.assertEqual(result['clusterInventory'][0]['available'],5)
        self.assertEqual(result['clusterInventory'][0]['cluster'],'Москва')
        self.assertEqual(result['inventoryVariants'],[])
        self.assertFalse(result['clusterInventoryInfo']['variantReconciled'])
        self.assertEqual(result['regionalDemand'],[])
        self.assertNotIn('private-address',json.dumps(result))
        self.assertNotIn('private-order-id',json.dumps(result))
        self.assertEqual(result['catalog'][0]['model'],'01-001')
        self.assertEqual(result['catalog'][0]['color'],'Чёрный')
    def test_aggregate_funnel_snapshot_not_invented_daily_finance(self):
        headers=['as_of','platform','period_code','current_from','current_to','comparison_from','comparison_to','article','product','impressions','card_views','carts','orders','order_amount','funnel_orders','comparison_orders','comparison_card_views','comparison_carts','comparison_order_amount']
        row=['2026-12-02','WB','day','2026-12-02','2026-12-02','2026-12-01','2026-12-01','01-001-1-01','Комплект черный',None,10,1,0,0,None,2,20,3,100]
        raw={'current':{'values':[]},'funnel':{'values':[[],headers,row]},'stock':{'values':[]}}
        data={'catalog':[],'stock':[],'asOf':'2026-12-02'}
        result=enrich(raw,data,{})
        self.assertEqual(result['funnel'][0]['orders'],0)
        self.assertIsNone(result['funnel'][0]['impressions'])
        self.assertEqual(len(result['demandDaily']),2)
        self.assertNotIn('profit',result['demandDaily'][0])
        self.assertNotIn('revenue',result['demandDaily'][0])

if __name__=='__main__':unittest.main()

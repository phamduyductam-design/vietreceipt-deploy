import unittest
from src.header88.header_v88 import repair_roles

def block(i,text,x,y):
    return dict(block_id=i,page=0,text=text,polygon=[dict(x=x,y=y),dict(x=x+.25,y=y+.05)])

class TestRoles(unittest.TestCase):
    def setUp(self):
        self.blocks={b['block_id']:b for b in [
            block('a','NHÀ SÁCH HOA MAI',.2,.1),block('b','Nhân viên:',.1,.4),
            block('c','An Bình',.5,.4),block('d','23 Đường Hoa Mai, Quận 2',.1,.2)]}
        self.fields={k:dict(value_status='PRESENT',source_block_ids=[i],normalized_value=v)
            for k,i,v in [('seller_name','c','An'),('cashier_name','b','viên:'),('seller_address','d','Đường Hoa')]}
    def repair(self):
        return repair_roles({'blocks':self.blocks},{'fields':self.fields})
    def test_distinct_rows(self):
        self.repair()
        self.assertEqual(self.fields['seller_name']['source_block_ids'],['a'])
        self.assertEqual(self.fields['cashier_name']['normalized_value'],'An Bình')
        self.assertEqual(self.fields['seller_address']['normalized_value'],self.blocks['d']['text'])
    def test_no_title_or_phone_as_business(self):
        self.blocks['a']['text']='HÓA ĐƠN BÁN LẺ'
        self.blocks['d']['text']+=' ĐT 0123456789'
        self.assertNotIn('seller_address',self.repair())
        self.assertIsNone(self.fields['seller_name']['normalized_value'])
    def test_label_on_other_line(self):
        self.blocks['b']=block('b','Nhân viên:',.1,.6)
        self.assertNotIn('seller_name',self.repair())

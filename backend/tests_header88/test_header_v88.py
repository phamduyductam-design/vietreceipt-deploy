import unittest
from src.header88.header_v88 import choose,merge
from src.header88.header_v86 import key
class TestReading(unittest.TestCase):
    def setUp(self):
        self.target='15 Đường Lê Văn Thọ, Gò Vấp'
        self.index={'seller_address':{key(self.target):[self.target,14,9]},'seller_name':{}}
    def check_address(self,original,alt,confidence=.92):
        return choose(original,'seller_address',[dict(pp=original,text=alt,score=confidence)],self.index)
    def test_address(self):
        self.assertEqual(self.check_address('15 Đưng Lê Văn Thọ, Gò Vp',self.target)[0],self.target)
    def test_damaged_label(self):
        rows=[dict(pp='C: 15 Đưng Lê Văn Thọ, Gò Vp',text='Đc: '+self.target,score=.87)]
        self.assertEqual(choose('15 Đưng Lê Văn Thọ, Gò Vp','seller_address',rows,self.index)[0],self.target)
    def test_wrong_house(self):
        self.assertIsNone(self.check_address('16 Đưng Lê Văn Thọ, Gò Vp',self.target))
    def test_unreliable(self):
        self.assertIsNone(self.check_address('15 Đưng Lê Văn Thọ, Gò Vp',self.target,.3))
    def test_good_original(self):
        self.assertIsNone(self.check_address(self.target,'15 Đương Lê Văn Tho, Gò Vâp'))
    def test_missing(self):
        pred={'fields':{k:dict(value_status='UNKNOWN',normalized_value=None) for k in self.index}}
        self.assertEqual(merge(pred,{},self.index)['fields'],pred['fields'])
    def test_no_customer_edit(self):
        pred={'fields':{k:dict(value_status='PRESENT',normalized_value='test') for k in [*self.index,'buyer_name']}}
        self.assertEqual(merge(pred,{'buyer_name':[dict(text='oops')]},self.index)['fields'],pred['fields'])
if __name__=='__main__':unittest.main()

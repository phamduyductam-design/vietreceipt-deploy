import unittest
from src.header88.address_consensus import resolve
from src.header88.header_v86 import key

class AddressTests(unittest.TestCase):
    gold='Tổ 3, Khu An Hòa, TP. Vĩnh Long'
    def run_case(self,a,b,score=.95):
        return resolve(a,b,score,{key(self.gold):[self.gold,9,6]})
    def test_label(self):
        self.assertEqual(self.run_case('T6 3, Khu An Hoa, TP. Vinh Long','Tô 3, Khu An Hòa, TP. Vĩnh Long')[0],self.gold)
    def test_number_disagreement(self):
        self.assertIsNone(self.run_case(self.gold.replace('3','8'),self.gold))
    def test_contact(self):
        self.assertIsNone(self.run_case('Só 22 đường Mai ĐT 0991231234','Số 22 đường Mai ĐT 0991231234'))
    def test_low_score(self):
        self.assertIsNone(self.run_case('Sô 15 Đưng An Bình','Số 15 Đường An Bình',.5))
    def test_new_address(self):
        self.assertEqual(resolve('Sô 15 Đưng An Bình','Số 15 Đường An Bình',.97,{})[0],'Số 15 Đường An Bình')
    def test_no_accent_loss(self):
        self.assertIsNone(resolve(self.gold,self.gold,.96,{key(self.gold):['To 3, Khu An Hoa, TP. Vinh Long',9,6]}))

class ClippedTests(unittest.TestCase):
    def check(self,pp,alt,raw='Ch An Phu'):
        from src.header88.address_consensus import recover_clipped
        t='Chợ An Phú Đông Bình An'
        return recover_clipped(raw,[dict(pp=pp,text=alt,score=.93)],{key(t):[t,10,6]})
    def test_complete(self):
        self.assertEqual(self.check('Ch An Phu Dng Binh An','Chợ An Phú Đông Bnh An')[0],'Chợ An Phú Đông Bình An')
    def test_wrong_branch(self):
        self.assertIsNone(self.check('Ch An Phu Dong Binh Nam','Chợ An Phú Đông Bình Nam'))
    def test_extra_digits(self):
        self.assertIsNone(self.check('Ch An Phu Dong Binh An 22','Chợ An Phú Đông Bình An 22'))

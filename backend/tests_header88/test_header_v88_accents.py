import unittest
from src.header88.address_accents import align_address
from src.header88.header_v88 import merge

class AccentAlignment(unittest.TestCase):
    def test_unknown_street(self):
        for street in ['Lê Tấn Hòa','Hồ Ngọc Vy','Đinh Xuân Đạt','Võ Thị Hồng']:
            from src.header88.header_v86 import norm
            raw='S6 35-37 Duong '+norm(street).title()
            alt='Số 35-87 Đường '+street
            v=merge({'fields':{'seller_address':{'normalized_value':raw,'value_status':'PRESENT'},'seller_name':{}}},
                    {'seller_address':[dict(pp=raw,text=alt,score=.95)]},{'seller_address':{}})
            self.assertEqual(v['fields']['seller_address']['normalized_value'],'Số 35-37 Đường '+street)
            self.assertTrue(v['v88']['seller_address']['number_conflict'])
    def test_do_not_strip(self):
        self.assertIsNone(align_address('12 Đường Lý Thái Tổ','12 Duong Ly Thai To',.98))
    def test_keep_flat(self):
        self.assertIsNone(align_address('S6 35 Khu Đông Nam','Số 35 Khu Đông Nam',.98))
    def test_no_house_edits(self):
        self.assertEqual(align_address('22B Duong Hai Ba Trung','22D Đường Hai Bà Trưng',.95)[0],'22B Đường Hai Bà Trưng')
    def test_low_score(self):
        self.assertIsNone(align_address('35 Duong Hoa Mai','35 Đường Hoa Mai',.52))
    def test_phone(self):
        self.assertIsNone(align_address('35 Duong Hoa Mai Tel 0123456789','35 Đường Hoa Mai Tel 0123456789',.99))
    def test_conflicting_train_spellings(self):
        from src.header88.address_accents import grounded_phrases
        variants={'a':['Phố Hòa Bình',12,9],'b':['Phố Hóa Bình',7,4]}
        self.assertEqual(grounded_phrases('Hoa Binh','Hoa Binh',variants),'Hoa Binh')
    def test_keep_unseen_number(self):
        from src.header88.address_accents import grounded_phrases
        lex={'a':['12 Đường Nguyễn Huệ',16,11]}
        self.assertEqual(grounded_phrases('99 Đường Nguyen Hue','91 Đường Nguyễn Huệ',lex),'99 Đường Nguyễn Huệ')

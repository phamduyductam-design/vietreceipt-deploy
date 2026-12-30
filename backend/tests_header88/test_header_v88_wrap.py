import unittest
from src.header88.header_row_recovery import clock,continuation
from src.header88.header_v86 import key
class RowTests(unittest.TestCase):
    def test_evening(self):
        self.assertEqual(clock('Ngày 01/02/2022 (03.10 CH 03:10 CH)','2022-02-01'),'15:10')
    def test_conflict(self):
        self.assertIsNone(clock('Ngày 01/02/2022 (03.10 CH 04:10 CH)','2022-02-01'))
    def test_midnight(self):
        self.assertEqual(clock('Ngày 01/02/2022 12:10 SA','2022-02-01'),'00:10')
    def test_mismatch(self):
        self.assertIsNone(clock('Ngày 01/02/2022 12:10 SA','2022-01-02'))
    def test_wrap(self):
        t='Siêu thị Hoa Mai Hà Nội'
        lex={key(t):[t,9,6]}
        r=dict(score=.92,pp='Siu thi Hoa Mai',text='Siêu thị Hoa Mai')
        self.assertEqual(continuation(r,'Ha Noi',lex),t)
        self.assertIsNone(continuation(r,'Hotline: 0123456789',lex))
        self.assertIsNone(continuation(r,'Hải Phòng',lex))
        self.assertIsNone(continuation(r,'Hà Nội',{key(t):[t,1,1]}))

import unittest
from src.header88.header_row_recovery import address_neighbor


def block(i, text, y, x=0.2):
    return dict(block_id=i, text=text, polygon=[dict(x=x,y=y),dict(x=x+.3,y=y+.04)])


class NeighborTests(unittest.TestCase):
    def test_missing_address(self):
        fields = dict(seller_name=dict(value_status="PRESENT", source_block_ids=[1]),
                      seller_address=dict(value_status="UNKNOWN"))
        blocks = [block(1, "Cửa hàng A", .1), block(2, "25 Duong Hoa Mai", .15)]
        result = address_neighbor(blocks, fields, {}, lambda b: "25 Đường Hoa Mai")
        self.assertEqual(result[0], "25 Đường Hoa Mai")
        self.assertIsNone(address_neighbor(blocks, fields, {}, lambda b: "26 Đường Hoa Mai"))
        blocks.append(block(3, "Điện thoại", .15))
        self.assertIsNone(address_neighbor(blocks, fields, {}, lambda b: "25 Đường Hoa Mai"))

    def test_prefix_same_column_only(self):
        suffix = "P. Bình An"
        fields = dict(seller_name={}, seller_address=dict(value_status="PRESENT",
                      normalized_value=suffix, source_block_ids=[2]))
        for x in [.2, .6]:
            blocks = [block(1, "Khu 3 To 4", .1, x), block(2, suffix, .15)]
            result = address_neighbor(blocks, fields, {}, lambda b: "Khu 3 Tổ 4")
            if x == .2:
                self.assertEqual(result[0], "Khu 3 Tổ 4, P. Bình An")
            else:
                self.assertIsNone(result)

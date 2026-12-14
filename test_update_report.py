"""涨跌幅计算与异动判定的单元测试（纯函数，不碰网络）。

跑法：python -m unittest test_update_report.py -v
"""

import unittest

from update_report import compute_change_pct, is_mover


class TestChangePct(unittest.TestCase):
    def test_up(self):
        self.assertEqual(compute_change_pct(100, 103), 3.0)

    def test_down(self):
        self.assertEqual(compute_change_pct(100, 96.73), -3.27)

    def test_flat(self):
        self.assertEqual(compute_change_pct(50, 50), 0.0)

    def test_zero_prev_raises(self):
        with self.assertRaises(ValueError):
            compute_change_pct(0, 10)


class TestMover(unittest.TestCase):
    def test_at_threshold_is_mover(self):
        self.assertTrue(is_mover(3.0))
        self.assertTrue(is_mover(-3.0))

    def test_below_threshold_not_mover(self):
        self.assertFalse(is_mover(2.99))
        self.assertFalse(is_mover(-0.5))

    def test_big_move_is_mover(self):
        self.assertTrue(is_mover(12.5))


if __name__ == "__main__":
    unittest.main()

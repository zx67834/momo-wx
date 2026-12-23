import unittest

from momo_wx.observe import briefing, compact, find_text


class ObserveTest(unittest.TestCase):
    def test_splits_sidebar_title_and_links(self):
        rows = [
            {"text": "金田", "score": 0.9, "x": 80, "y": 140, "w": 40, "h": 20},
            {"text": "文件传输助手", "score": 0.9, "x": 500, "y": 40, "w": 120, "h": 24},
            {"text": "看这个 https://example.com/a", "score": 0.9, "x": 520, "y": 300, "w": 200, "h": 24},
            {"text": "[动画表情]", "score": 0.9, "x": 90, "y": 180, "w": 80, "h": 18},
        ]
        window = {"width": 1342, "height": 971, "class_name": "Qt51514QWindowIcon"}
        report = briefing(rows, "shot.png", window)
        self.assertIn("金田", report["sidebar"])
        self.assertEqual(report["title_guess"], ["文件传输助手"])
        self.assertEqual(report["links"], ["https://example.com/a"])
        self.assertEqual(report["media_marks"], ["[动画表情]"])

    def test_find_text_ignores_low_score(self):
        rows = [{"text": "金田", "score": 0.1, "x": 10, "y": 10, "w": 10, "h": 10}]
        self.assertIsNone(find_text(rows, "金田"))

    def test_compact_joins_mixed_script(self):
        self.assertEqual(compact("momo 测 试 01"), "momo测试01")
        rows = [{"text": compact("momo 测 试 01"), "score": 1, "x": 1067, "y": 690, "w": 127, "h": 20}]
        self.assertIsNotNone(find_text(rows, "momo测试01", min_x=400))


if __name__ == "__main__":
    unittest.main()

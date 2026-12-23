import unittest

from momo_wx.visible import classify_item


class VisibleTests(unittest.TestCase):
    def test_text_bubble(self):
        self.assertEqual(
            classify_item("mmui::ChatTextItemView", "你好"),
            {"type": "text", "text": "你好"},
        )

    def test_blank_text_is_skipped(self):
        self.assertIsNone(classify_item("mmui::ChatTextItemView", "  "))

    def test_image_and_link_markers(self):
        self.assertEqual(classify_item("mmui::ChatImageItemView", "")["type"], "image")
        self.assertEqual(classify_item("mmui::ChatLinkItemView", "标题")["type"], "link")


if __name__ == "__main__":
    unittest.main()

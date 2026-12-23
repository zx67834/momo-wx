import unittest

from momo_wx.desktop import hides_chat_controls
from momo_wx.policy import PolicyError, check_chat, check_text, load_allow


class PolicyTest(unittest.TestCase):
    def test_example_allow_is_file_helper_only(self):
        from pathlib import Path

        example = Path(__file__).resolve().parents[1] / "config.example.json"
        allow, _ = load_allow(example)
        self.assertEqual(allow, ("文件传输助手",))

    def test_rejects_unknown_chat(self):
        with self.assertRaises(PolicyError):
            check_chat("某人", ("文件传输助手",))

    def test_strips_name_and_text(self):
        self.assertEqual(check_chat(" 文件传输助手 ", ("文件传输助手",)), "文件传输助手")
        self.assertEqual(check_text("  hi  "), "hi")

    def test_weixin_42_hides_controls(self):
        self.assertTrue(hides_chat_controls("4.2.2.8"))
        self.assertFalse(hides_chat_controls("4.1.8.107"))

    def test_rejects_empty_and_long_text(self):
        with self.assertRaises(PolicyError):
            check_text("   ")
        with self.assertRaises(PolicyError):
            check_text("x" * 1001)


if __name__ == "__main__":
    unittest.main()

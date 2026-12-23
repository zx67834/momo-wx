import tempfile
import unittest
from pathlib import Path

from momo_wx.messages import MediaError, describe, media_kind


class DescribeTest(unittest.TestCase):
    def test_keeps_link_image_and_video_types(self):
        link = type("M", (), {"type": "link", "sender": "甲", "content": "标题"})()
        image = type("M", (), {"type": "image", "sender": "乙", "content": "图片"})()
        video = type("M", (), {"type": "video", "sender": "丙", "content": "视频0:03"})()
        self.assertEqual(describe(link)["type"], "link")
        self.assertEqual(describe(image)["type"], "image")
        self.assertEqual(describe(video)["content"], "视频0:03")


class MediaKindTest(unittest.TestCase):
    def test_image_and_video(self):
        with tempfile.TemporaryDirectory() as folder:
            image = Path(folder) / "a.png"
            video = Path(folder) / "b.mp4"
            other = Path(folder) / "c.txt"
            image.write_bytes(b"x")
            video.write_bytes(b"x")
            other.write_bytes(b"x")
            self.assertEqual(media_kind(image), "image")
            self.assertEqual(media_kind(video), "video")
            with self.assertRaises(MediaError):
                media_kind(other)


if __name__ == "__main__":
    unittest.main()

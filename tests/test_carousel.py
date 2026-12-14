"""Tests for skills/li-carousel/carousel.py. Run: python3 -m unittest discover -s tests"""

import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAROUSEL = os.path.join(ROOT, "skills", "li-carousel")
sys.path.insert(0, CAROUSEL)

import carousel  # noqa: E402

EXAMPLE = os.path.join(ROOT, "examples", "carousel-slides.txt")


class Parse(unittest.TestCase):
    def test_blocks_and_headlines(self):
        slides = carousel.parse("# Cover line\nsub\n---\nTwo\nbody text\n---\n\n---\nThree\n")
        self.assertEqual(slides, [("Cover line", "sub"), ("Two", "body text"), ("Three", "")])

    def test_example_is_clean(self):
        with open(EXAMPLE, encoding="utf-8") as fh:
            slides = carousel.parse(fh.read())
        self.assertEqual(len(slides), 9)
        self.assertEqual(carousel.lint(slides), [])


class Lint(unittest.TestCase):
    def test_rules(self):
        slides = [("one two three four five six seven", "")] + [("a b", " ".join(["w"] * 30))]
        w = carousel.lint(slides)
        self.assertTrue(any("2 slides" in x for x in w))
        self.assertTrue(any("cover is 7 words" in x for x in w))
        self.assertTrue(any("slide 2: headline is 2 words" in x for x in w))
        self.assertTrue(any("30 body words" in x for x in w))


class Render(unittest.TestCase):
    def test_pages_numbers_handle_escaping(self):
        page = carousel.render([("A <b> & c", "x"), ("Two", "y")], handle="@me<")
        self.assertEqual(page.count("<section"), 2)
        self.assertIn("1/2", page)
        self.assertIn("A &lt;b&gt; &amp; c", page)
        self.assertIn("@me&lt;", page)
        self.assertIn("size: 1080px 1350px", page)

    def test_min_font_size(self):
        page = carousel.render([("a", "b")])
        sizes = [int(n) for n in re.findall(r"font-size:\s*(\d+)px", page)]
        self.assertGreaterEqual(min(sizes), 28)


@unittest.skipUnless(carousel.find_chrome(), "no Chrome/Chromium on this machine")
class Pdf(unittest.TestCase):
    def test_one_page_per_slide_at_4_by_5(self):
        with tempfile.TemporaryDirectory() as d:
            pdf = os.path.join(d, "c.pdf")
            r = subprocess.run([sys.executable, os.path.join(CAROUSEL, "carousel.py"), EXAMPLE,
                                "--pdf", pdf], capture_output=True, text=True, timeout=180)
            self.assertEqual(r.returncode, 0, r.stderr)
            with open(pdf, "rb") as fh:
                data = fh.read()
        self.assertEqual(len(re.findall(rb"/Type\s*/Page[^s]", data)), 9)
        boxes = {tuple(round(float(v)) for v in m.split())
                 for m in re.findall(rb"/MediaBox\s*\[([^\]]*)\]", data)}
        self.assertEqual(boxes, {(0, 0, 810, 1013)})   # 1080x1350 px at 96 dpi


class Cli(unittest.TestCase):
    def test_no_slides_is_an_error(self):
        r = subprocess.run([sys.executable, os.path.join(CAROUSEL, "carousel.py"), "-"],
                           input="\n---\n", capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no slides", r.stderr)


if __name__ == "__main__":
    unittest.main()

"""独立校对 G02 的 PGM、PNG、覆盖、标点和构建可复现性。"""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from render import LayoutError, Typeface, pick_font, wrap  # noqa: E402

EXPECTED = {
    "zh-24", "zh-26", "zh-28", "call", "selected-a", "selected-b",
    "confirmed-a", "confirmed-b", "archive-1", "archive-2",
}
LEVELS = set(range(0, 256, 17))


def digest(blob):
    return sha256(blob).hexdigest()


class DisplayProofs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        root = Path(cls.tmp.name)
        cls.first = root / "first"
        cls.second = root / "second"
        cls.font = pick_font()
        for dest in (cls.first, cls.second):
            result = subprocess.run(
                [sys.executable, str(ROOT / "tools/render.py"), "--out", str(dest), "--font", str(cls.font)],
                cwd=root, capture_output=True, text=True, check=False, timeout=30
            )
            if result.returncode:
                raise AssertionError(result.stderr)
        cls.manifest = json.loads((cls.first / "proof-manifest.json").read_text(encoding="utf-8"))
        cls.layout = json.loads((cls.first / "glyph-layout.json").read_text(encoding="utf-8"))

    def test_all_pages_have_native_gray_and_identical_png_pixels(self):
        self.assertEqual({p.stem for p in self.first.glob("*.pgm")}, EXPECTED)
        self.assertEqual({p.stem for p in (self.first / "preview").glob("*.png")}, EXPECTED)
        for stem in sorted(EXPECTED):
            with self.subTest(stem=stem):
                file = self.first / (stem + ".pgm")
                data = file.read_bytes()
                magic, size, maxval, pixels = data.split(b"\n", 3)
                self.assertEqual((magic, size, maxval), (b"P5", b"600 800", b"255"))
                self.assertEqual(len(pixels), 480_000)
                self.assertLessEqual(set(pixels), LEVELS)
                if stem.startswith("zh-"):
                    self.assertEqual(set(pixels), LEVELS)
                    graystrip = {pixels[710 * 600 + (49 + 33 * n)] for n in range(16)}
                    self.assertEqual(graystrip, LEVELS)
                png = self.first / "preview" / (stem + ".png")
                with Image.open(png) as image:
                    self.assertEqual((image.size, image.mode), ((600, 800), "L"))
                    self.assertEqual(image.tobytes(), pixels)
                item = self.manifest["assets"][file.name]
                self.assertEqual(item["sha256"], digest(data))
                self.assertEqual(item["pixel_sha256"], digest(pixels))
                self.assertEqual(item["preview_png_sha256"], digest(png.read_bytes()))
        self.assertEqual(len({self.manifest["assets"][s+".pgm"]["pixel_sha256"] for s in EXPECTED}), len(EXPECTED))

    def test_visible_content_bboxes_and_kinsoku(self):
        # This expectation is not imported from the renderer.
        checked_punct = "滇腾缅畹町驼峰：“”！？。——……0486"
        for size in (24, 26, 28):
            rows = self.layout["pages"][f"zh-{size}.pgm"]
            with self.subTest(size=size):
                body = [r for r in rows if r["role"] == "body"]
                opt = [r for r in rows if r["role"] in {"option_0", "option_1"}]
                self.assertTrue(all(r["size_px"] == size for r in body + opt))
                self.assertTrue(set(checked_punct) <= set("".join(r["text"] for r in body)))
                self.assertGreaterEqual(sum(r["role"] == "option_0" for r in rows), 2)
        for name, rows in self.layout["pages"].items():
            for i, row in enumerate(rows):
                with self.subTest(name=name, line=i):
                    text = row["text"]
                    self.assertNotIn(text[0], "，。、!?！？；：”’》〉」』】）…—")
                    self.assertNotIn(text[-1], "“‘《〈「『【（")
                    l,t,r,b = row["bbox"]
                    self.assertTrue(32 <= l < r <= 568 and 0 <= t < b <= 800)
                    for p in rows[:i]:
                        pl,pt,pr,pb = p["bbox"]
                        self.assertFalse(max(l,pl)<min(r,pr) and max(t,pt)<min(b,pb))
        self.assertEqual(self.layout["checks"], {
            "missing_glyphs": 0, "overflow": 0, "overlap": 0, "illegal_line_breaks": 0,
        })

    def test_reproducible_clean_double_build_and_font_metadata(self):
        one = {p.relative_to(self.first): p.read_bytes() for p in self.first.rglob("*") if p.is_file()}
        two = {p.relative_to(self.second): p.read_bytes() for p in self.second.rglob("*") if p.is_file()}
        self.assertEqual(one, two)
        self.assertEqual(self.manifest["scope"], "HOST_ONLY")
        self.assertEqual(self.manifest["font"]["license"], "OFL-1.1")
        self.assertEqual(self.manifest["font"]["postscript_name"], "NotoSansCJKsc-Regular")
        self.assertEqual(self.manifest["font"]["sha256"], digest(self.font.read_bytes()))
        self.assertEqual(self.manifest["glyph_layout_sha256"], digest(one[Path("glyph-layout.json")]))
        self.assertTrue(all(self.manifest["renderer"].get(part) for part in ("python", "pillow", "fonttools", "freetype")))

    def test_bad_font_fails_without_any_products(self):
        for filename in ("not-present.otf", "invalid.otf"):
            with self.subTest(filename=filename):
                root = Path(self.tmp.name)
                if filename == "invalid.otf":
                    (root / filename).write_bytes(b"not a font")
                result = subprocess.run([
                    sys.executable, str(ROOT / "tools/render.py"), "--out", str(root / "bad"),
                    "--font", str(root / filename)
                ], capture_output=True, text=True, check=False, timeout=5)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("渲染失败", result.stderr)
                self.assertFalse((root / "bad").exists())

    def test_competing_layout_and_unknown_glyph_are_refused(self):
        face = Typeface(self.font)
        with self.assertRaisesRegex(LayoutError, "U\\+10FFFF"):
            face.check("\U0010ffff", "夹具")
        font = face.at(24)
        wrapped = wrap("滇西来信：明日确认。", font, 96)
        self.assertGreater(len(wrapped), 1)
        self.assertFalse(any(s.startswith("：") for s in wrapped))
        with self.assertRaises(LayoutError):
            wrap("DONT_BREAK_THIS_LONG_CODE", font, 20)


if __name__ == "__main__":
    unittest.main()

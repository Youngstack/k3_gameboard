"""Deterministic local grayscale test fixture; no photographs or external assets."""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def save(img, path):
    img.point([min(255, (v + 8) // 17 * 17) for v in range(256)]).save(path)


def build(out):
    out.mkdir(parents=True, exist_ok=True)
    base = Image.new("L", (600, 800), 255)
    d = ImageDraw.Draw(base)

    def label(xy, text, size=22):
        d.text(xy, text, font=ImageFont.load_default(size), fill=0)

    label((30, 25), "DIANXI  /  TELEGRAPH LAB", 32)
    label((30, 70), "Test card: B9A  |  K3 experimental", 22)
    label((30, 106), "A / B: cycle  |  NEXT: add  |  PREV: erase")
    label((30, 135), "OK: send  |  BACK: reset  |  EXIT: quit")
    label((30, 164), "ARCHIVE: full redraw (comparison)")
    d.rectangle((28, 206, 571, 293), outline=0, width=2)
    label((30, 310), "Aperture / compare picture patch with full redraw")
    d.rectangle((28, 346, 571, 641), outline=0, width=2)
    label((30, 660), "After sending: A twice for stepped reveal; B for direct.")
    d.rectangle((28, 698, 571, 771), outline=0, width=2)
    save(base, out / "base.pgm")

    photo = Image.new("L", (540, 292), 221)
    d = ImageDraw.Draw(photo)
    for i in range(16):
        d.rectangle((i * 32, 15, i * 32 + 31, 60), fill=i * 17)
    d.ellipse((378, 77, 430, 129), fill=255)
    d.polygon([(0, 238), (120, 118), (192, 172), (282, 99), (410, 181), (540, 139), (540, 292), (0, 292)], fill=153)
    d.polygon([(0, 243), (85, 203), (191, 231), (262, 171), (350, 227), (540, 179), (540, 292), (0, 292)], fill=68)
    d.line([(0, 270), (132, 260), (243, 235), (367, 246), (540, 210)], fill=255, width=6)
    save(photo, out / "photo.pgm")

    glyphs = Image.new("L", (24 * 96, 32), 255)
    d = ImageDraw.Draw(glyphs)
    font = ImageFont.load_default(23)
    for c in range(32, 127):
        d.text(((c - 32) * 24 + 2, 2), chr(c), font=font, fill=0)
    save(glyphs, out / "glyphs.pgm")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    build(parser.parse_args().output)

#!/usr/bin/env python3
"""Create two original, deterministic, portrait P5 signs for contrast tests."""

import argparse
from pathlib import Path

WIDTH, HEIGHT = 600, 800
HEADER = b"P5\n600 800\n255\n"


def card(background, foreground, rects):
    pixels = bytearray([background]) * (WIDTH * HEIGHT)
    for x, y, w, h in rects:
        line = bytes([foreground]) * w
        for row in range(y, y + h):
            start = row * WIDTH + x
            pixels[start:start + w] = line
    return HEADER + pixels


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path, help="必须为新的输出目录")
    args = cli.parse_args()
    args.directory.mkdir()
    # White QA glyph A on full black with small landing bars; QA glyph B in
    # a different position on full white. Their shapes and the landing bars
    # do not intersect, so persistence is easy to spot.
    (args.directory / "archive-1.pgm").write_bytes(card(0, 255, [
        (45, 160, 100, 12), (45, 160, 12, 142), (133, 160, 12, 142),
        (45, 225, 100, 12), (180, 345, 15, 45), (205, 345, 15, 45),
    ]))
    (args.directory / "archive-2.pgm").write_bytes(card(255, 0, [
        (425, 510, 12, 126), (425, 510, 100, 12), (425, 565, 100, 12),
        (425, 624, 100, 12), (513, 510, 12, 126), (350, 675, 15, 45),
    ]))


if __name__ == "__main__":
    main()

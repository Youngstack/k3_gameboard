#!/usr/bin/env python3
"""生成 Kindle K3 原生 600×800 中文灰阶样张与 M1 静态页面。"""

import argparse
import hashlib
import html
import io
import json
import math
import os
from pathlib import Path
import platform
import re
import sys

try:
    from PIL import Image, ImageDraw, ImageFont, features
    import fontTools
    from fontTools.ttLib import TTCollection, TTFont, TTLibError
except ImportError as error:
    raise SystemExit(
        "中文渲染缺少主机依赖；执行 "
        "python -m pip install -r assets/fonts/requirements-render.txt"
    ) from error

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "layout/portrait.json"
COPY = ROOT / "layout/m1-pages.json"
STRESS = ROOT / "tests/fixtures/zh-stress.txt"
NOTICE = ROOT / "assets/fonts/NOTICE.md"
FONT_SPEC = ROOT / "assets/fonts/requirements-render.txt"
FONT_RELEASE = "https://github.com/notofonts/noto-cjk/releases/tag/Sans2.004"
FONT_PS_NAME = "NotoSansCJKsc-Regular"
FONT_VERSION = "2.004"
TESTED_TTC_SHA = "b76b0433203017ca80401b2ee0dd69350349871c4b19d504c34dbdd80541690a"
SIZES = (24, 26, 28)
WIDTH, HEIGHT = 600, 800
GRAY = tuple(range(0, 256, 17))
QUANTIZE = tuple(GRAY[min(15, (v + 8) // 17)] for v in range(256))
PGM_HEADER = b"P5\n600 800\n255\n"
DEMO_NAMES = (
    "call", "selected-a", "selected-b", "confirmed-a", "confirmed-b", "archive-1", "archive-2",
)
NO_START = frozenset("，。、！？；：”’》〉」』】〕〗）］｝…—·,.;:!?)]}")
NO_END = frozenset("“‘《〈「『【〔〖（［｛([{")
# Preserve Latin words/IDs, pairs of ellipsis/dash, and version/code fragments.
TOKENS = re.compile(r"[A-Za-z0-9]+(?:[._:/+-][A-Za-z0-9]+)*|……|——|.")
STRESS_REQUIRED = "滇腾缅畹町驼峰：“”，。！？——……0486"


class LayoutError(ValueError):
    """Input font or layout cannot produce a valid page."""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pick_font(explicit=None):
    if explicit:
        path = Path(explicit).expanduser()
        if not path.is_file():
            raise LayoutError(f"指定的字体文件不存在：{path}")
        return path
    if os.environ.get("DIANXI_FONT"):
        return pick_font(os.environ["DIANXI_FONT"])
    for candidate in (
        ROOT / "assets/fonts/NotoSansCJKsc-Regular.otf",
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
    ):
        if candidate.is_file():
            return candidate
    raise LayoutError("找不到 2.004 版 Noto Sans CJK SC Regular；请用 --font 或 DIANXI_FONT 指定。")


class Typeface:
    def __init__(self, path):
        self.path = path
        self.fonts = {}
        with path.open("rb") as stream:
            is_collection = stream.read(4) == b"ttcf"
        collection = TTCollection(path, lazy=True) if is_collection else None
        faces = collection.fonts if collection is not None else [TTFont(path, lazy=True)]
        try:
            found = [
                (index, face) for index, face in enumerate(faces)
                if face["name"].getDebugName(6) == FONT_PS_NAME
            ]
            if len(found) != 1:
                raise LayoutError(f"要求且仅接受一个 Noto Sans CJK SC Regular 字面：{path.name}")
            self.index, face = found[0]
            if "fvar" in face:
                raise LayoutError("本轮锁定静态字库，请使用上游静态 OTF 或预装 Regular TTC。")
            names = face["name"]
            version = names.getDebugName(5) or ""
            license_text = names.getDebugName(13) or ""
            if not re.match(r"Version 2\.004(?:;|$)", version):
                raise LayoutError(f"需要版本 {FONT_VERSION}，实际为 {version!r}。")
            if "SIL Open Font License" not in license_text or "1.1" not in license_text:
                raise LayoutError("字体未标注 SIL Open Font License 1.1，不继续渲染。")
            cmap = face.getBestCmap()
            if not cmap:
                raise LayoutError("字体没有可用 Unicode cmap。")
            self.cmap = {cp for cp, name in cmap.items() if name != ".notdef"}
            self.seen = set()
            self.details = {
                "font_file": path.name,
                "family": names.getDebugName(1),
                "postscript_name": FONT_PS_NAME,
                "face_index": self.index,
                "version": version,
                "copyright": names.getDebugName(0),
                "license": "OFL-1.1",
                "upstream_release": FONT_RELEASE,
                "sha256": sha(path.read_bytes()),
            }
            self.details["provenance"] = (
                "tested-system-ttc" if self.details["sha256"] == TESTED_TTC_SHA
                else "external-font-confirm-source-against-notice"
            )
        finally:
            if collection is not None:
                collection.close()
            else:
                faces[0].close()

    def check(self, text, role):
        self.seen.update(text)
        missing = sorted({ch for ch in text if ord(ch) not in self.cmap})
        if missing:
            labels = "，".join(f"U+{ord(ch):04X} {ch!r}" for ch in missing)
            raise LayoutError(f"{role} 缺字：{labels}")

    def at(self, size):
        if size not in self.fonts:
            # Avoid switching between BASIC and platform-dependent RAQM.
            self.fonts[size] = ImageFont.truetype(
                str(self.path), size=size, index=self.index, layout_engine=ImageFont.Layout.BASIC
            )
        return self.fonts[size]


def logical_width(font, text):
    left, _, right, _ = font.getbbox(text, anchor="ls")
    return max(font.getlength(text), right) - min(0, left)


def wrap(text, font, width):
    if not text or "\n" in text or any(ord(ch) < 0x20 for ch in text):
        raise LayoutError(f"文本须为非空单行段落且无控制字符：{text!r}")
    tokens = TOKENS.findall(text)
    lines = []
    start = 0
    while start < len(tokens):
        while start < len(tokens) and tokens[start].isspace():
            start += 1
        if start == len(tokens):
            break
        best = None
        trial = ""
        for end in range(start + 1, len(tokens) + 1):
            trial += tokens[end - 1]
            trimmed = trial.rstrip()
            if logical_width(font, trimmed) > width:
                break
            if trimmed[0] in NO_START or trimmed[-1] in NO_END:
                continue
            if end == len(tokens):
                best = (end, trimmed)
                break
            # Skipping whitespace must not orphan closing punctuation.
            following = end
            while following < len(tokens) and tokens[following].isspace():
                following += 1
            if following == len(tokens) or tokens[following][0] not in NO_START:
                best = (end, trimmed)
        if best is None:
            raise LayoutError(f"文本无法在 {width}px 内合法断行：{''.join(tokens[start:])!r}")
        start, line = best
        lines.append(line)
    if not lines:
        raise LayoutError("段落只包含空白。")
    return lines


class Canvas:
    def __init__(self, face, sham, layout):
        self.face, self.name, self.layout = face, sham, layout
        self.image = Image.new("L", (WIDTH, HEIGHT), 255)
        self.draw = ImageDraw.Draw(self.image)
        self.lines = []

    def rule(self, x, y, right, fill=0, width=1):
        self.draw.line((x, y, right, y), fill=fill, width=width)

    def text(self, text, x, baseline, size, role, within, fill=0, right_align=False):
        self.face.check(text, f"{self.name}:{role}")
        font = self.face.at(size)
        bearing = font.getbbox(text, anchor="ls")[0]
        if right_align:
            x -= math.ceil(logical_width(font, text))
        origin = (x - min(0, bearing), baseline)
        box = self.draw.textbbox(origin, text, font=font, anchor="ls")
        l, t, r, b = box
        if not (0 <= within[0] <= l <= r <= within[2] <= WIDTH
                and 0 <= within[1] <= t <= b <= within[3] <= HEIGHT):
            raise LayoutError(f"{self.name}:{role} 文本越界 {box} 超过 {within}：{text!r}")
        for prev in self.lines:
            pl, pt, pr, pb = prev["bbox"]
            if max(l, pl) < min(r, pr) and max(t, pt) < min(b, pb):
                raise LayoutError(f"{self.name}:{role} 与 {prev['role']} 的文本盒重叠。")
        if text[0] in NO_START or text[-1] in NO_END:
            raise LayoutError(f"{self.name}:{role} 违反行首/行尾禁则：{text!r}")
        self.draw.text(origin, text, fill=fill, font=font, anchor="ls")
        self.lines.append({"role": role, "size_px": size, "bbox": list(box), "text": text})

    def block(self, text, size, role, region, gap=10):
        self.face.check(text, f"{self.name}:{role}")
        lines = wrap(text, self.face.at(size), region[2] - region[0])
        y = region[1]
        for line in lines:
            self.text(line, region[0], y + size, size, role, region)
            y += size + gap
        return y


def header(screen, masthead, strap, title, meta):
    x = screen.layout["margin_x"]
    r = WIDTH - x
    screen.text(masthead, x, 48, 23, "masthead", (x, 26, x+230, 55))
    screen.text(strap, r, 47, 17, "strap", (x+230, 26, r, 55), right_align=True)
    screen.rule(x, 61, r, width=3)
    screen.rule(x, 67, r, fill=102)
    screen.text(title, x, 124, 40, "title", (x, 82, r, 131))
    screen.text(meta, x, 153, 17, "metadata", (x, 135, r, 161), fill=68)


def footer(screen, instruction, fiction_note):
    x = screen.layout["margin_x"]
    r = WIDTH - x
    y = screen.layout["footer_start"]
    screen.rule(x, y-7, r, fill=102)
    screen.text(instruction, x, y+20, 18, "instructions", (x, y, r, y+26))
    screen.text(fiction_note, x, y+44, 15, "fiction_note", (x, y+27, r, HEIGHT-12), fill=85)


def dispatch_page(face, layout, copy, name, size, stress=None, selected=None, confirmed=False):
    screen = Canvas(face, name, layout)
    d = copy["dispatch"]
    is_proof = stress is not None
    x, r = layout["margin_x"], WIDTH - layout["margin_x"]
    gap = layout["body_line_gap"]
    title = "中文阅读样张" if is_proof else d["title"]
    meta = f"正文 {size} px　行距 {gap} px　竖屏样张" if is_proof else d["meta"]
    header(screen, copy["masthead"], copy["issue"], title, meta)
    y = layout["body_start"]
    body_limit = min(layout["body_limit"], 376) if selected is not None else layout["body_limit"]
    for paragraph in (stress if is_proof else d["body"]):
        y = screen.block(paragraph, size, "body", (x, y, r, body_limit), gap) + 4

    choices = d["choices"] if not is_proof else [
        "先核对畹町收件人的姓名和驼峰卷标，再把这份较长的电报送往腾冲通信站，不遗漏尾页。",
        "先将原件封存，抄录电报码与补记，等下一班到站后再作决定。",
    ]
    if selected is not None:
        status = d["feedback" if confirmed else "selection"][selected]
        status_top = 380
        screen.draw.rectangle((x, status_top, r, status_top+43), fill=238)
        screen.draw.rectangle((x, status_top, x+4, status_top+43), fill=0)
        screen.text(status, x+15, status_top+27, 20, "choice_feedback", (x+15, status_top+3, r-12, status_top+39))
    card_y = layout["option_start"]
    for i, label in enumerate(choices):
        marked = i == selected
        content_x = x + 62
        choice_size = size if is_proof else 25
        count = len(wrap(label, screen.face.at(choice_size), r-14-content_x))
        card_bottom = card_y + max(67, choice_size + 24 + (count-1)*(choice_size+gap))
        card_limit = min(layout["footer_start"]-12, 690) if is_proof else layout["footer_start"]-12
        if card_bottom > card_limit:
            raise LayoutError(f"{name}:选项 {i+1} 挤入灰阶条或页脚，请调版或缩短文案。")
        screen.draw.rectangle((x, card_y, r, card_bottom),
                              fill=221 if marked else 255,
                              outline=0 if marked else 153, width=2 if marked else 1)
        screen.draw.rectangle((x+11, card_y+13, x+47, card_y+49),
                              fill=0 if marked else 255, outline=0, width=1)
        screen.text("AB"[i], x+20, card_y+40, 25, f"option_badge_{i}", (x+12, card_y+14, x+46, card_y+49),
                    fill=255 if marked else 0)
        screen.block(label, choice_size, f"option_{i}", (content_x, card_y+10, r-14, card_bottom-8), gap)
        card_y = card_bottom + 11
    if is_proof:
        # Keep all 16 target values visible even if glyph antialiasing misses a value.
        for n, v in enumerate(GRAY):
            left = x + n * (r-x) // 16
            right = x + (n+1) * (r-x) // 16 - 1
            screen.draw.rectangle((left, 703, right, 724), fill=v)
        screen.draw.rectangle((x, 703, r-1, 724), outline=0, width=1)
    line = "确认已完成　档案　返回　退出" if confirmed else d["footer"]
    footer(screen, line, copy["fiction_note"])
    return screen


def archive_page(face, layout, copy, i):
    screen = Canvas(face, f"archive-{i+1}", layout)
    a = copy["archives"][i]
    margin = layout["margin_x"]
    header(screen, copy["masthead"], copy["issue"], a["title"], a["meta"])
    y = layout["body_start"]
    for paragraph in a["body"]:
        y = screen.block(paragraph, 26, "archive_body", (margin, y, WIDTH-margin, 615),
                         layout["body_line_gap"]) + 15
    screen.rule(margin, max(430, y+8), WIDTH-margin, fill=153)
    footer(screen, a["footer"], copy["fiction_note"])
    return screen


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def preview(names):
    def cards(items):
        return "\n".join(
            f'<figure><img src="preview/{html.escape(name)}.png" width="600" height="800" '
            f'alt="{html.escape(label)}"><figcaption>{html.escape(label)}</figcaption></figure>'
            for name, label in items
        )

    return ("<!doctype html>\n<html lang=\"zh-Hans\"><meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">\n"
            "<title>滇西来信 · 中文样张</title>\n"
            "<style>body{font:16px/1.6 system-ui,sans-serif;background:#eee;color:#161616;"
            "margin:auto;padding:1rem;max-width:1320px}section{display:grid;grid-template-columns:"
            "repeat(auto-fit,minmax(min(100%,16rem),1fr));gap:1rem}figure{margin:0}"
            "img{height:auto;width:100%;border:1px solid #999;display:block}figcaption{padding:.35rem 0}</style>\n"
            "<h1>滇西来信 · 中文样张</h1><p>主机 PNG 预览；不代表实体屏的阅读、残影或速度。</p>"
            "<h2>字号对照</h2><section>" + cards(names[:3]) + "</section>"
            "<h2>交互界面</h2><section>" + cards(names[3:]) + "</section></html>\n").encode("utf-8")


def render(out, font):
    layout = json.loads(PROFILE.read_text(encoding="utf-8"))
    copy = json.loads(COPY.read_text(encoding="utf-8"))
    stress = STRESS.read_text(encoding="utf-8").splitlines()
    if (layout["width"], layout["height"], layout["levels"], tuple(layout["body_sizes"])) != (WIDTH, HEIGHT, 16, SIZES):
        raise LayoutError("布局配置与 M1 固定的 600×800 / 16 灰阶 / 24-26-28px 不符。")
    required = set(STRESS_REQUIRED)
    # The explicit fixture must exercise both full-width question and exclamation marks.
    if not required <= set("".join(stress)):
        raise LayoutError("压力样张缺少必测字或标点：" + "".join(sorted(required - set("".join(stress)))))
    face = Typeface(font)
    screens = [
        *((dispatch_page(face, layout, copy, f"zh-{size}", size, stress), f"正文 {size} px")
          for size in SIZES),
        (dispatch_page(face, layout, copy, "call", 26), "来电"),
        (dispatch_page(face, layout, copy, "selected-a", 26, selected=0), "高亮 A"),
        (dispatch_page(face, layout, copy, "selected-b", 26, selected=1), "高亮 B"),
        (dispatch_page(face, layout, copy, "confirmed-a", 26, selected=0, confirmed=True), "确认 A"),
        (dispatch_page(face, layout, copy, "confirmed-b", 26, selected=1, confirmed=True), "确认 B"),
        (archive_page(face, layout, copy, 0), "档案第一页"),
        (archive_page(face, layout, copy, 1), "档案第二页"),
    ]
    if tuple(screen.name for screen, _ in screens[3:]) != DEMO_NAMES:
        raise LayoutError("M1 页面文件名与交互约定不一致。")
    metadata = {}
    outputs = {}
    for screen, label in screens:
        image = screen.image.point(QUANTIZE)
        pixels = image.tobytes()
        levels = sorted(set(pixels))
        if len(pixels) != WIDTH * HEIGHT or not set(levels) <= set(GRAY):
            raise LayoutError(f"{screen.name}: 像素尺寸或灰阶不符合 K3 约定。")
        if screen.name.startswith("zh-") and levels != list(GRAY):
            raise LayoutError(f"{screen.name}: 16 档灰条不完整。")
        key = f"{screen.name}.pgm"
        outputs[key] = PGM_HEADER + pixels
        png = io.BytesIO()
        image.save(png, format="PNG", compress_level=9)
        outputs[f"preview/{screen.name}.png"] = png.getvalue()
        metadata[key] = {
            "label": label,
            "width": WIDTH,
            "height": HEIGHT,
            "bytes": len(outputs[key]),
            "pixel_bytes": len(pixels),
            "gray_levels_present": levels,
            "pixel_sha256": sha(pixels),
            "sha256": sha(outputs[key]),
            "preview_png_sha256": sha(png.getvalue()),
        }
    names = [(sc.name, label) for sc, label in screens]
    outputs["preview.html"] = preview(names)
    outputs["glyph-layout.json"] = json_bytes({
        "scope": "HOST_ONLY",
        "checks": {"missing_glyphs": 0, "overflow": 0, "overlap": 0, "illegal_line_breaks": 0},
        "unique_codepoints": len(face.seen),
        "tested_codepoints": [f"U+{ord(ch):04X}" for ch in sorted(face.seen)],
        "pages": {f"{screen.name}.pgm": screen.lines for screen, _ in screens},
    })
    outputs["proof-manifest.json"] = json_bytes({
        "scope": "HOST_ONLY",
        "manifest_version": 1,
        "format": "PGM P5 L8",
        "width": WIDTH,
        "height": HEIGHT,
        "gray_levels": list(GRAY),
        "settings": layout,
        "sources": {
            str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in (PROFILE, COPY, STRESS, NOTICE, FONT_SPEC)
        },
        "renderer": {
            "python": platform.python_version(),
            "pillow": Image.__version__,
            "fonttools": fontTools.__version__,
            "freetype": features.version_module("freetype2"),
            "layout_engine": "BASIC",
        },
        "font": face.details,
        "assets": metadata,
        "glyph_layout_sha256": sha(outputs["glyph-layout.json"]),
        "preview_html_sha256": sha(outputs["preview.html"]),
    })
    # Validate all pages before touching outputs. Publish the manifest last.
    for name, data in outputs.items():
        dest = out / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    return len(screens)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=Path("dist/proofs"))
    p.add_argument("--font", help="官方 Noto Sans CJK SC Regular 2.004 静态 OTF/TTC")
    args = p.parse_args()
    try:
        count = render(args.out, pick_font(args.font))
    except (OSError, ValueError, TTLibError) as error:
        p.exit(1, f"中文渲染失败：{error}\n")
    print(f"已生成 {count} 张 600×800 PGM，并写入 {args.out}/preview.html 与验收清单。")


if __name__ == "__main__":
    main()

import os
from PIL import Image, ImageDraw, ImageFont

OUT_HEADER = r"D:\AI\ffta2-pc\src\ffta2_font_data.h"
FONT_PATH = r"C:\Windows\Fonts\segoeui.ttf"
if not os.path.exists(FONT_PATH):
    FONT_PATH = r"C:\Windows\Fonts\tahoma.ttf"

# Characters: ASCII 32..126 + Cyrillic (Russian + Ukrainian) + UI symbols
CHARS = [chr(c) for c in range(32, 127)]
CYRILLIC = (
    "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ"
    "абвгдеёжзийклмнопрстуфхцчшщъыьэюя"
    "ЄІЇҐєіїґ"
)
SYMBOLS = "•—–«»№©◄►▲▼★✓✗⏱"
ALL_CHARS = sorted(set(CHARS + list(CYRILLIC) + list(SYMBOLS)), key=ord)

FONT_SIZE = 16
font = ImageFont.truetype(FONT_PATH, FONT_SIZE)

glyphs = []
bitmap_bytes = bytearray()

for ch in ALL_CHARS:
    cp = ord(ch)
    bbox = font.getbbox(ch)
    if bbox is None:
        w, h, xoff, yoff = 0, 0, 0, 0
        adv = max(4, int(round(font.getlength(ch))))
        glyphs.append((cp, 0, 0, 0, 0, adv, 0))
        continue
    x0, y0, x1, y1 = bbox
    w = max(0, x1 - x0)
    h = max(0, y1 - y0)
    adv = max(w + 1, int(round(font.getlength(ch))))
    offset = len(bitmap_bytes)
    if w > 0 and h > 0:
        img = Image.new("L", (w, h), 0)
        d = ImageDraw.Draw(img)
        d.text((-x0, -y0), ch, font=font, fill=255)
        bitmap_bytes.extend(img.tobytes())
    glyphs.append((cp, w, h, x0, y0, adv, offset))

os.makedirs(os.path.dirname(OUT_HEADER), exist_ok=True)
with open(OUT_HEADER, "w", encoding="utf-8") as f:
    f.write("#pragma once\n#include <cstdint>\n\n")
    f.write("namespace ffta2_font {\n")
    f.write(f"constexpr int kFontSize = {FONT_SIZE};\n")
    f.write(f"constexpr int kLineHeight = {FONT_SIZE + 4};\n")
    f.write("struct Glyph { uint32_t cp; uint8_t w, h; int8_t xoff, yoff; uint8_t adv; uint32_t offset; };\n")
    f.write(f"constexpr int kGlyphCount = {len(glyphs)};\n")
    f.write("inline const Glyph kGlyphs[kGlyphCount] = {\n")
    for g in glyphs:
        f.write(f"    {{0x{g[0]:04X}u, {g[1]}, {g[2]}, {g[3]}, {g[4]}, {g[5]}, {g[6]}u}},\n")
    f.write("};\n\n")
    f.write(f"constexpr uint32_t kBitmapSize = {len(bitmap_bytes)}u;\n")
    f.write("inline const uint8_t kBitmap[kBitmapSize] = {\n")
    for i in range(0, len(bitmap_bytes), 24):
        chunk = bitmap_bytes[i:i+24]
        f.write("    " + ",".join(str(b) for b in chunk) + ",\n")
    f.write("};\n")
    f.write("} // namespace ffta2_font\n")

print(f"Generated {OUT_HEADER}: {len(glyphs)} glyphs, {len(bitmap_bytes)} bytes")

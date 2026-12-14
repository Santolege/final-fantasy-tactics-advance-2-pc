import os
import struct
import sys
import ndspy.rom
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, r"D:\AI\ffta2-pc")
from tools_ffta2_inspect import Ffta2Archive

ROM_PATH = r"D:\Games\Emu\NDS\Final Fantasy Tactics A2 - Grimoire of the Rift (US).nds"

# Exact single-byte mapping for ALL 74 Russian + Ukrainian Cyrillic letters
# while preserving ALL 52 Latin letters (0x02..0x35) and keeping glyph count = 168 (0xA8)!
# 20 visually identical Cyrillic letters share Latin codes:
LATIN_SHARED = {
    "А": 0x02, "В": 0x03, "С": 0x04, "Е": 0x06, "Н": 0x09, "І": 0x0A,
    "К": 0x0C, "М": 0x0E, "О": 0x10, "Р": 0x11, "Т": 0x15, "Х": 0x19,
    "а": 0x1C, "с": 0x1E, "е": 0x20, "і": 0x24, "о": 0x2A, "р": 0x2B,
    "х": 0x33, "у": 0x34,
}

# 54 unique Cyrillic letters mapped into unused accented European slots (0x36..0x66 = 49 slots)
# plus 5 unused symbol slots (0x82=¥, 0x85=„, 0x8E=ー, 0x93=¡, 0x94=¿):
UNIQUE_CYRILLIC = list("БГДЁЖЗИЙЛПУФЦЧШЩЪЫЬЭЮЯЄЇҐбвгдёжзийклмнптфцчшщъыьэюяєїґ")
assert len(UNIQUE_CYRILLIC) == 54

FREE_SLOTS = list(range(0x36, 0x67)) + [0x82, 0x85, 0x8E, 0x93, 0x94]
assert len(FREE_SLOTS) == 54

CYRILLIC_ENCODE = dict(LATIN_SHARED)
for ch, code in zip(UNIQUE_CYRILLIC, FREE_SLOTS):
    CYRILLIC_ENCODE[ch] = code


def render_cyrillic_glyph_2bpp(ch: str, glyph_index: int, font_hi, font_lo):
    """Render a crisp 12-row x 16-col 2bpp glyph (top_pad=2, bottom_pad=2, total cell=16px)
       matching FFTA2's exact style:
       3 (#) = bright fill, 2 (:) = 1px right/down drop shadow, 1 (.) = soft outline, 0 = transparent.
       Baseline sits at row 9 (which is y=11 in the 16px cell, matching 'A' at top_pad=3 + row 8 = 11!).
    """
    is_upper = ch.isupper()
    font = font_hi if is_upper else font_lo

    canvas = Image.new("L", (16, 16), 0)
    d = ImageDraw.Draw(canvas)
    bbox = font.getbbox(ch)
    if bbox:
        x0, y0, x1, y1 = bbox
        gh = y1 - y0
        if ch in "дцщфДЦЩ":
            y_draw = max(1, 10 - gh)
        elif ch in "ЁёЇїЙй":
            y_draw = max(0, 9 - gh)
        else:
            y_draw = max(1, 9 - gh)
        d.text((1 - x0, y_draw - y0), ch, font=font, fill=255)

    fill = [[0] * 16 for _ in range(12)]
    max_x = 0
    for y in range(12):
        for x in range(15):
            if canvas.getpixel((x, y)) >= 68:
                fill[y][x] = 1
                if x > max_x:
                    max_x = x

    width = max(4, min(10, max_x + 2))

    grid = [[0] * 16 for _ in range(12)]
    for y in range(12):
        for x in range(16):
            if fill[y][x]:
                grid[y][x] = 3
    for y in range(12):
        for x in range(16):
            if grid[y][x] == 0:
                if (x > 0 and fill[y][x - 1]) or (y > 0 and fill[y - 1][x]):
                    grid[y][x] = 2
                elif (x + 1 < 16 and fill[y][x + 1]) or (y + 1 < 12 and fill[y + 1][x]):
                    grid[y][x] = 1

    # Header: byte_len = 4 + 12*4 = 52 (0x34), flags = 0x22 (top_pad=2, bottom_pad=2), u16 glyph_index
    out = bytearray(struct.pack("<BBH", 52, 0x22, glyph_index))
    for y in range(12):
        w32 = 0
        for x in range(16):
            w32 |= (grid[y][x] & 3) << (x * 2)
        out.extend(struct.pack("<I", w32))
    assert len(out) == 52
    return bytes(out), width, grid


def build_cyrillic_font(orig_img: bytes, orig_wtab: bytes):
    cnt = struct.unpack_from("<H", orig_img, 0)[0]
    offs = [struct.unpack_from("<I", orig_img, 2 + i * 4)[0] for i in range(cnt)] + [len(orig_img)]
    glyph_blobs = [orig_img[offs[i]:offs[i + 1]] for i in range(cnt)]
    new_wtab = bytearray(orig_wtab)

    font_path = r"C:\Windows\Fonts\tahoma.ttf"
    font_hi = ImageFont.truetype(font_path, 10)
    font_lo = ImageFont.truetype(font_path, 11)

    grids = []
    for ch, code in zip(UNIQUE_CYRILLIC, FREE_SLOTS):
        g_idx = code - 1
        g_bytes, g_w, grid = render_cyrillic_glyph_2bpp(ch, g_idx, font_hi, font_lo)
        glyph_blobs[g_idx] = g_bytes
        new_wtab[2 + g_idx] = g_w
        grids.append((ch, code, g_w, grid))

    # Rebuild UseMoji_image.bin with exact offsets, padded to multiple of 4
    header_size = 2 + cnt * 4
    new_offs = []
    cur = header_size
    for blob in glyph_blobs:
        new_offs.append(cur)
        cur += len(blob)

    out = bytearray(struct.pack("<H", cnt))
    for o in new_offs:
        out.extend(struct.pack("<I", o))
    for blob in glyph_blobs:
        out.extend(blob)
    while len(out) % 4 != 0:
        out.append(0)
    while len(new_wtab) % 4 != 0:
        new_wtab.append(0)

    return bytes(out), bytes(new_wtab), grids


def save_preview(grids, out_path):
    cols = 18
    rows = (len(grids) + cols - 1) // cols
    cell = 20
    im = Image.new("RGBA", (cols * cell, rows * cell), (18, 24, 42, 255))
    px = im.load()
    palette = {
        0: (18, 24, 42, 255),
        1: (48, 62, 92, 255),
        2: (10, 14, 24, 255),
        3: (245, 242, 228, 255),
    }
    for i, (ch, code, w, grid) in enumerate(grids):
        cx = (i % cols) * cell + 2
        cy = (i // cols) * cell + 4
        for y in range(12):
            for x in range(16):
                px[cx + x, cy + y] = palette[grid[y][x]]
    im = im.resize((im.width * 3, im.height * 3), Image.NEAREST)
    im.save(out_path)
    print("Saved Cyrillic font preview:", out_path)


if __name__ == "__main__":
    rom = ndspy.rom.NintendoDSRom.fromFile(ROM_PATH)
    arc = Ffta2Archive(rom.getFileByName("master/pc.idx"), rom.getFileByName("master/pc.bin"))
    orig_img = arc.get_file("menu/font/UseMoji_image.bin")
    orig_wtab = arc.get_file("menu/font/FontWidthTable.bin")
    new_img, new_wtab, grids = build_cyrillic_font(orig_img, orig_wtab)
    os.makedirs(r"D:\AI\ffta2-pc\build\font", exist_ok=True)
    open(r"D:\AI\ffta2-pc\build\font\UseMoji_image_cyr.bin", "wb").write(new_img)
    open(r"D:\AI\ffta2-pc\build\font\FontWidthTable_cyr.bin", "wb").write(new_wtab)
    save_preview(grids, r"D:\AI\ffta2-pc\build\font\cyrillic_font_preview.png")
    print(f"Built Cyrillic font! img={len(new_img)} bytes, wtab={len(new_wtab)} bytes, {len(CYRILLIC_ENCODE)} Cyrillic letters mapped.")

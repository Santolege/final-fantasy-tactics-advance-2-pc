import os
import struct
import sys
import ndspy.rom
from PIL import Image

sys.path.insert(0, r"D:\AI\ffta2-pc")
from tools_ffta2_inspect import Ffta2Archive

ROM_PATH = r"D:\Games\Emu\NDS\Final Fantasy Tactics A2 - Grimoire of the Rift (US).nds"

# Exact single-byte mapping for ALL 74 Russian + Ukrainian Cyrillic letters
# while preserving ALL 52 Latin letters (0x02..0x35) and keeping glyph count = 168 (0xA8)!
LATIN_SHARED = {
    "А": 0x02, "В": 0x03, "С": 0x04, "Е": 0x06, "Н": 0x09, "І": 0x0A,
    "К": 0x0C, "М": 0x0E, "О": 0x10, "Р": 0x11, "Т": 0x15, "Х": 0x19,
    "а": 0x1C, "с": 0x1E, "е": 0x20, "і": 0x24, "о": 0x2A, "р": 0x2B,
    "х": 0x33, "у": 0x34,
}

UNIQUE_CYRILLIC = list("БГДЁЖЗИЙЛПУФЦЧШЩЪЫЬЭЮЯЄЇҐбвгдёжзийклмнптфцчшщъыьэюяєїґ")
assert len(UNIQUE_CYRILLIC) == 54

FREE_SLOTS = list(range(0x36, 0x67)) + [0x82, 0x85, 0x8E, 0x93, 0x94]
assert len(FREE_SLOTS) == 54

CYRILLIC_ENCODE = dict(LATIN_SHARED)
for ch, code in zip(UNIQUE_CYRILLIC, FREE_SLOTS):
    CYRILLIC_ENCODE[ch] = code

# Hand-crafted 1px-stroke pixel bitmaps matching FFTA2's EXACT UseMoji_image.bin metrics:
# Grid is 12 rows tall (row 0 = screen y=2 .. row 11 = screen y=13, top_pad=2, bot_pad=2).
# - Original Latin uppercase (A, E, H, O): fill spans rows 2..9 (screen y=4..11, 8px cap-height).
# - Original Latin lowercase (a, e, o):    fill spans rows 4..9 (screen y=6..11, 6px x-height).
# - Original Latin descenders (p, y):      extend to row 11 (screen y=13).
# Every glyph below uses crisp 1-pixel-thin strokes ('#') so Cyrillic and Latin blend seamlessly!
GLYPH_BITMAPS = {
    # ================= UPPERCASE (rows 2..9, cap height = 8px) =================
    "Б": [
        ".....",
        ".....",
        "####.",
        "#....",
        "#....",
        "###..",
        "#..#.",
        "#..#.",
        "#..#.",
        "###..",
        ".....",
        ".....",
    ],
    "Г": [
        "....",
        "....",
        "####",
        "#...",
        "#...",
        "#...",
        "#...",
        "#...",
        "#...",
        "#...",
        "....",
        "....",
    ],
    "Д": [
        "......",
        "......",
        ".####.",
        ".#..#.",
        ".#..#.",
        ".#..#.",
        ".#..#.",
        ".#..#.",
        ".#..#.",
        "######",
        "#....#",
        "......",
    ],
    "Ё": [
        "#..#",
        "....",
        "####",
        "#...",
        "#...",
        "###.",
        "#...",
        "#...",
        "#...",
        "####",
        "....",
        "....",
    ],
    "Ж": [
        ".......",
        ".......",
        "#..#..#",
        "#..#..#",
        ".#.#.#.",
        "..###..",
        ".#.#.#.",
        "#..#..#",
        "#..#..#",
        "#..#..#",
        ".......",
        ".......",
    ],
    "З": [
        "....",
        "....",
        "###.",
        "...#",
        "...#",
        ".##.",
        "...#",
        "...#",
        "...#",
        "###.",
        "....",
        "....",
    ],
    "И": [
        ".....",
        ".....",
        "#...#",
        "#...#",
        "#..##",
        "#.#.#",
        "##..#",
        "#...#",
        "#...#",
        "#...#",
        ".....",
        ".....",
    ],
    "Й": [
        ".###.",
        ".....",
        "#...#",
        "#...#",
        "#..##",
        "#.#.#",
        "##..#",
        "#...#",
        "#...#",
        "#...#",
        ".....",
        ".....",
    ],
    "Л": [
        ".....",
        ".....",
        ".####",
        ".#..#",
        ".#..#",
        ".#..#",
        ".#..#",
        ".#..#",
        ".#..#",
        "#...#",
        ".....",
        ".....",
    ],
    "П": [
        ".....",
        ".....",
        "#####",
        "#...#",
        "#...#",
        "#...#",
        "#...#",
        "#...#",
        "#...#",
        "#...#",
        ".....",
        ".....",
    ],
    "У": [
        ".....",
        ".....",
        "#...#",
        "#...#",
        "#...#",
        ".#.#.",
        "..#..",
        "..#..",
        ".#...",
        "#....",
        ".....",
        ".....",
    ],
    "Ф": [
        ".......",
        ".......",
        "...#...",
        ".#####.",
        "#..#..#",
        "#..#..#",
        "#..#..#",
        ".#####.",
        "...#...",
        "...#...",
        ".......",
        ".......",
    ],
    "Ц": [
        "......",
        "......",
        "#...#.",
        "#...#.",
        "#...#.",
        "#...#.",
        "#...#.",
        "#...#.",
        "#...#.",
        "######",
        ".....#",
        "......",
    ],
    "Ч": [
        ".....",
        ".....",
        "#...#",
        "#...#",
        "#...#",
        ".####",
        "....#",
        "....#",
        "....#",
        "....#",
        ".....",
        ".....",
    ],
    "Ш": [
        ".......",
        ".......",
        "#..#..#",
        "#..#..#",
        "#..#..#",
        "#..#..#",
        "#..#..#",
        "#..#..#",
        "#..#..#",
        "#######",
        ".......",
        ".......",
    ],
    "Щ": [
        "........",
        "........",
        "#..#..#.",
        "#..#..#.",
        "#..#..#.",
        "#..#..#.",
        "#..#..#.",
        "#..#..#.",
        "#..#..#.",
        "########",
        ".......#",
        "........",
    ],
    "Ъ": [
        "......",
        "......",
        "##....",
        ".#....",
        ".#....",
        ".####.",
        ".#...#",
        ".#...#",
        ".#...#",
        ".####.",
        "......",
        "......",
    ],
    "Ы": [
        "......",
        "......",
        "#....#",
        "#....#",
        "#....#",
        "###..#",
        "#..#.#",
        "#..#.#",
        "#..#.#",
        "###..#",
        "......",
        "......",
    ],
    "Ь": [
        ".....",
        ".....",
        "#....",
        "#....",
        "#....",
        "####.",
        "#...#",
        "#...#",
        "#...#",
        "####.",
        ".....",
        ".....",
    ],
    "Э": [
        ".....",
        ".....",
        ".###.",
        "#...#",
        "....#",
        "..###",
        "....#",
        "....#",
        "#...#",
        ".###.",
        ".....",
        ".....",
    ],
    "Ю": [
        "......",
        "......",
        "#..##.",
        "#.#..#",
        "#.#..#",
        "###..#",
        "#.#..#",
        "#.#..#",
        "#.#..#",
        "#..##.",
        "......",
        "......",
    ],
    "Я": [
        ".....",
        ".....",
        ".####",
        "#...#",
        "#...#",
        ".####",
        "..#.#",
        ".#..#",
        "#...#",
        "#...#",
        ".....",
        ".....",
    ],
    "Є": [
        ".....",
        ".....",
        ".###.",
        "#...#",
        "#....",
        "###..",
        "#....",
        "#....",
        "#...#",
        ".###.",
        ".....",
        ".....",
    ],
    "Ї": [
        "#.#",
        "...",
        ".#.",
        ".#.",
        ".#.",
        ".#.",
        ".#.",
        ".#.",
        ".#.",
        ".#.",
        "...",
        "...",
    ],
    "Ґ": [
        "....",
        "...#",
        "####",
        "#...",
        "#...",
        "#...",
        "#...",
        "#...",
        "#...",
        "#...",
        "....",
        "....",
    ],

    # ================= LOWERCASE (rows 4..9, x-height = 6px) =================
    "б": [
        ".....",
        ".....",
        "..###",
        ".#...",
        "####.",
        "#...#",
        "#...#",
        "#...#",
        "#...#",
        ".###.",
        ".....",
        ".....",
    ],
    "в": [
        "....",
        "....",
        "....",
        "....",
        "###.",
        "#..#",
        "###.",
        "#..#",
        "#..#",
        "###.",
        "....",
        "....",
    ],
    "г": [
        "....",
        "....",
        "....",
        "....",
        "####",
        "#...",
        "#...",
        "#...",
        "#...",
        "#...",
        "....",
        "....",
    ],
    "д": [
        "......",
        "......",
        "......",
        "......",
        ".####.",
        ".#..#.",
        ".#..#.",
        ".#..#.",
        ".#..#.",
        "######",
        "#....#",
        "......",
    ],
    "ё": [
        "....",
        "....",
        "#..#",
        "....",
        ".##.",
        "#..#",
        "####",
        "#...",
        "#...",
        ".###",
        "....",
        "....",
    ],
    "ж": [
        ".......",
        ".......",
        ".......",
        ".......",
        "#..#..#",
        ".#.#.#.",
        "..###..",
        ".#.#.#.",
        "#..#..#",
        "#..#..#",
        ".......",
        ".......",
    ],
    "з": [
        "....",
        "....",
        "....",
        "....",
        "###.",
        "...#",
        ".##.",
        "...#",
        "...#",
        "###.",
        "....",
        "....",
    ],
    "и": [
        "....",
        "....",
        "....",
        "....",
        "#..#",
        "#..#",
        "#.##",
        "##.#",
        "#..#",
        "#..#",
        "....",
        "....",
    ],
    "й": [
        "....",
        "....",
        ".##.",
        "....",
        "#..#",
        "#..#",
        "#.##",
        "##.#",
        "#..#",
        "#..#",
        "....",
        "....",
    ],
    "к": [
        "....",
        "....",
        "....",
        "....",
        "#..#",
        "#.#.",
        "##..",
        "#.#.",
        "#..#",
        "#..#",
        "....",
        "....",
    ],
    "л": [
        ".....",
        ".....",
        ".....",
        ".....",
        ".####",
        ".#..#",
        ".#..#",
        ".#..#",
        ".#..#",
        "#...#",
        ".....",
        ".....",
    ],
    "м": [
        ".....",
        ".....",
        ".....",
        ".....",
        "#...#",
        "##.##",
        "#.#.#",
        "#...#",
        "#...#",
        "#...#",
        ".....",
        ".....",
    ],
    "н": [
        "....",
        "....",
        "....",
        "....",
        "#..#",
        "#..#",
        "####",
        "#..#",
        "#..#",
        "#..#",
        "....",
        "....",
    ],
    "п": [
        "....",
        "....",
        "....",
        "....",
        "####",
        "#..#",
        "#..#",
        "#..#",
        "#..#",
        "#..#",
        "....",
        "....",
    ],
    "т": [
        ".....",
        ".....",
        ".....",
        ".....",
        "#####",
        "..#..",
        "..#..",
        "..#..",
        "..#..",
        "..#..",
        ".....",
        ".....",
    ],
    "ф": [
        ".....",
        ".....",
        ".....",
        "..#..",
        ".###.",
        "#.#.#",
        "#.#.#",
        "#.#.#",
        ".###.",
        "..#..",
        "..#..",
        ".....",
    ],
    "ц": [
        ".....",
        ".....",
        ".....",
        ".....",
        "#..#.",
        "#..#.",
        "#..#.",
        "#..#.",
        "#..#.",
        "#####",
        "....#",
        ".....",
    ],
    "ч": [
        "....",
        "....",
        "....",
        "....",
        "#..#",
        "#..#",
        ".###",
        "...#",
        "...#",
        "...#",
        "....",
        "....",
    ],
    "ш": [
        ".......",
        ".......",
        ".......",
        ".......",
        "#..#..#",
        "#..#..#",
        "#..#..#",
        "#..#..#",
        "#..#..#",
        "#######",
        ".......",
        ".......",
    ],
    "щ": [
        "........",
        "........",
        "........",
        "........",
        "#..#..#.",
        "#..#..#.",
        "#..#..#.",
        "#..#..#.",
        "#..#..#.",
        "########",
        ".......#",
        "........",
    ],
    "ъ": [
        ".....",
        ".....",
        ".....",
        ".....",
        "##...",
        ".#...",
        ".###.",
        ".#..#",
        ".#..#",
        ".###.",
        ".....",
        ".....",
    ],
    "ы": [
        "......",
        "......",
        "......",
        "......",
        "#....#",
        "#....#",
        "###..#",
        "#..#.#",
        "#..#.#",
        "###..#",
        "......",
        "......",
    ],
    "ь": [
        "....",
        "....",
        "....",
        "....",
        "#...",
        "#...",
        "###.",
        "#..#",
        "#..#",
        "###.",
        "....",
        "....",
    ],
    "э": [
        "....",
        "....",
        "....",
        "....",
        "###.",
        "...#",
        ".###",
        "...#",
        "...#",
        "###.",
        "....",
        "....",
    ],
    "ю": [
        "......",
        "......",
        "......",
        "......",
        "#..##.",
        "#.#..#",
        "###..#",
        "#.#..#",
        "#.#..#",
        "#..##.",
        "......",
        "......",
    ],
    "я": [
        "....",
        "....",
        "....",
        "....",
        ".###",
        "#..#",
        ".###",
        ".#.#",
        "#..#",
        "#..#",
        "....",
        "....",
    ],
    "є": [
        "....",
        "....",
        "....",
        "....",
        ".###",
        "#...",
        "###.",
        "#...",
        "#...",
        ".###",
        "....",
        "....",
    ],
    "ї": [
        "...",
        "...",
        "#.#",
        "...",
        ".#.",
        ".#.",
        ".#.",
        ".#.",
        ".#.",
        ".#.",
        "...",
        "...",
    ],
    "ґ": [
        "....",
        "....",
        "....",
        "...#",
        "####",
        "#...",
        "#...",
        "#...",
        "#...",
        "#...",
        "....",
        "....",
    ],
}

assert set(GLYPH_BITMAPS.keys()) == set(UNIQUE_CYRILLIC)


def render_cyrillic_glyph_2bpp(ch: str, glyph_index: int):
    """Build an authentic 12-row x 16-col 2bpp glyph matching FFTA2's exact 1px-thin pixel font."""
    bmp = GLYPH_BITMAPS[ch]
    assert len(bmp) == 12
    gw = len(bmp[0])

    # Place glyph at x=1 (1px left margin for outline, matching original 'A'/'a'!)
    fill = [[0] * 16 for _ in range(12)]
    for y in range(12):
        for x in range(gw):
            if bmp[y][x] == "#":
                fill[y][x + 1] = 1

    # Advance width = glyph pixel width + 1 (matches original 'A'=5 for 4px, 'H'=6 for 5px, 'a'=5 for 4px)
    width = max(4, min(9, gw + 1))

    # Build 2bpp grid: 3 (#) = fill, 2 (:) = right/down drop shadow, 1 (.) = 8-neighbor soft outline
    grid = [[0] * 16 for _ in range(12)]
    for y in range(12):
        for x in range(16):
            if fill[y][x]:
                grid[y][x] = 3
    for y in range(12):
        for x in range(16):
            if grid[y][x] != 0:
                continue
            if (x > 0 and fill[y][x - 1]) or (y > 0 and fill[y - 1][x]):
                grid[y][x] = 2
            else:
                # 8-neighbor soft outline
                nbr = False
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        ny, nx = y + dy, x + dx
                        if 0 <= ny < 12 and 0 <= nx < 16 and fill[ny][nx]:
                            nbr = True
                            break
                    if nbr:
                        break
                if nbr:
                    grid[y][x] = 1

    # Header: byte_len = 52 (4 + 12*4), flags = 0x22 (top_pad=2, bot_pad=2), u16 glyph_index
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

    grids = []
    for ch, code in zip(UNIQUE_CYRILLIC, FREE_SLOTS):
        g_idx = code - 1
        g_bytes, g_w, grid = render_cyrillic_glyph_2bpp(ch, g_idx)
        glyph_blobs[g_idx] = g_bytes
        new_wtab[2 + g_idx] = g_w
        grids.append((ch, code, g_w, grid))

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


if __name__ == "__main__":
    rom = ndspy.rom.NintendoDSRom.fromFile(ROM_PATH)
    arc = Ffta2Archive(rom.getFileByName("master/pc.idx"), rom.getFileByName("master/pc.bin"))
    orig_img = arc.get_file("menu/font/UseMoji_image.bin")
    orig_wtab = arc.get_file("menu/font/FontWidthTable.bin")
    new_img, new_wtab, grids = build_cyrillic_font(orig_img, orig_wtab)

    # Render a real mixed-sentence preview using BOTH original Latin shared glyphs and our new Cyrillic glyphs!
    cnt = struct.unpack_from("<H", new_img, 0)[0]
    offs = [struct.unpack_from("<I", new_img, 2 + i * 4)[0] for i in range(cnt)] + [len(new_img)]
    sample_lines = [
        "Не поймите меня неправильно, я не",
        "помешан на домашней работе.",
        "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ",
        "абвгдеёжзийклмнопрстуфхцчшщъыьэюя",
        "ЄЇҐєїґ Введіть ім'я. Складність",
    ]
    im = Image.new("RGBA", (260, 100), (16, 18, 28, 255))
    px = im.load()
    pal = {1: (60, 65, 85, 255), 2: (10, 12, 18, 255), 3: (248, 245, 232, 255)}
    enc = {
        " ": 0x01, ",": 0x7E, ".": 0x7F, "'": 0x83,
        **{chr(ord("A") + i): 0x02 + i for i in range(26)},
        **{chr(ord("a") + i): 0x1C + i for i in range(26)},
        **CYRILLIC_ENCODE,
    }
    for li, line in enumerate(sample_lines):
        cx = 6
        cy = 4 + li * 18
        for ch in line:
            code = enc.get(ch, 0x01)
            if code == 0x01:
                cx += 4
                continue
            gi = code - 1
            blob = new_img[offs[gi]:offs[gi + 1]]
            blen, flags, _ = struct.unpack_from("<BBH", blob, 0)
            top_pad = flags >> 4
            rows = (blen - 4) // 4
            for r in range(rows):
                w32 = struct.unpack_from("<I", blob, 4 + r * 4)[0]
                for x in range(16):
                    v = (w32 >> (x * 2)) & 3
                    if v and 0 <= cx + x < 260 and 0 <= cy + top_pad + r < 100:
                        px[cx + x, cy + top_pad + r] = pal[v]
            cx += new_wtab[2 + gi]
    os.makedirs(r"D:\AI\ffta2-pc\build\font", exist_ok=True)
    im.resize((260 * 3, 100 * 3), Image.NEAREST).save(r"D:\AI\ffta2-pc\build\font\cyrillic_sentence_preview.png")
    print("Saved crisp 1px sentence preview: D:\\AI\\ffta2-pc\\build\\font\\cyrillic_sentence_preview.png")

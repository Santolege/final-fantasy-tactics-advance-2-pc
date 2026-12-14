import os
import struct
import sys
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, r"D:\AI\ffta2-pc")
from tools_ffta2_inspect import Ffta2Archive, unpack_idx_pak

FONT_BOLD = r"C:\Windows\Fonts\tahomabd.ttf"
FONT_REG = r"C:\Windows\Fonts\tahoma.ttf"


def decode_4bpp_grid(sf: bytes):
    """Decode a 32x32 4bpp tileset subfile into a 256x256 2D array of palette indices (0..15)."""
    w0, w1, w2, w3 = struct.unpack_from("<IIII", sf, 0)
    assert w2 == 4 and w3 == 32768
    data = sf[16:16 + w3]
    grid = [[0] * 256 for _ in range(256)]
    for t in range(1024):
        tx = (t % 32) * 8
        ty = (t // 32) * 8
        base = t * 32
        for y in range(8):
            row = grid[ty + y]
            rbase = base + y * 4
            for x in range(0, 8, 2):
                b = data[rbase + (x >> 1)]
                row[tx + x] = b & 0xF
                row[tx + x + 1] = (b >> 4) & 0xF
    return grid


def encode_4bpp_grid(orig_sf: bytes, grid) -> bytes:
    """Re-encode a 256x256 2D palette-index grid back into the exact 4bpp subfile format."""
    out = bytearray(orig_sf)
    for t in range(1024):
        tx = (t % 32) * 8
        ty = (t // 32) * 8
        base = 16 + t * 32
        for y in range(8):
            row = grid[ty + y]
            rbase = base + y * 4
            for x in range(0, 8, 2):
                lo = row[tx + x] & 0xF
                hi = row[tx + x + 1] & 0xF
                out[rbase + (x >> 1)] = lo | (hi << 4)
    return bytes(out)


def draw_label_on_grid(grid, x0, y0, x1, y1, text, fg_idx, bg_idx=None, outline_idx=None,
                       font_path=FONT_BOLD, font_size=9, align="center", y_nudge=0):
    """Clear rect (x0..x1, y0..y1) with bg_idx (if given, or sample top-left row) and draw crisp pixel text."""
    w = x1 - x0
    h = y1 - y0
    if bg_idx is not None:
        for y in range(y0, y1):
            for x in range(x0, x1):
                grid[y][x] = bg_idx

    # Shrink font size automatically if text is wider than box
    sz = font_size
    font = ImageFont.truetype(font_path, sz)
    while sz > 7:
        bbox = font.getbbox(text)
        tw = (bbox[2] - bbox[0]) if bbox else 0
        if tw <= w - 2:
            break
        sz -= 1
        font = ImageFont.truetype(font_path, sz)

    img = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(img)
    bbox = font.getbbox(text)
    if bbox:
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        if align == "center":
            tx = max(0, (w - tw) // 2) - bbox[0]
        elif align == "right":
            tx = max(0, w - tw - 2) - bbox[0]
        else:
            tx = 1 - bbox[0]
        ty = max(0, (h - th) // 2 + y_nudge) - bbox[1]
        d.text((tx, ty), text, font=font, fill=255)

    mask = [[1 if img.getpixel((x, y)) >= 90 else 0 for x in range(w)] for y in range(h)]

    if outline_idx is not None:
        for y in range(h):
            for x in range(w):
                if not mask[y][x]:
                    nbr = False
                    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        ny, nx = y + dy, x + dx
                        if 0 <= ny < h and 0 <= nx < w and mask[ny][nx]:
                            nbr = True
                            break
                    if nbr:
                        grid[y0 + y][x0 + x] = outline_idx

    for y in range(h):
        for x in range(w):
            if mask[y][x]:
                grid[y0 + y][x0 + x] = fg_idx


# All 56 job badges in nc_64 (4 columns x 14 rows, each cell 64x16)
JOBS_RU = [
    "Солдат", "Воин", "Паладин", "Боец",
    "Гладиатор", "Драгун", "Защитник", "Тамплиер",
    "Рыцарь-мугл", "Фехтовальщ.", "Маг клинка", "Берсерк",
    "Ланиста", "Викинг", "Раптор", "Разоритель",
    "Белый маг", "Чёрный маг", "Зелёный маг", "Маг времени",
    "Синий маг", "Красный маг", "Арканист", "Иллюзионист",
    "Алхимик", "Призыватель", "Провидец", "Стихийник",
    "Епископ", "Мудрец", "Геомант", "Бард",
    "Вор", "Ниндзя", "Белый монах", "Мастер монах",
    "Паривир", "Ассасин", "Трикстер", "Наследник",
    "Анимист", "Зверолов", "Рыц. чокобо", "Рейнджер",
    "Жонглёр", "Механик", "Учёный", "Лучник",
    "Охотник", "Снайпер", "Фузилёр", "Канонир",
    "Мушкетёр", "Неб. пират", "Танцор", "Агент",
]

JOBS_UK = [
    "Солдат", "Воїн", "Паладин", "Боєць",
    "Гладіатор", "Драгун", "Захисник", "Тамплієр",
    "Лицар-мугл", "Фехтувальн.", "Маг клинка", "Берсерк",
    "Ланіста", "Вікінг", "Раптор", "Руйнівник",
    "Білий маг", "Чорний маг", "Зелений маг", "Маг часу",
    "Синій маг", "Червоний маг", "Арканіст", "Ілюзіоніст",
    "Алхімік", "Прикликач", "Провидець", "Стихійник",
    "Єпископ", "Мудрець", "Геомант", "Бард",
    "Злодій", "Ніндзя", "Білий монах", "Майст. монах",
    "Паривір", "Асасин", "Трікстер", "Спадкоємець",
    "Аніміст", "Звіролов", "Лиц. чокобо", "Рейнджер",
    "Жонглер", "Механік", "Вчений", "Лучник",
    "Мисливець", "Снайпер", "Фузилер", "Канонір",
    "Мушкетер", "Неб. пірат", "Танцюрист", "Агент",
]


def localize_nc_pak(ncs: list, lang: str) -> list:
    """Return a modified copy of nc.pak subfiles with all 6 menu graphic tilesets translated."""
    out = list(ncs)
    is_ru = (lang == "ru")

    # 1. nc_64: All 56 Job Badges (4 cols x 14 rows, each 64x16)
    g64 = decode_4bpp_grid(out[64])
    # Sample pill interior color & text color from cell (0,0)
    bg64 = g64[4][4]
    fg64 = g64[6][19]  # dark text pixel inside "Soldier"
    jobs = JOBS_RU if is_ru else JOBS_UK
    for idx, label in enumerate(jobs):
        col = idx % 4
        row = idx // 4
        x0 = col * 64 + 3
        y0 = row * 16 + 2
        x1 = col * 64 + 61
        y1 = row * 16 + 13
        draw_label_on_grid(g64, x0, y0, x1, y1, label, fg_idx=fg64, bg_idx=bg64,
                           font_path=FONT_BOLD, font_size=9, align="center", y_nudge=-1)
    out[64] = encode_4bpp_grid(out[64], g64)

    # 2. nc_66: "HIGHLIGHTED JOBS CAN EQUIP THIS ITEM." (bottom bar around y=224..240)
    g66 = decode_4bpp_grid(out[66])
    bg66 = g66[224][2]
    fg66 = 1
    for y in range(224, 240):
        for x in range(16, 240):
            if g66[y][x] != bg66:
                fg66 = g66[y][x]
                break
    msg66 = "ВЫДЕЛЕННЫЕ ПРОФЕССИИ МОГУТ НАДЕТЬ ЭТО." if is_ru else "ВИДІЛЕНІ ПРОФЕСІЇ МОЖУТЬ ОДЯГНУТИ ЦЕ."
    draw_label_on_grid(g66, 4, 224, 252, 239, msg66, fg_idx=fg66, bg_idx=bg66,
                       font_path=FONT_BOLD, font_size=8, align="center")
    out[66] = encode_4bpp_grid(out[66], g66)

    # 3. nc_01: FORBIDDEN, PRIVILEGE, JUDGE-ABILITY, CLAN-ABILITY
    g01 = decode_4bpp_grid(out[1])
    # Clear and redraw each banner text cleanly using sampled colors
    draw_label_on_grid(g01, 32, 16, 110, 26, "ЗАПРЕТ" if is_ru else "ЗАБОРОНА",
                       fg_idx=g01[20][35], bg_idx=g01[17][95], font_size=9, align="left")
    draw_label_on_grid(g01, 32, 41, 110, 51, "ПРИВИЛЕГИЯ" if is_ru else "ПРИВІЛЕЙ",
                       fg_idx=g01[44][35], bg_idx=g01[41][95], font_size=8, align="left")
    draw_label_on_grid(g01, 16, 98, 96, 108, "УМЕНИЕ СУДЬИ" if is_ru else "УМІННЯ СУДДІ",
                       fg_idx=g01[102][25], bg_idx=g01[99][90], font_size=8, align="left")
    draw_label_on_grid(g01, 6, 118, 94, 130, "УМЕНИЕ КЛАНА" if is_ru else "УМІННЯ КЛАНУ",
                       fg_idx=g01[123][12], bg_idx=0, font_size=8, align="left")
    out[1] = encode_4bpp_grid(out[1], g01)

    # 4. nc_12: Clan Info & Talents screen
    g12 = decode_4bpp_grid(out[12])
    draw_label_on_grid(g12, 160, 21, 250, 33, "ТАЛАНТЫ КЛАНА" if is_ru else "ТАЛАНТИ КЛАНУ",
                       fg_idx=g12[26][168], bg_idx=g12[22][162], font_size=8, align="center")
    # Talents: Negotiation, Aptitude, Teamwork, Adaptability
    t_bg = g12[42][240]
    t_fg = g12[44][182]
    talents_ru = ["Переговоры", "Способность", "Команда", "Адаптация"]
    talents_uk = ["Переговори", "Здібність", "Команда", "Адаптація"]
    for i, lbl in enumerate(talents_ru if is_ru else talents_uk):
        ty = 40 + i * 24
        draw_label_on_grid(g12, 179, ty, 248, ty + 10, lbl, fg_idx=t_fg, bg_idx=t_bg,
                           font_path=FONT_BOLD, font_size=8, align="left")
    # Left side stats: Clan Members, Dispatched, Areas Controlled, Quests Accepted, Quests Completed
    draw_label_on_grid(g12, 24, 65, 102, 76, "Бойцы клана" if is_ru else "Бійці клану",
                       fg_idx=g12[70][28], bg_idx=g12[66][98], font_size=8, align="left")
    draw_label_on_grid(g12, 46, 82, 102, 93, "На задании" if is_ru else "На завданні",
                       fg_idx=g12[87][52], bg_idx=g12[83][98], font_size=8, align="left")
    left_bg = g12[108][96]
    left_fg = g12[112][28]
    left_ru = ["Контроль зон", "Принято кв.", "Выполнено"]
    left_uk = ["Контроль зон", "Прийнято кв.", "Виконано"]
    for i, lbl in enumerate(left_ru if is_ru else left_uk):
        ly = 106 + i * 16
        draw_label_on_grid(g12, 24, ly, 102, ly + 13, lbl, fg_idx=left_fg, bg_idx=left_bg,
                           font_size=8, align="left")
    out[12] = encode_4bpp_grid(out[12], g12)

    # 5. nc_38: Character Status labels (Lv., EXP., ITEM, Move..Resistance)
    g38 = decode_4bpp_grid(out[38])
    stat_ru = ["Ход", "Прыжок", "Уклон.", "Скорость", "Атака", "Защита", "Магия", "Сопрот."]
    stat_uk = ["Хід", "Стрибок", "Ухил.", "Швидк.", "Атака", "Захист", "Магія", "Опір"]
    for i, lbl in enumerate(stat_ru if is_ru else stat_uk):
        sy = 152 + i * 13
        bg_s = g38[sy + 2][4]
        fg_s = g38[sy + 6][64] if g38[sy + 6][64] != bg_s else 1
        draw_label_on_grid(g38, 12, sy, 70, sy + 12, lbl, fg_idx=fg_s, bg_idx=bg_s,
                           font_path=FONT_BOLD, font_size=8, align="right")
    draw_label_on_grid(g38, 92, 128, 128, 139, "ПРЕДМ." if is_ru else "ПРЕДМ.",
                       fg_idx=g38[132][98], bg_idx=g38[129][124], font_size=8, align="left")
    out[38] = encode_4bpp_grid(out[38], g38)

    # 6. nc_79: Auction screen (TOKEN LIST, START, ROUND, PASS, AREA, CLAN, PRIZE, CHAMP)
    g79 = decode_4bpp_grid(out[79])
    draw_label_on_grid(g79, 106, 41, 174, 53, "ЖЕТОНЫ" if is_ru else "ЖЕТОНИ",
                       fg_idx=g79[46][114], bg_idx=g79[42][108], font_size=8, align="center")
    draw_label_on_grid(g79, 10, 58, 52, 70, "РАУНД" if is_ru else "РАУНД",
                       fg_idx=g79[64][16], bg_idx=g79[59][48], font_size=8, align="center")
    draw_label_on_grid(g79, 126, 132, 170, 144, "ЗОНА" if is_ru else "ЗОНА",
                       fg_idx=g79[138][132], bg_idx=0, font_size=8, align="left")
    draw_label_on_grid(g79, 194, 132, 240, 144, "КЛАН" if is_ru else "КЛАН",
                       fg_idx=g79[138][200], bg_idx=0, font_size=8, align="left")
    draw_label_on_grid(g79, 126, 148, 170, 160, "ПРИЗ" if is_ru else "ПРИЗ",
                       fg_idx=g79[154][132], bg_idx=0, font_size=8, align="left")
    draw_label_on_grid(g79, 194, 148, 244, 160, "ЧЕМП." if is_ru else "ЧЕМП.",
                       fg_idx=g79[154][200], bg_idx=0, font_size=8, align="left")
    out[79] = encode_4bpp_grid(out[79], g79)

    return out


if __name__ == "__main__":
    import ndspy.rom
    rom = ndspy.rom.NintendoDSRom.fromFile(r"D:\Games\Emu\NDS\Final Fantasy Tactics A2 - Grimoire of the Rift (US).nds")
    arc = Ffta2Archive(rom.getFileByName("master/pc.idx"), rom.getFileByName("master/pc.bin"))
    ncs = unpack_idx_pak(arc.get_file("menu/nc_rom/us/nc_rom.idx"), arc.get_file("menu/nc_rom/us/nc.pak"))
    ru_ncs = localize_nc_pak(ncs, "ru")

    # Quick visual preview of nc_64 (all 56 Russian job badges!)
    pal_sf = ncs[63] if len(ncs[63]) == 544 else ncs[0]
    cols = [((struct.unpack_from("<H", pal_sf, 12 + i * 2)[0] & 31) * 255 // 31,
             ((struct.unpack_from("<H", pal_sf, 12 + i * 2)[0] >> 5) & 31) * 255 // 31,
             ((struct.unpack_from("<H", pal_sf, 12 + i * 2)[0] >> 10) & 31) * 255 // 31, 255)
            for i in range(16)]
    cols[0] = (0, 0, 0, 0)
    g64 = decode_4bpp_grid(ru_ncs[64])
    im = Image.new("RGBA", (256, 256), (255, 255, 255, 255))
    px = im.load()
    for y in range(256):
        for x in range(256):
            px[x, y] = cols[g64[y][x]]
    os.makedirs(r"D:\AI\ffta2-pc\build\nc_loc", exist_ok=True)
    im.save(r"D:\AI\ffta2-pc\build\nc_loc\nc_64_ru_preview.png")
    print("Saved Russian job badges preview: D:\\AI\\ffta2-pc\\build\\nc_loc\\nc_64_ru_preview.png")

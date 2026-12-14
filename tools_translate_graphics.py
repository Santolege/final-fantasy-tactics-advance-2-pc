import os
import struct
import sys
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, r"D:\AI\ffta2-pc")
from tools_ffta2_inspect import Ffta2Archive, unpack_idx_pak

FONT_BOLD = r"C:\Windows\Fonts\tahomabd.ttf"
FONT_REG = r"C:\Windows\Fonts\tahoma.ttf"
FONT_HAND = r"C:\Windows\Fonts\segoepr.ttf"
FONT_HANDB = r"C:\Windows\Fonts\segoeprb.ttf"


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


def _draw_a3i5_label(buf: bytearray, pix_off: int, img_w: int,
                     x0: int, y0: int, w: int, h: int, text: str,
                     fill_top: int, fill_bot: int, outline_byte: int, shadow_byte: int,
                     font_size: int = 12, align: str = "left", y_nudge: int = 0):
    """Clear rect in an A3I5 linear image with 0x1F (transparent) and render crisp Square-Enix-style outlined text."""
    for y in range(y0, y0 + h):
        row_off = pix_off + y * img_w
        for x in range(x0, x0 + w):
            buf[row_off + x] = 0x1F

    sz = font_size
    font = ImageFont.truetype(FONT_BOLD, sz)
    while sz > 8:
        bbox = font.getbbox(text)
        tw = (bbox[2] - bbox[0]) if bbox else 0
        if tw <= w - 4:
            break
        sz -= 1
        font = ImageFont.truetype(FONT_BOLD, sz)

    img = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(img)
    bbox = font.getbbox(text)
    if bbox:
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        if align == "center":
            tx = max(2, (w - tw) // 2) - bbox[0]
        else:
            tx = 2 - bbox[0]
        ty = max(1, (h - th) // 2 + y_nudge) - bbox[1]
        d.text((tx, ty), text, font=font, fill=255)

    mask = [[1 if img.getpixel((x, y)) >= 115 else 0 for x in range(w)] for y in range(h)]
    # Find vertical midpoint of active glyph pixels for authentic 2-tone fill
    ys = [y for y in range(h) if any(mask[y])]
    mid_y = (min(ys) + max(ys)) // 2 if ys else h // 2

    out_mask = [[0] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            if mask[y][x]:
                continue
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < h and 0 <= nx < w and mask[ny][nx]:
                        out_mask[y][x] = 1
                        break
                if out_mask[y][x]:
                    break

    for y in range(h):
        row_off = pix_off + (y0 + y) * img_w + x0
        for x in range(w):
            if mask[y][x]:
                buf[row_off + x] = fill_top if y <= mid_y else fill_bot
            elif out_mask[y][x]:
                buf[row_off + x] = outline_byte
            else:
                if (y > 0 and out_mask[y - 1][x]) or (x > 0 and out_mask[y][x - 1]):
                    buf[row_off + x] = shadow_byte


def localize_title_dst(orig_data: bytes, lang: str) -> bytes:
    """Localize menu/dst_bin/us/title_2_dst.bin (A3I5 256x233 title screen & difficulty buttons)."""
    is_ru = (lang == "ru")
    out = bytearray(orig_data)
    h0, w, h, nf = struct.unpack_from("<HHHH", out, 0)
    nrect, fmt = nf >> 8, nf & 0xFF
    assert w == 256 and h == 233 and fmt == 4, f"Unexpected title_2_dst header: {w}x{h} fmt={fmt}"
    pix_off = 8 + nrect * 8

    # Exact A3I5 bytes: (fill_top, fill_bot, black_outline, soft_shadow)
    SEL = ((7 << 5) | 11, (7 << 5) | 7,  (7 << 5) | 1, (3 << 5) | 1)   # Orange selected
    ACT = ((7 << 5) | 25, (7 << 5) | 22, (7 << 5) | 1, (3 << 5) | 1)   # Cyan active
    DIS = ((7 << 5) | 28, (7 << 5) | 28, (7 << 5) | 1, (3 << 5) | 1)   # Grey disabled
    HDR = ((7 << 5) | 31, (7 << 5) | 26, (7 << 5) | 1, (3 << 5) | 1)   # White header ("Difficulty")

    lbl_new  = "Новая игра"  if is_ru else "Нова гра"
    lbl_load = "Загрузить"   if is_ru else "Завантажити"
    lbl_cont = "Продолжить"  if is_ru else "Продовжити"
    lbl_trd  = "Обмен"       if is_ru else "Обмін"
    lbl_lang = "Язык"        if is_ru else "Мова"
    lbl_diff = "Сложность"   if is_ru else "Складність"
    lbl_norm = "Обычная"     if is_ru else "Звичайна"
    lbl_hard = "Сложная"     if is_ru else "Складна"

    items = [
        # (x0, y0, clear_w, draw_x_off, draw_w, h, text, style, font_size)
        # Main menu items have a 45px transparent left margin for the sword cursor!
        (0,   80, 128, 45, 83, 20, lbl_new,  SEL, 12),  # R[0] New Game (selected)
        (0,  100, 128, 45, 83, 20, lbl_new,  ACT, 12),  # R[4] New Game (active)
        (0,    0, 128, 45, 83, 20, lbl_new,  DIS, 12),  # R[8] New Game (disabled)
        (128, 60, 128, 45, 83, 20, lbl_load, SEL, 12),  # R[1] Load (selected)
        (128, 80, 128, 45, 83, 20, lbl_load, ACT, 12),  # R[5] Load (active)
        (128, 40, 128, 45, 83, 20, lbl_load, DIS, 12),  # R[9] Load (disabled)
        (0,   60, 128, 45, 83, 20, lbl_cont, SEL, 12),  # R[2] Continue (selected)
        (0,   20, 128, 45, 83, 20, lbl_cont, ACT, 12),  # R[6] Continue (active)
        (0,   40, 128, 45, 83, 20, lbl_cont, DIS, 12),  # R[10] Continue (disabled)
        # Language & Difficulty & Normal/Hard
        (128,153, 104,  0,104, 16, lbl_lang, ACT, 12),  # R[28] Language (active)
        (104,169, 104,  0,104, 16, lbl_lang, SEL, 12),  # R[29] Language (selected)
        (0,  169, 104,  0,104, 16, lbl_lang, DIS, 12),  # R[30] Language (disabled)
        (14, 153, 114,  0,114, 16, lbl_diff, HDR, 12),  # R[14] Difficulty (keep white box at x=0..13)
        (128,201,  64,  6, 58, 16, lbl_norm, ACT, 11),  # R[15] Normal (active)
        (64, 201,  64,  6, 58, 16, lbl_norm, SEL, 11),  # R[16] Normal (selected)
        (0,  201,  64,  6, 58, 16, lbl_hard, ACT, 11),  # R[17] Hard (active)
        (192,201,  64,  6, 58, 16, lbl_hard, SEL, 11),  # R[18] Hard (selected)
    ]
    for x0, y0, cw, dx, dw, rh, text, (ft, fb, ob, sb), fsz in items:
        for y in range(y0, y0 + rh):
            row_off = pix_off + y * w
            for x in range(x0, x0 + cw):
                out[row_off + x] = 0x1F
        _draw_a3i5_label(out, pix_off, w, x0 + dx, y0, dw, rh, text, ft, fb, ob, sb, font_size=fsz, align="left")

    # Trade + DS icon: preserve DS icon (orig rel_x=77..96) shifted right by +14px to rel_x=91..110!
    for y0, (ft, fb, ob, sb) in [(100, SEL), (0, ACT), (20, DIS)]:
        icon = [[out[pix_off + (y0 + y) * w + (128 + 77 + x)] for x in range(20)] for y in range(20)]
        for y in range(y0, y0 + 20):
            row_off = pix_off + y * w
            for x in range(128, 256):
                out[row_off + x] = 0x1F
        _draw_a3i5_label(out, pix_off, w, 128 + 45, y0, 44, 20, lbl_trd, ft, fb, ob, sb, font_size=12, align="left")
        for y in range(20):
            row_off = pix_off + (y0 + y) * w + 128 + 91
            for x in range(20):
                out[row_off + x] = icon[y][x]
    return bytes(out)


def localize_name_dst(orig_data: bytes, lang: str) -> bytes:
    """Localize menu/dst_bin/us/name_dst.bin (linear 4bpp 128x181: Delete & Done buttons)."""
    is_ru = (lang == "ru")
    out = bytearray(orig_data)
    h0, w, h, nf = struct.unpack_from("<HHHH", out, 0)
    nrect, fmt = nf >> 8, nf & 0xFF
    assert w == 128 and h == 181 and fmt == 1, f"Unexpected name_dst header: {w}x{h} fmt={fmt}"
    pix_off = 8 + nrect * 8

    # Decode linear 4bpp to 2D grid
    grid = [[0] * w for _ in range(h)]
    for y in range(h):
        row_off = pix_off + (y * w) // 2
        for x in range(0, w, 2):
            b = out[row_off + (x >> 1)]
            grid[y][x] = b & 0xF
            grid[y][x + 1] = (b >> 4) & 0xF

    # N[16] (16,72,46,28) = (B) Delete -> redraw lower label area (18..60, 88..98), keep (B) icon above!
    # N[17] (62,72,46,28) = (X) Done   -> redraw lower label area (64..106, 88..98), keep (X) icon above!
    lbl_del  = "Стереть" if is_ru else "Стерти"
    lbl_done = "Готово"
    draw_label_on_grid(grid, 18, 88, 60, 98, lbl_del,  fg_idx=13, bg_idx=15, outline_idx=9,
                       font_path=FONT_REG, font_size=9, align="center")
    draw_label_on_grid(grid, 64, 88, 106, 98, lbl_done, fg_idx=13, bg_idx=15, outline_idx=9,
                       font_path=FONT_REG, font_size=9, align="center")

    # Re-encode linear 4bpp
    for y in range(h):
        row_off = pix_off + (y * w) // 2
        for x in range(0, w, 2):
            out[row_off + (x >> 1)] = (grid[y][x] & 0xF) | ((grid[y][x + 1] & 0xF) << 4)
    return bytes(out)


def localize_cha_make_8bit(orig_data: bytes, lang: str) -> bytes:
    """Localize menu/dst_bin/us/cha_make_8bit_dst.bin ('My Summer Vacation' notebook header)."""
    is_ru = (lang == "ru")
    out = bytearray(orig_data)
    h0, w, h, nf = struct.unpack_from("<HHHH", out, 0)
    nrect, fmt = nf >> 8, nf & 0xFF
    assert w == 256 and h == 192 and fmt == 2
    pix_off = 8 + nrect * 8

    # Erase English "My Summer Vacation" (x=24..232, y=33..63) and redraw crisp clean underline at y=58!
    for y in range(33, 64):
        row_off = pix_off + y * w
        for x in range(22, 234):
            out[row_off + x] = 168  # exact parchment paper index
    # Clean horizontal brown underline (matches original notebook line with zero stray dots)
    for x in range(22, 234):
        out[pix_off + 58 * w + x] = 235

    title = "Мои летние каникулы" if is_ru else "Мої літні канікули"
    fp = FONT_HANDB if os.path.exists(FONT_HANDB) else FONT_BOLD
    sz = 16
    font = ImageFont.truetype(fp, sz)
    while sz > 10:
        bb = font.getbbox(title)
        if bb and (bb[2] - bb[0]) <= 202:
            break
        sz -= 1
        font = ImageFont.truetype(fp, sz)

    img = Image.new("L", (208, 24), 0)
    d = ImageDraw.Draw(img)
    bb = font.getbbox(title)
    if bb:
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        d.text(((208 - tw) // 2 - bb[0], (23 - th) // 2 - bb[1]), title, font=font, fill=255)
    for y in range(23):
        row_off = pix_off + (34 + y) * w + 24
        for x in range(208):
            v = img.getpixel((x, y))
            if v >= 145:
                out[row_off + x] = 235  # rich reddish-brown header ink
            elif v >= 70:
                out[row_off + x] = 240  # soft anti-alias blend
    return bytes(out)


def localize_cha_make_4bit(orig_data: bytes, lang: str, clean_8bit_data: bytes = None) -> bytes:
    """Localize menu/dst_bin/us/cha_make_4bit_dst.bin (all 3 Summer Vacation quiz pages).
       Uses clean_8bit_data (cha_make_8bit_dst.bin) at dy=31 to restore 100% spotless paper & girl doodle!"""
    is_ru = (lang == "ru")
    out = bytearray(orig_data)
    h0, w, h, nf = struct.unpack_from("<HHHH", out, 0)
    nrect, fmt = nf >> 8, nf & 0xFF
    assert w == 256 and h == 456 and fmt == 1
    pix_off = 8 + nrect * 8

    # Build palette nearest-match LUT from cha_make_8bit -> cha_make_4bit (indices 6..15 = paper & doodle!)
    clean_bg = None
    if clean_8bit_data is not None:
        h08, w8, h8, nf8 = struct.unpack_from("<HHHH", clean_8bit_data, 0)
        p8 = 8 + (nf8 >> 8) * 8
        pal8_off = len(clean_8bit_data) - h08
        pal8 = [((struct.unpack_from("<H", clean_8bit_data, pal8_off + i * 2)[0] & 31) * 8,
                 ((struct.unpack_from("<H", clean_8bit_data, pal8_off + i * 2)[0] >> 5) & 31) * 8,
                 ((struct.unpack_from("<H", clean_8bit_data, pal8_off + i * 2)[0] >> 10) & 31) * 8)
                for i in range(h08 // 2)]
        pal4_off = len(out) - h0
        pal4 = [((struct.unpack_from("<H", out, pal4_off + i * 2)[0] & 31) * 8,
                 ((struct.unpack_from("<H", out, pal4_off + i * 2)[0] >> 5) & 31) * 8,
                 ((struct.unpack_from("<H", out, pal4_off + i * 2)[0] >> 10) & 31) * 8)
                for i in range(h0 // 2)]
        # Map each 8bit palette index to closest 4bit paper/doodle index (6..15)
        lut = [10] * len(pal8)
        for i, (r, g, b) in enumerate(pal8):
            best = (1e18, 10)
            for j in range(6, len(pal4)):
                r4, g4, b4 = pal4[j]
                d2 = (r - r4) ** 2 + (g - g4) ** 2 + (b - b4) ** 2
                if d2 < best[0]:
                    best = (d2, j)
            lut[i] = best[1]
        clean_bg = [[lut[clean_8bit_data[p8 + y * w8 + x]] for x in range(w8)] for y in range(h8)]

    grid = [[0] * w for _ in range(h)]
    for y in range(h):
        row_off = pix_off + (y * w) // 2
        for x in range(0, w, 2):
            b = out[row_off + (x >> 1)]
            grid[y][x] = b & 0xF
            grid[y][x + 1] = (b >> 4) & 0xF

    if is_ru:
        pages = [
            (304, "1. Этим летом я собираюсь...", [
                "Гулять с друзьями!",
                "Играть в игры без остановки!",
                "Готовиться к новому году!",
            ]),
            (152, "2. Моя цель на это лето...", [
                "Проплыть полмили!",
                "Прокачать воина до 75 ур.!",
                "Выучить иностранный язык!",
            ]),
            (0, "3. В новом году обещаю не...", [
                "Плохо вести себя в классе.",
                "Просыпать по утрам.",
                "Давать псу есть домашку.",
            ]),
        ]
    else:
        pages = [
            (304, "1. Цього літа я збираюся...", [
                "Гуляти з друзями!",
                "Грати в ігри без зупинки!",
                "Готуватися до нового року!",
            ]),
            (152, "2. Моя мета на це літо...", [
                "Проплисти півмилі!",
                "Прокачати воїна до 75 рів.!",
                "Вивчити іноземну мову!",
            ]),
            (0, "3. У новому році обіцяю не...", [
                "Погано поводитися в класі.",
                "Просипати вранці.",
                "Давати псу їсти домашку.",
            ]),
        ]

    fp_q = FONT_HANDB if os.path.exists(FONT_HANDB) else FONT_BOLD
    fp_a = FONT_HAND if os.path.exists(FONT_HAND) else FONT_REG

    def draw_ink(y_base, x0, y_local, bw, bh, text, fp, max_sz):
        # Restore 100% spotless paper + girl doodle from cha_make_8bit (dy=31) for every non-transparent pixel!
        for dy_i in range(bh):
            gy = y_base + y_local + dy_i
            src_y = min(191, max(0, y_local + dy_i + 31))
            for dx_i in range(bw):
                gx = x0 + dx_i
                if grid[gy][gx] != 0:
                    grid[gy][gx] = clean_bg[src_y][gx] if clean_bg is not None else 10
        sz = max_sz
        font = ImageFont.truetype(fp, sz)
        while sz > 8:
            bb = font.getbbox(text)
            if bb and (bb[2] - bb[0]) <= bw - 4:
                break
            sz -= 1
            font = ImageFont.truetype(fp, sz)
        img = Image.new("L", (bw, bh), 0)
        d = ImageDraw.Draw(img)
        bb = font.getbbox(text)
        if bb:
            th = bb[3] - bb[1]
            d.text((2 - bb[0], max(0, (bh - th) // 2) - bb[1]), text, font=font, fill=255)
        for dy_i in range(bh):
            gy = y_base + y_local + dy_i
            for dx_i in range(bw):
                gx = x0 + dx_i
                if grid[gy][gx] == 0:
                    continue
                v = img.getpixel((dx_i, dy_i))
                if v >= 145:
                    grid[gy][gx] = 1
                elif v >= 75:
                    grid[gy][gx] = 4

    for y_base, q_text, answers in pages:
        # Question header: x=14..248, y_local=28..64 (full clean restore!)
        draw_ink(y_base, 14, 28, 234, 36, q_text, fp_q, 13)
        # 3 answers right of checkboxes (checkboxes at x=28..48 stay untouched!)
        for ai, ans in enumerate(answers):
            draw_ink(y_base, 50, 68 + ai * 24, 184, 24, ans, fp_a, 12)

    for y in range(h):
        row_off = pix_off + (y * w) // 2
        for x in range(0, w, 2):
            out[row_off + (x >> 1)] = (grid[y][x] & 0xF) | ((grid[y][x + 1] & 0xF) << 4)
    return bytes(out)


def localize_battle_clear(orig_data: bytes, lang: str) -> bytes:
    """Localize menu/dst_bin/us/battle_clear_dst.bin (FAILED / COMPLETE! battle result banners)."""
    is_ru = (lang == "ru")
    out = bytearray(orig_data)
    h0, w, h, nf = struct.unpack_from("<HHHH", out, 0)
    nrect, fmt = nf >> 8, nf & 0xFF
    if not (w == 256 and h == 64 and fmt == 4):
        return orig_data
    pix_off = 8 + nrect * 8
    # Sample background band bytes at x=10 for each row y=0..63 so we keep the exact red/orange stripes!
    bg_rows = [out[pix_off + y * w + 10] for y in range(64)]

    def draw_banner(y0, text, fill_b, shad_b):
        for y in range(y0 + 3, y0 + 29):
            row_off = pix_off + y * w
            for x in range(32, 224):
                out[row_off + x] = bg_rows[y]
        font = ImageFont.truetype(FONT_BOLD, 20)
        img = Image.new("L", (192, 26), 0)
        d = ImageDraw.Draw(img)
        bb = font.getbbox(text)
        if bb:
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            d.text(((192 - tw) // 2 - bb[0], (26 - th) // 2 - bb[1]), text, font=font, fill=255)
        for y in range(26):
            row_off = pix_off + (y0 + 3 + y) * w + 32
            for x in range(192):
                if img.getpixel((x, y)) >= 120:
                    out[row_off + x] = fill_b
                elif y > 0 and x > 0 and img.getpixel((x - 1, y - 1)) >= 120:
                    out[row_off + x] = shad_b

    # Sample brightest pixel & darkest pixel in top & bottom halves
    top_fill = max((out[pix_off + y * w + x] for y in range(6, 26) for x in range(85, 170) if (out[pix_off + y * w + x] >> 5) == 7), default=0xFF)
    bot_fill = max((out[pix_off + y * w + x] for y in range(38, 58) for x in range(60, 196) if (out[pix_off + y * w + x] >> 5) == 7), default=0xFF)
    draw_banner(0, "ПРОВАЛ", top_fill, (7 << 5) | 1)
    draw_banner(32, "ПОБЕДА!" if is_ru else "ПЕРЕМОГА!", bot_fill, (7 << 5) | 1)
    return bytes(out)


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

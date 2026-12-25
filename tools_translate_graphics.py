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

    # 2. nc_66: All 56 unselected/greyed Job Badges + "HIGHLIGHTED JOBS CAN EQUIP THIS ITEM."
    g66 = decode_4bpp_grid(out[66])
    bg66_pill = g66[4][4]
    fg66_pill = 7
    for idx, label in enumerate(jobs):
        col = idx % 4
        row = idx // 4
        x0 = col * 64 + 3
        y0 = row * 16 + 2
        x1 = col * 64 + 61
        y1 = row * 16 + 13
        draw_label_on_grid(g66, x0, y0, x1, y1, label, fg_idx=fg66_pill, bg_idx=bg66_pill,
                           font_path=FONT_BOLD, font_size=9, align="center", y_nudge=-1)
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
    # Auction countdown bars (preserve decorative background stripe & dynamic number slots!)
    def _erase_indices(grid, x0, y0, x1, y1, bad_set):
        for y in range(y0, y1):
            for x in range(x0, x1):
                if grid[y][x] in bad_set:
                    # Copy from nearest clean pixel above/below on the same column
                    rep = None
                    for d in range(1, 12):
                        if y - d >= 0 and grid[y - d][x] not in bad_set:
                            rep = grid[y - d][x]; break
                        if y + d < len(grid) and grid[y + d][x] not in bad_set:
                            rep = grid[y + d][x]; break
                    grid[y][x] = rep if rep is not None else 10
    _erase_indices(g12, 44, 193, 114, 203, {3, 14})
    _erase_indices(g12, 130, 193, 170, 203, {3, 14})
    _erase_indices(g12, 62, 208, 178, 219, {3, 14})
    draw_label_on_grid(g12, 44, 193, 114, 203, "Конец через" if is_ru else "Кінець за",
                       fg_idx=14, bg_idx=None, outline_idx=3, font_size=8, align="right")
    draw_label_on_grid(g12, 132, 193, 168, 203, "дн.",
                       fg_idx=14, bg_idx=None, outline_idx=3, font_size=8, align="left")
    draw_label_on_grid(g12, 64, 208, 178, 219, "дн. до нов. аукциона." if is_ru else "дн. до нов. аукціону.",
                       fg_idx=14, bg_idx=None, outline_idx=3, font_size=8, align="left")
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
    # PASS button (x=60..84, y=56..68) & START button (x=206..244, y=42..54)
    for y in range(56, 68):
        for x in range(60, 84):
            g79[y][x] = 13 if 62 <= x <= 81 else 1
    draw_label_on_grid(g79, 60, 56, 84, 68, "ПАС",
                       fg_idx=10, bg_idx=None, outline_idx=2, font_size=8, align="center")
    draw_label_on_grid(g79, 206, 42, 244, 54, "СТАРТ",
                       fg_idx=10, bg_idx=11, outline_idx=2, font_size=8, align="center")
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


def _decode_dst_4bpp(data: bytes):
    h0, w, h, nf = struct.unpack_from("<HHHH", data, 0)
    nrect, fmt = nf >> 8, nf & 0xFF
    assert fmt == 1, f"Expected fmt=1 4bpp, got fmt={fmt}"
    pix_off = 8 + nrect * 8
    grid = [[0] * w for _ in range(h)]
    for y in range(h):
        ro = pix_off + (y * w) // 2
        for x in range(0, w, 2):
            b = data[ro + (x >> 1)]
            grid[y][x] = b & 0xF
            grid[y][x + 1] = (b >> 4) & 0xF
    return bytearray(data), pix_off, w, h, grid


def _encode_dst_4bpp(out: bytearray, pix_off: int, w: int, h: int, grid) -> bytes:
    for y in range(h):
        ro = pix_off + (y * w) // 2
        for x in range(0, w, 2):
            out[ro + (x >> 1)] = (grid[y][x] & 0xF) | ((grid[y][x + 1] & 0xF) << 4)
    return bytes(out)


def _draw_label_8conn(grid, x0, y0, w, h, text, fg_idx, bg_idx=0, outline_idx=None,
                      shadow_idx=None, font_path=FONT_BOLD, font_size=10, align="left", y_nudge=0):
    """Draw crisp pixel text with full 8-connected outline (matches Square Enix DST headers)."""
    if bg_idx is not None:
        for y in range(y0, y0 + h):
            for x in range(x0, x0 + w):
                grid[y][x] = bg_idx

    sz = font_size
    font = ImageFont.truetype(font_path, sz)
    pad = 3 if outline_idx is not None else 1
    while sz > 6:
        bb = font.getbbox(text)
        tw = (bb[2] - bb[0]) if bb else 0
        if tw <= w - pad:
            break
        sz -= 1
        font = ImageFont.truetype(font_path, sz)

    img = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(img)
    bb = font.getbbox(text)
    if bb:
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        if align == "center":
            tx = max(1, (w - tw) // 2) - bb[0]
        elif align == "right":
            tx = max(1, w - tw - 2) - bb[0]
        else:
            tx = 1 - bb[0]
        ty = max(1 if outline_idx is not None else 0, (h - th) // 2 + y_nudge) - bb[1]
        d.text((tx, ty), text, font=font, fill=255)

    mask = [[1 if img.getpixel((x, y)) >= 100 else 0 for x in range(w)] for y in range(h)]

    if outline_idx is not None:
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
                            grid[y0 + y][x0 + x] = outline_idx
                            break
                    else:
                        continue
                    break

    if shadow_idx is not None:
        for y in range(1, h):
            for x in range(1, w):
                if not mask[y][x] and mask[y - 1][x - 1]:
                    grid[y0 + y][x0 + x] = shadow_idx

    for y in range(h):
        for x in range(w):
            if mask[y][x]:
                grid[y0 + y][x0 + x] = fg_idx


def localize_win_title_dst(orig_data: bytes, lang: str) -> bytes:
    """Localize menu/dst_bin/us/win_title_dst.bin (2bpp 256x36: all 10 major menu window headers)."""
    is_ru = (lang == "ru")
    out = bytearray(orig_data)
    h0, w, h, nf = struct.unpack_from("<HHHH", out, 0)
    nrect, fmt = nf >> 8, nf & 0xFF
    if not (w == 256 and h == 36 and fmt == 0):
        return orig_data
    pix_off = 8 + nrect * 8

    grid = [[0] * w for _ in range(h)]
    for y in range(h):
        ro = pix_off + (y * w) // 4
        for x in range(0, w, 4):
            b = out[ro + (x >> 2)]
            grid[y][x] = b & 3
            grid[y][x + 1] = (b >> 2) & 3
            grid[y][x + 2] = (b >> 4) & 3
            grid[y][x + 3] = (b >> 6) & 3

    headers = [
        (0,   0, 80, 12, "АУКЦИОН"   if is_ru else "АУКЦІОН"),
        (80,  0, 72, 12, "НАСТРОЙКИ" if is_ru else "ОПЦІЇ"),
        (152, 0, 72, 12, "СУДЬЯ"     if is_ru else "СУДДЯ"),
        (0,  12, 64, 12, "ТАВЕРНА"   if is_ru else "ТАВЕРНА"),
        (64, 12, 64, 12, "КЛАН"      if is_ru else "КЛАН"),
        (128,12, 64, 12, "МАГАЗИН"   if is_ru else "КРАМНИЦЯ"),
        (192,12, 64, 12, "ОТРЯД"     if is_ru else "ЗАГІН"),
        (0,  24, 64, 12, "СОРТИР."   if is_ru else "СОРТУВ."),
        (64, 24, 64, 12, "МЕНЮ"      if is_ru else "МЕНЮ"),
        (128,24, 64, 12, "КОМАНДЫ"   if is_ru else "КОМАНДИ"),
    ]
    for x0, y0, rw, rh, lbl in headers:
        _draw_label_8conn(grid, x0, y0, rw, rh, lbl, fg_idx=1, bg_idx=0, outline_idx=2,
                          font_path=FONT_BOLD, font_size=9, align="left")

    for y in range(h):
        ro = pix_off + (y * w) // 4
        for x in range(0, w, 4):
            out[ro + (x >> 2)] = (
                (grid[y][x] & 3)
                | ((grid[y][x + 1] & 3) << 2)
                | ((grid[y][x + 2] & 3) << 4)
                | ((grid[y][x + 3] & 3) << 6)
            )
    return bytes(out)


def localize_save_load_dst(orig_data: bytes, lang: str) -> bytes:
    """Localize menu/dst_bin/us/Save_Load_dst.bin (128x139 4bpp: Save/Load slot card labels)."""
    is_ru = (lang == "ru")
    out, pix_off, w, h, grid = _decode_dst_4bpp(orig_data)
    _draw_label_8conn(grid, 0,  68, 72, 16, "Пройдено зад." if is_ru else "Пройдено завд.",
                      fg_idx=15, bg_idx=0, outline_idx=14, font_size=8, align="left")
    _draw_label_8conn(grid, 0, 100, 64, 16, "Бойцов клана" if is_ru else "Бійців клану",
                      fg_idx=15, bg_idx=0, outline_idx=14, font_size=8, align="left")
    _draw_label_8conn(grid, 72, 68, 40, 10, "Сложн." if is_ru else "Складн.",
                      fg_idx=9, bg_idx=0, outline_idx=10, font_size=8, align="left")
    _draw_label_8conn(grid, 70, 84, 40, 10, "Обычн." if is_ru else "Звич.",
                      fg_idx=5, bg_idx=0, outline_idx=2, font_size=8, align="left")
    _draw_label_8conn(grid, 0, 116, 88, 14, "ИГРА ПРОЙДЕНА!" if is_ru else "ГРУ ПРОЙДЕНО!",
                      fg_idx=12, bg_idx=0, outline_idx=1, font_size=8, align="left")
    _draw_label_8conn(grid, 48, 130, 64, 6, "СЛОТ",
                      fg_idx=7, bg_idx=0, outline_idx=None, font_size=6, align="center")
    return _encode_dst_4bpp(out, pix_off, w, h, grid)


def localize_shop_menu_dst(orig_data: bytes, lang: str) -> bytes:
    """Localize menu/dst_bin/us/shop_menu_dst.bin (128x202 4bpp: Shop & Bazaar column headers)."""
    is_ru = (lang == "ru")
    out, pix_off, w, h, grid = _decode_dst_4bpp(orig_data)
    items = [
        (16,  72, 72, 16, "РАЗРЯД"  if is_ru else "РОЗРЯД",  "center"),
        (88,  72, 40, 16, "ПРЕДМ.",                           "center"),
        (0,   96, 72, 16, "БАЗАР",                            "left"),
        (72,  96, 48, 16, "НАДЕТО"  if is_ru else "ОДЯГН.",  "center"),
        (0,  112, 40, 16, "ИТОГО"   if is_ru else "РАЗОМ",   "left"),
        (40, 112, 40, 16, "КОЛ."    if is_ru else "КІЛЬК.",  "left"),
        (80, 112, 40, 16, "РАНГ",                             "center"),
        (0,  128, 40, 16, "ЕСТЬ"    if is_ru else "МАЄМО",   "left"),
        (40, 128, 40, 16, "ЦЕНА"    if is_ru else "ЦІНА",    "left"),
    ]
    for x0, y0, rw, rh, lbl, al in items:
        _draw_label_8conn(grid, x0, y0, rw, rh, lbl, fg_idx=2, bg_idx=0, outline_idx=1,
                          font_size=9, align=al)
    return _encode_dst_4bpp(out, pix_off, w, h, grid)


def localize_pub_pubmenu_dst(orig_data: bytes, lang: str) -> bytes:
    """Localize menu/dst_bin/us/pub_pubmenu_dst.bin (128x223 4bpp: Pub, Quests, Rumors, Notices)."""
    is_ru = (lang == "ru")
    out, pix_off, w, h, grid = _decode_dst_4bpp(orig_data)
    teal_items = [
        (28,  24, 80, 16, "Новости"   if is_ru else "Новини",    "left"),
        (0,   41, 80, 16, "ПОРУЧЕНИЕ" if is_ru else "ДОРУЧЕННЯ", "left"),
        (80,  41, 40, 16, "ВЗНОС"     if is_ru else "ВНЕСОК",    "center"),
        (0,   57, 80, 16, "Испытания" if is_ru else "Випробув.", "left"),
        (0,   73, 80, 16, "ЗАДАНИЕ"   if is_ru else "ЗАВДАННЯ",  "left"),
        (80,  73, 40, 16, "РАНГ",                                "center"),
        (0,   89, 80, 16, "Слухи"     if is_ru else "Чутки",     "left"),
        (80,  89, 40, 16, "ДНИ"       if is_ru else "ДНІ",       "center"),
        (0,  137, 32, 16, "ДНИ"       if is_ru else "ДНІ",       "center"),
        (56, 137, 24, 16, "Гил"       if is_ru else "Гіл",       "center"),
    ]
    for x0, y0, rw, rh, lbl, al in teal_items:
        _draw_label_8conn(grid, x0, y0, rw, rh, lbl, fg_idx=2, bg_idx=0, outline_idx=1,
                          font_size=9, align=al)

    orange_items = [
        (0,  105, 64, 16, "Адаптация"  if is_ru else "Адаптація"),
        (64, 105, 64, 16, "Команда"),
        (0,  121, 64, 16, "Талант"     if is_ru else "Хист"),
        (64, 121, 64, 16, "Переговоры" if is_ru else "Переговори"),
    ]
    for x0, y0, rw, rh, lbl in orange_items:
        _draw_label_8conn(grid, x0, y0, rw, rh, lbl, fg_idx=3, bg_idx=0, outline_idx=13,
                          font_size=8, align="left")

    # Bottom white bars: PAGE (x=55..88, y=185..198) & PREVIOUS/NEXT (x=32..105, y=199..212)
    for y in range(185, 198):
        bg_c = grid[y][25]
        for x in range(55, 89):
            grid[y][x] = bg_c
    _draw_label_8conn(grid, 55, 185, 34, 13, "СТР." if is_ru else "СТОР.",
                      fg_idx=7, bg_idx=None, outline_idx=1, font_size=8, align="center")

    for y in range(199, 212):
        bg_c = grid[y][12]
        for x in range(30, 105):
            grid[y][x] = bg_c
    _draw_label_8conn(grid, 30, 199, 75, 13, "ПРЕД./СЛЕД." if is_ru else "ПОПЕР./НАСТ.",
                      fg_idx=7, bg_idx=None, outline_idx=1, font_size=8, align="center")
    return _encode_dst_4bpp(out, pix_off, w, h, grid)


def localize_pub_pubmenu_2_dst(orig_data: bytes, lang: str) -> bytes:
    """Localize menu/dst_bin/us/pub_pubmenu_2_dst.bin (512x19 4bpp: 5 metallic status pills)."""
    is_ru = (lang == "ru")
    out, pix_off, w, h, grid = _decode_dst_4bpp(orig_data)
    pills = [
        (20,  "Принято"   if is_ru else "Прийнято",  3, None),
        (108, "Отправл."  if is_ru else "Відправл.", 13, None),
        (196, "Готово"    if is_ru else "Виконано",  13, 8),
        (284, "Недоступ." if is_ru else "Недоступ.", 9,  1),
        (372, "Доступно",                            3, 10),
    ]
    for x0, lbl, fg, out_c in pills:
        # Preserve metallic horizontal pill sheen by sampling clean row color at dx=22 (right of dot, left of text)
        for y in range(2, 14):
            row_bg = grid[y][x0 + 22]
            for x in range(x0 + 22, x0 + 78):
                grid[y][x] = row_bg
        _draw_label_8conn(grid, x0 + 22, 2, 56, 12, lbl, fg_idx=fg, bg_idx=None, outline_idx=out_c,
                          font_path=FONT_REG, font_size=8, align="center")
    return _encode_dst_4bpp(out, pix_off, w, h, grid)


def localize_hensei_4bit_dst(orig_data: bytes, lang: str) -> bytes:
    """Localize menu/dst_bin/us/Hensei_4bit_dst.bin (256x58 4bpp: Unit/Party Setup badges)."""
    is_ru = (lang == "ru")
    out, pix_off, w, h, grid = _decode_dst_4bpp(orig_data)
    # Keep star icon at x=0..11 untouched!
    _draw_label_8conn(grid, 12,  0, 60, 16, "МАСТЕР" if is_ru else "МАЙСТЕР",
                      fg_idx=9, bg_idx=0, outline_idx=8, font_size=9, align="left")
    _draw_label_8conn(grid, 151, 0, 96, 12, "ЭФФЕКТЫ" if is_ru else "ЕФЕКТИ",
                      fg_idx=6, bg_idx=0, outline_idx=5, font_size=9, align="left")
    for x0 in (0, 80, 160):
        _draw_label_8conn(grid, x0, 16, 80, 12, "УМЕНИЯ" if is_ru else "УМІННЯ",
                          fg_idx=4, bg_idx=0, outline_idx=3, font_size=9, align="left")
    _draw_label_8conn(grid, 0,  28, 72, 12, "КАТЕГОРИЯ" if is_ru else "КАТЕГОРІЯ",
                      fg_idx=4, bg_idx=0, outline_idx=3, font_size=8, align="left")
    _draw_label_8conn(grid, 72, 28, 72, 12, "ПРЕДМЕТ",
                      fg_idx=1, bg_idx=0, outline_idx=2, font_size=9, align="left")
    _draw_label_8conn(grid, 144,28, 72, 12, "СНАРЯЖЕНИЕ" if is_ru else "СПОРЯДЖ.",
                      fg_idx=1, bg_idx=0, outline_idx=2, font_size=8, align="left")
    _draw_label_8conn(grid, 216,28, 40, 11, "ЕСТЬ" if is_ru else "МАЄМО",
                      fg_idx=1, bg_idx=0, outline_idx=2, font_size=8, align="left")
    _draw_label_8conn(grid, 0,  40, 72, 12, "ПРОФЕССИИ" if is_ru else "ПРОФЕСІЇ",
                      fg_idx=6, bg_idx=0, outline_idx=5, font_size=8, align="left")
    _draw_label_8conn(grid, 72, 40, 48, 11, "НАДЕТО" if is_ru else "ОДЯГН.",
                      fg_idx=1, bg_idx=0, outline_idx=2, font_size=8, align="left")
    _draw_label_8conn(grid, 120,40, 48, 11, "ПРЕДМ.",
                      fg_idx=1, bg_idx=0, outline_idx=2, font_size=8, align="left")
    return _encode_dst_4bpp(out, pix_off, w, h, grid)


def localize_quest_dst(orig_data: bytes, lang: str) -> bytes:
    """Localize menu/dst_bin/us/quest_dst.bin (128x266 4bpp: Law, Bonus!, Results, Level Up!)."""
    is_ru = (lang == "ru")
    out, pix_off, w, h, grid = _decode_dst_4bpp(orig_data)

    # Dynamically sample most-frequent outline & fill indices in [63] Law (64,116,54,22) and [64] Bonus! (0,162,83,21)
    for rx, ry, rw, rh, lbl, fsz in [
        (64, 116, 54, 22, "Закон",  13),
        (0,  162, 83, 21, "Бонус!", 13),
    ]:
        freq = {}
        for y in range(ry, ry + rh):
            for x in range(rx, rx + rw):
                v = grid[y][x]
                if v != 0:
                    freq[v] = freq.get(v, 0) + 1
        top2 = sorted(freq.items(), key=lambda kv: -kv[1])
        out_c = top2[0][0] if len(top2) >= 1 else 2
        fg_c = top2[1][0] if len(top2) >= 2 else 1
        _draw_label_8conn(grid, rx, ry, rw, rh, lbl, fg_idx=fg_c, bg_idx=0, outline_idx=out_c,
                          font_size=fsz, align="center")

    traits = [
        (0,  203, 56, 16, "Команда"),
        (56, 203, 56, 16, "Адаптация"  if is_ru else "Адаптація"),
        (0,  219, 56, 16, "Переговоры" if is_ru else "Переговори"),
        (56, 219, 56, 16, "Талант"     if is_ru else "Хист"),
    ]
    for rx, ry, rw, rh, lbl in traits:
        _draw_label_8conn(grid, rx, ry, rw, rh, lbl, fg_idx=13, bg_idx=0, outline_idx=1,
                          font_path=FONT_REG, font_size=8, align="left")

    # RESULTS bar (18,235,94,14): preserve outer teal frame, clear interior (21..108, 237..247)
    for y in range(237, 247):
        for x in range(21, 109):
            grid[y][x] = 13
    _draw_label_8conn(grid, 21, 236, 88, 12, "РЕЗУЛЬТАТЫ" if is_ru else "ПІДСУМКИ",
                      fg_idx=11, bg_idx=None, outline_idx=10, font_size=9, align="center")

    # LEVEL UP! (22,251,61,10)
    _draw_label_8conn(grid, 22, 251, 61, 10, "НОВ. УРОВ.!" if is_ru else "НОВ. РІВ.!",
                      fg_idx=8, bg_idx=0, outline_idx=1, font_size=7, align="center")
    return _encode_dst_4bpp(out, pix_off, w, h, grid)


def localize_report_dst(orig_4bit: bytes, orig_8bit: bytes, lang: str):
    """Localize report_4bit_dst.bin + report_8bit_dst.bin ('О'+'ТЧЁТ ...' in RU, 'З'+'ВІТ ...' in UK)."""
    is_ru = (lang == "ru")
    # 1. report_4bit
    out4, pix4, w4, h4, g4 = _decode_dst_4bpp(orig_4bit)
    rows4 = [
        (16,  88, 112, 16, "ТЧЁТ О ЗАДАНИИ" if is_ru else "ВІТ ПРО ЗАВДАННЯ"),
        (0,  120, 128, 16, "ТЧЁТ ПОРУЧЕНИЯ" if is_ru else "ВІТ ДОРУЧЕННЯ"),
        (0,  136, 104, 16, "ТЧЁТ ХРОНИКИ"   if is_ru else "ВІТ ХРОНІКИ"),
    ]
    for rx, ry, rw, rh, lbl in rows4:
        _draw_label_8conn(g4, rx, ry, rw, rh, lbl, fg_idx=2, bg_idx=0, outline_idx=None,
                          shadow_idx=1, font_size=11, align="left")
    res4 = _encode_dst_4bpp(out4, pix4, w4, h4, g4)

    # 2. report_8bit (64x23 fmt=5 A5I3: drop-caps Q, T, D -> О in RU / З in UK)
    out8 = bytearray(orig_8bit)
    h08, w8, h8, nf8 = struct.unpack_from("<HHHH", out8, 0)
    nr8, fmt8 = nf8 >> 8, nf8 & 0xFF
    if w8 == 64 and h8 == 23 and fmt8 == 5:
        pix8 = 8 + nr8 * 8
        cap = "О" if is_ru else "З"
        for rx, ry, rw, rh in [(0, 0, 20, 23), (20, 0, 21, 21), (41, 0, 18, 21)]:
            for y in range(ry, ry + rh):
                for x in range(rx, rx + rw):
                    out8[pix8 + y * w8 + x] = 7  # transparent A5I3 byte
            font = ImageFont.truetype(FONT_BOLD, 16)
            img = Image.new("L", (rw, rh), 0)
            d = ImageDraw.Draw(img)
            bb = font.getbbox(cap)
            if bb:
                tw, th = bb[2] - bb[0], bb[3] - bb[1]
                d.text(((rw - tw) // 2 - bb[0], (rh - th) // 2 - bb[1]), cap, font=font, fill=255)
            mask = [[1 if img.getpixel((x, y)) >= 115 else 0 for x in range(rw)] for y in range(rh)]
            out_m = [[0] * rw for _ in range(rh)]
            for y in range(rh):
                for x in range(rw):
                    if mask[y][x]:
                        continue
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            if 0 <= y + dy < rh and 0 <= x + dx < rw and mask[y + dy][x + dx]:
                                out_m[y][x] = 1
                                break
                        if out_m[y][x]:
                            break
            for y in range(rh):
                for x in range(rw):
                    off = pix8 + (ry + y) * w8 + (rx + x)
                    if mask[y][x]:
                        out8[off] = 254  # cream interior
                    elif out_m[y][x]:
                        out8[off] = 248  # dark brown outline
                    else:
                        for dy in (-1, 0, 1):
                            for dx in (-1, 0, 1):
                                if 0 <= y + dy < rh and 0 <= x + dx < rw and out_m[y + dy][x + dx]:
                                    out8[off] = 72  # soft outer glow
                                    break
                            if out8[off] == 72:
                                break
    return res4, bytes(out8)


def localize_auc_foundation_dst(orig_data: bytes, lang: str) -> bytes:
    """Localize menu/dst_bin/us/auc_foundation_4bit_dst.bin (128x140 4bpp: Auction House UI)."""
    is_ru = (lang == "ru")
    out, pix_off, w, h, grid = _decode_dst_4bpp(orig_data)
    _draw_label_8conn(grid, 0,   0, 32,  9, "БОНУС",
                      fg_idx=6, bg_idx=0, outline_idx=1, font_size=7, align="center")
    _draw_label_8conn(grid, 15, 48, 72, 16, "Взнос:" if is_ru else "Внесок:",
                      fg_idx=7, bg_idx=0, outline_idx=None, font_size=9, align="center")
    _draw_label_8conn(grid, 87, 48, 40, 16, "ПРИЗЫ" if is_ru else "ПРИЗИ",
                      fg_idx=8, bg_idx=0, outline_idx=7, font_size=8, align="center")
    _draw_label_8conn(grid, 0,  65, 40, 16, "ЗОНА",
                      fg_idx=2, bg_idx=0, outline_idx=7, font_size=9, align="left")
    _draw_label_8conn(grid, 40, 65, 40, 16, "ЖЕТОНЫ" if is_ru else "ЖЕТОНИ",
                      fg_idx=2, bg_idx=0, outline_idx=7, font_size=7, align="left")
    _draw_label_8conn(grid, 76, 97, 40, 11, "ЕСТЬ" if is_ru else "МАЄМО",
                      fg_idx=2, bg_idx=0, outline_idx=7, font_size=8, align="center")
    _draw_label_8conn(grid, 0, 109, 96, 11, "РЕКОРДЫ АУКЦИОНА" if is_ru else "РЕКОРДИ АУКЦІОНУ",
                      fg_idx=8, bg_idx=0, outline_idx=7, font_size=8, align="left")
    return _encode_dst_4bpp(out, pix_off, w, h, grid)


def localize_bt_status_and_signal(orig_bt: bytes, orig_sig: bytes, lang: str):
    """Localize bt_battle_status_dst.bin & com_signal_dst.bin."""
    is_ru = (lang == "ru")
    out_b, pix_b, wb, hb, gb = _decode_dst_4bpp(orig_bt)
    _draw_label_8conn(gb, 0,  56, 40, 16, "Бойцы" if is_ru else "Бійці",
                      fg_idx=2, bg_idx=0, outline_idx=4, font_size=9, align="left")
    _draw_label_8conn(gb, 0, 112, 20, 11, "очк.",
                      fg_idx=15, bg_idx=0, outline_idx=12, font_size=7, align="center")
    _draw_label_8conn(gb, 0, 123, 63,  9, "ЦЕЛЬ"  if is_ru else "ЦІЛЬ",
                      fg_idx=9, bg_idx=0, outline_idx=8, font_size=7, align="right")
    _draw_label_8conn(gb, 0, 132, 63,  9, "ГОСТЬ" if is_ru else "ГІСТЬ",
                      fg_idx=12, bg_idx=0, outline_idx=11, font_size=7, align="right")
    res_b = _encode_dst_4bpp(out_b, pix_b, wb, hb, gb)

    out_s, pix_s, ws, hs, gs = _decode_dst_4bpp(orig_sig)
    _draw_label_8conn(gs, 0, 53, 24, 11, "Гил" if is_ru else "Гіл",
                      fg_idx=5, bg_idx=0, outline_idx=4, font_size=8, align="center")
    _draw_label_8conn(gs, 0, 64, 24, 11, "Гил" if is_ru else "Гіл",
                      fg_idx=15, bg_idx=0, outline_idx=14, font_size=8, align="center")
    _draw_label_8conn(gs, 0, 85, 32,  8, "ИТОГО" if is_ru else "РАЗОМ",
                      fg_idx=15, bg_idx=0, outline_idx=14, font_size=7, align="center")
    res_s = _encode_dst_4bpp(out_s, pix_s, ws, hs, gs)
    return res_b, res_s


def _render_a3i5_banner(w: int, h: int, text: str,
                        fill_top: int, fill_bot: int, outline_byte: int, shadow_byte: int,
                        font_size: int = 16, align: str = "center", y_nudge: int = 0,
                        x_pad: int = 2) -> bytearray:
    """Render crisp outlined A3I5 (transparent=0x00) banner text onto a w x h byte buffer."""
    buf = bytearray(w * h)
    # Use _draw_a3i5_label's font rendering logic, with 0x00 transparency for .obn sprites
    f_size = font_size
    font = None
    while f_size >= 7:
        font = ImageFont.truetype(FONT_BOLD, f_size)
        bbox = ImageDraw.Draw(Image.new("L", (1, 1))).textbbox((0, 0), text, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        if tw <= w - x_pad * 2 - 4 and th <= h - 4:
            break
        f_size -= 1

    tmp = Image.new("L", (w, h), 0)
    drw = ImageDraw.Draw(tmp)
    bbox = drw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    if align == "left":
        tx = x_pad - bbox[0]
    elif align == "right":
        tx = w - x_pad - 2 - tw - bbox[0]
    else:
        tx = (w - tw) // 2 - bbox[0]
    ty = (h - th) // 2 - bbox[1] + y_nudge
    drw.text((tx, ty), text, font=font, fill=255)
    tpx = tmp.load()

    mask = [[tpx[x, y] >= 120 for x in range(w)] for y in range(h)]
    # 1px drop shadow (down-right)
    if shadow_byte:
        for y in range(h):
            for x in range(w):
                if mask[y][x]:
                    for dy, dx in ((1, 1), (2, 1), (1, 2)):
                        ny, nx = y + dy, x + dx
                        if 0 <= ny < h and 0 <= nx < w:
                            buf[ny * w + nx] = shadow_byte
    # 8-connected 1px outline
    if outline_byte:
        for y in range(h):
            for x in range(w):
                if mask[y][x]:
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            ny, nx = y + dy, x + dx
                            if 0 <= ny < h and 0 <= nx < w:
                                buf[ny * w + nx] = outline_byte
    # Two-tone vertical gradient fill
    y_min = min((y for y in range(h) for x in range(w) if mask[y][x]), default=0)
    y_max = max((y for y in range(h) for x in range(w) if mask[y][x]), default=h - 1)
    mid_y = (y_min + y_max) // 2
    for y in range(h):
        cbyte = fill_top if y <= mid_y else fill_bot
        for x in range(w):
            if mask[y][x]:
                buf[y * w + x] = cbyte
    return buf


def localize_battle_obn(kind: str, orig_data: bytes, lang: str) -> bytes:
    """Localize FFTA2 battle banner .obn A3I5 sprite sheets (OBJECTIVE, FORBIDDEN, COMMENCE!, GAME OVER, VIOLATION!)."""
    is_ru = (lang == "ru")
    out = bytearray(orig_data)

    if kind == "Battle_Start_1":
        # spr[6] 128x16 @7184: OBJECTIVE -> ЦЕЛЬ / МЕТА (gold fill 0xE3/0xE2, dark brown outline 0xE1, shadow 0xF4)
        obj_buf = _render_a3i5_banner(
            128, 16, "ЦЕЛЬ" if is_ru else "МЕТА",
            fill_top=0xE3, fill_bot=0xE2, outline_byte=0xE1, shadow_byte=0xF4,
            font_size=10, align="left", y_nudge=2, x_pad=2,
        )
        out[7184:7184 + 128 * 16] = obj_buf

        # spr[7] 128x16 @9232: FORBIDDEN -> ЗАПРЕЩЕНО / ЗАБОРОНЕНО (orange fill 0xE6/0xE5, brown outline 0xE9, shadow 0xF4)
        forb_buf = _render_a3i5_banner(
            128, 16, "ЗАПРЕЩЕНО" if is_ru else "ЗАБОРОНЕНО",
            fill_top=0xE6, fill_bot=0xE5, outline_byte=0xE9, shadow_byte=0xF4,
            font_size=10, align="left", y_nudge=2, x_pad=2,
        )
        out[9232:9232 + 128 * 16] = forb_buf

    elif kind == "Battle_Start_2":
        # spr[0] 128x32 @16 + spr[1] 64x32 @4112 = 192x32: COMMENCE! -> В БОЙ! / У БІЙ!
        comb = _render_a3i5_banner(
            192, 32, "В БОЙ!" if is_ru else "У БІЙ!",
            fill_top=0xFC, fill_bot=0xF5, outline_byte=0xE0, shadow_byte=0xE0,
            font_size=22, align="center", y_nudge=0, x_pad=4,
        )
        for y in range(32):
            out[16 + y * 128:16 + (y + 1) * 128] = comb[y * 192:y * 192 + 128]
            out[4112 + y * 64:4112 + (y + 1) * 64] = comb[y * 192 + 128:y * 192 + 192]

    elif kind == "GameOver":
        # spr[0].p0 128x32 @16 + spr[0].p1 32x32 @4112 = 160x32: GAME OVER -> КОНЕЦ ИГРЫ / КІНЕЦЬ ГРИ
        comb = _render_a3i5_banner(
            160, 32, "КОНЕЦ ИГРЫ" if is_ru else "КІНЕЦЬ ГРИ",
            fill_top=0xFE, fill_bot=0xEC, outline_byte=0xE1, shadow_byte=0xE1,
            font_size=20, align="center", y_nudge=0, x_pad=4,
        )
        for y in range(32):
            out[16 + y * 128:16 + (y + 1) * 128] = comb[y * 160:y * 160 + 128]
            out[4112 + y * 32:4112 + (y + 1) * 32] = comb[y * 160 + 128:y * 160 + 160]

    elif kind == "Law_Ihan":
        # spr[0] 256x32 @16: VIOLATION! -> НАРУШЕНИЕ! / ПОРУШЕННЯ!
        viol = _render_a3i5_banner(
            256, 32, "НАРУШЕНИЕ!" if is_ru else "ПОРУШЕННЯ!",
            fill_top=0xFA, fill_bot=0xF2, outline_byte=0xE6, shadow_byte=0xE0,
            font_size=22, align="center", y_nudge=0, x_pad=8,
        )
        out[16:16 + 256 * 32] = viol

    return bytes(out)


def localize_bt_win_gauge(orig_data: bytes, lang: str) -> bytes:
    """Localize menu/dst_bin/us/bt_win_gauge_dst.bin (HIT -> ШАНС on rect[4]: 0,99,56,18 A3I5)."""
    h0, w, h, nf = struct.unpack_from("<HHHH", orig_data, 0)
    nrect = nf >> 8
    pix_off = 8 + nrect * 8
    out = bytearray(orig_data)
    # Render "ШАНС" with dark navy fill (0xE8) and neon-green outline (0xFE) matching original HIT style
    buf = _render_a3i5_banner(
        56, 18, "ШАНС",
        fill_top=0xE8, fill_bot=0xF2, outline_byte=0xFE, shadow_byte=0x00,
        font_size=12, align="right", y_nudge=0, x_pad=2,
    )
    for y in range(18):
        out[pix_off + (99 + y) * w:pix_off + (99 + y) * w + 56] = buf[y * 56:(y + 1) * 56]
    return bytes(out)


ST_00_LABELS_RU = {
    1: "Нокаут", 3: "Мало HP", 4: "Ускорен", 5: "Возрожд.", 6: "Реген",
    7: "Астра", 8: "Отраж.", 9: "Камень", 10: "Берсерк", 11: "Жаба",
    12: "Яд", 13: "Слепота", 14: "Невидим.", 15: "Щит", 16: "Фокус",
    17: "Уклон. 0", 18: "Крит↑", 19: "Прикрыт.", 20: "Защищён", 21: "Рок",
    22: "Спешка", 23: "Медлен.", 24: "Стоп", 25: "Панцирь", 26: "Защита",
    27: "Сон", 28: "Немота", 29: "Смятен.", 30: "Чары", 31: "Обездв.",
    32: "Блок", 33: "Отупен.", 34: "Оплот", 35: "Скор.↓", 36: "Атака↑",
    37: "Атака↓", 38: "Магия↑", 39: "Магия↓", 40: "Защита↑", 41: "Защита↓",
    42: "Сопрот.↑", 43: "Сопрот.↓", 46: "Масло", 47: "Стойк.↑", 48: "Стойк.↓",
    49: "Возгор.", 50: "Шквал", 51: "Нестаб.", 52: "Точность", 53: "Мишень",
    54: "Метк.↑", 55: "Ход↑", 56: "Заряжен", 57: "Уклон.↑", 58: "Контрат.",
    59: "Охота", 71: "Околдов.", 72: "Заряд Н.", 73: "Промах!", 74: "Крит!",
    75: "Очищено!", 76: "Снято!", 81: "Дзинь!", 82: "Дай!", 83: "Ням!",
}

ST_00_LABELS_UK = {
    1: "Нокаут", 3: "Мало HP", 4: "Прискор.", 5: "Відродж.", 6: "Реген",
    7: "Астра", 8: "Відбиття", 9: "Камінь", 10: "Берсерк", 11: "Жаба",
    12: "Отрута", 13: "Сліпота", 14: "Невидим.", 15: "Щит", 16: "Фокус",
    17: "Ухил. 0", 18: "Крит↑", 19: "Прикрит.", 20: "Захищен.", 21: "Приреч.",
    22: "Поспіх", 23: "Сповіл.", 24: "Стоп", 25: "Панцир", 26: "Захист",
    27: "Сон", 28: "Німота", 29: "Збентеж.", 30: "Чари", 31: "Знерух.",
    32: "Блок", 33: "Затьмар.", 34: "Оплот", 35: "Швидк.↓", 36: "Атака↑",
    37: "Атака↓", 38: "Магія↑", 39: "Магія↓", 40: "Захист↑", 41: "Захист↓",
    42: "Опір↑", 43: "Опір↓", 46: "Олія", 47: "Стійк.↑", 48: "Стійк.↓",
    49: "Займан.", 50: "Шквал", 51: "Нестаб.", 52: "Точність", 53: "Мішень",
    54: "Влучн.↑", 55: "Хід↑", 56: "Зарядж.", 57: "Ухил.↑", 58: "Контрат.",
    59: "Полюван.", 71: "Зачаров.", 72: "Заряд Н.", 73: "Промах!", 74: "Крит!",
    75: "Очищено!", 76: "Знято!", 81: "Дзінь!", 82: "Дай!", 83: "Ням!",
}


def localize_st_00_obn(orig_data: bytes, lang: str) -> bytes:
    """Localize battle/st_num/us/ST_00.obn (2bpp 64x16 floating battle status & effect popups)."""
    labels = ST_00_LABELS_RU if lang == "ru" else ST_00_LABELS_UK
    out = bytearray(orig_data)
    w, h = 64, 16
    bold_ids = {73, 74, 75, 76, 81, 82, 83}

    for idx, raw_text in labels.items():
        arrow = None
        text = raw_text
        if raw_text.endswith("↑") or raw_text.endswith("↓"):
            arrow = raw_text[-1]
            text = raw_text[:-1]
        arrow_w = 7 if arrow else 0

        base_size = 11 if idx in bold_ids else 10
        f_size = base_size
        font = None
        while f_size >= 8:
            font = ImageFont.truetype(FONT_BOLD, f_size)
            bbox = ImageDraw.Draw(Image.new("L", (1, 1))).textbbox((0, 0), text, font=font)
            if (bbox[2] - bbox[0]) + arrow_w <= w - 4 and (bbox[3] - bbox[1]) <= h - 2:
                break
            f_size -= 1

        tmp = Image.new("L", (w, h), 0)
        drw = ImageDraw.Draw(tmp)
        bbox = drw.textbbox((0, 0), text, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        total_w = tw + arrow_w
        start_x = (w - total_w) // 2
        tx = start_x - bbox[0]
        ty = (h - th) // 2 - bbox[1]
        drw.text((tx, ty), text, font=font, fill=255)
        tpx = tmp.load()

        mask = [[tpx[x, y] >= 95 for x in range(w)] for y in range(h)]
        # Draw crisp 5x7 pixel-art arrow if present
        if arrow:
            ax = start_x + tw + 2
            ay = (h - 7) // 2
            up_pts = [(2,0), (1,1),(2,1),(3,1), (0,2),(2,2),(4,2), (2,3),(2,4),(2,5),(2,6)]
            dn_pts = [(2,0),(2,1),(2,2),(2,3), (0,4),(2,4),(4,4), (1,5),(2,5),(3,5), (2,6)]
            for dx, dy in (up_pts if arrow == "↑" else dn_pts):
                if 0 <= ax + dx < w and 0 <= ay + dy < h:
                    mask[ay + dy][ax + dx] = True

        grid = [[0] * w for _ in range(h)]
        # 8-connected 1px black outline (index 1)
        for y in range(h):
            for x in range(w):
                if mask[y][x]:
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            ny, nx = y + dy, x + dx
                            if 0 <= ny < h and 0 <= nx < w:
                                grid[ny][nx] = 1
        # Crisp white fill (index 3)
        for y in range(h):
            for x in range(w):
                if mask[y][x]:
                    grid[y][x] = 3

        # Pack 64x16 2bpp (256 bytes) at offset 16 + idx * 256
        off = 16 + idx * 256
        for y in range(h):
            for x in range(0, w, 4):
                b = (grid[y][x] & 3) | ((grid[y][x + 1] & 3) << 2) | ((grid[y][x + 2] & 3) << 4) | ((grid[y][x + 3] & 3) << 6)
                out[off + (y * w + x) // 4] = b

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

import json
import os
import re
import struct
import sys
import zlib
import ndspy.rom

sys.path.insert(0, r"D:\AI\ffta2-pc")
from tools_ffta2_inspect import Ffta2Archive, unpack_idx_pak, decode_str, filename_crc
from tools_build_cyrillic_font import build_cyrillic_font, CYRILLIC_ENCODE
from tools_translate_graphics import (
    localize_nc_pak, localize_title_dst, localize_name_dst,
    localize_cha_make_8bit, localize_cha_make_4bit, localize_battle_clear,
    localize_win_title_dst, localize_save_load_dst, localize_shop_menu_dst,
    localize_pub_pubmenu_dst, localize_pub_pubmenu_2_dst, localize_hensei_4bit_dst,
    localize_quest_dst, localize_report_dst, localize_auc_foundation_dst,
    localize_bt_status_and_signal, localize_battle_obn, localize_bt_win_gauge,
    localize_st_00_obn,
)

ROM_PATH = r"D:\Games\Emu\NDS\Final Fantasy Tactics A2 - Grimoire of the Rift (US).nds"
TRANS_DIR = r"D:\AI\ffta2-pc\translations"
DIST_TRANS_DIR = r"D:\AI\ffta2-pc\dist\translations"
os.makedirs(DIST_TRANS_DIR, exist_ok=True)


def align32(n: int) -> int:
    return (n + 0x1F) & ~0x1F


def align4(n: int) -> int:
    return (n + 3) & ~3


# Full FFTA2 single-byte encoder supporting Latin + punctuation + ALL 74 Russian/Ukrainian Cyrillic letters!
ENCODE_MAP = {
    "\r": 0x00, " ": 0x01,
    **{chr(ord("A") + i): 0x02 + i for i in range(26)},
    **{chr(ord("a") + i): 0x1C + i for i in range(26)},
    **CYRILLIC_ENCODE,
    "0": 0x67, "1": 0x68, "2": 0x69, "3": 0x6A, "4": 0x6B,
    "5": 0x6C, "6": 0x6D, "7": 0x6E, "8": 0x6F, "9": 0x70,
    "~": 0x71, "`": 0x72, "!": 0x73, "¡": 0x73, "?": 0x74, "¿": 0x74, "#": 0x75, "%": 0x76,
    "^": 0x77, "&": 0x78, "*": 0x79, "/": 0x7A, "_": 0x7B, "+": 0x7C,
    "=": 0x7D, ",": 0x7E, ".": 0x7F, ";": 0x80, ":": 0x81,
    "'": 0x83, "’": 0x83, "‘": 0x83,
    '"': 0x84, "“": 0x84, "”": 0x84, "„": 0x84,
    "(": 0x86, ")": 0x87, "[": 0x88, "]": 0x89, "{": 0x8A, "}": 0x8B,
    "|": 0x8C, "-": 0x8D, "–": 0x8D, "—": 0x8F, "\u30FC": 0x8F,
    "«": 0x90, "»": 0x91, "·": 0x92, "•": 0x92, "°": 0x95,
    "♪": 0x98, "↓": 0x99, "←": 0x9A, "↑": 0x9B, "→": 0x9C,
    "™": 0x9D, "®": 0x9E, "©": 0x9F,
    "<": 0xA4, ">": 0xA5, "≠": 0xA6, "≤": 0xA7, "≥": 0xA8,
    "…": None,  # special expand to "..."
}

TAG_TOKEN_RE = re.compile(r"\\(end|endPage|endOption|squareleft|squareright|small[2-5]|c([0-9A-Fa-f]{2}):([0-9A-Fa-f]{2}))\\|<([0-9A-Fa-f]{2})>")


def encode_ffta2_str(s: str) -> bytes:
    if not s:
        return b"\x00"
    s = s.replace("…", "...").replace("№", "#").replace("\u00A0", " ").replace("\u200B", "").replace("\u0301", "")
    out = bytearray()
    i = 0
    n = len(s)
    last_code = None
    while i < n:
        ch = s[i]
        if ch == "\n":
            out.extend(b"\xC0\x00")
            last_code = 0xC0
            i += 1
            continue
        if ch == "\\" or ch == "<":
            m = TAG_TOKEN_RE.match(s, i)
            if m:
                if m.group(4):  # <XX>
                    b = int(m.group(4), 16)
                    out.append(b)
                    last_code = b
                else:
                    tag = m.group(1)
                    if tag == "end":
                        out.extend(b"\xC1\x00")
                        last_code = 0xC1
                    elif tag == "endPage":
                        out.extend(b"\xC3\x00")
                        last_code = 0xC3
                    elif tag == "endOption":
                        out.extend(b"\xC8\x00")
                        last_code = 0xC8
                    elif tag == "squareleft":
                        out.append(0x96); last_code = 0x96
                    elif tag == "squareright":
                        out.append(0x97); last_code = 0x97
                    elif tag.startswith("small"):
                        c = 0xA0 + (int(tag[5]) - 2)
                        out.append(c); last_code = c
                    elif m.group(2) and m.group(3):
                        op = int(m.group(2), 16)
                        par = int(m.group(3), 16)
                        out.append(op)
                        out.append(par)
                        last_code = op
                i = m.end()
                continue
        code = ENCODE_MAP.get(ch)
        if code is not None:
            out.append(code)
            last_code = code
        else:
            # Fallback to space for any rare unmapped symbol
            out.append(0x01)
            last_code = 0x01
        i += 1
    if last_code not in (0x00, 0xC1):
        out.append(0x00)
    return bytes(out)


def count_max_lines(encoded: bytes) -> int:
    pages = []
    start = 0
    i = 0
    while i < len(encoded):
        if encoded[i] == 0xC1:
            pages.append(encoded[start:i + 2])
            start = i + 2
            i += 2
        elif encoded[i] >= 0xC0:
            i += 2
        else:
            i += 1
    if start < len(encoded):
        pages.append(encoded[start:])
    max_lines = 1
    for pg in pages:
        lines = 0
        opts = 0
        j = 0
        while j < len(pg):
            if pg[j] in (0xC0, 0xC1):
                lines += 1
                j += 2
            elif pg[j] == 0xC8:
                opts += 1
                j += 2
            elif pg[j] >= 0xC0:
                j += 2
            else:
                j += 1
        if opts > 0:
            lines += opts - 1
        if lines > max_lines:
            max_lines = lines
    return max_lines


REP_HALLUC_RE = re.compile(r"(.)\1{5,}")


def sanitize_translation(en: str, tr: str, lang: str, allow_wrap: bool = True) -> str:
    """Prevent ARM9 dialogue buffer overflows from MT hallucinations or overly long single lines."""
    if "AAAA" in en:
        return en
    if en.startswith("Mmmmm...\nDone. I got nothing."):
        return ("Хм-м...\nГотово. Ничего не придумал.\\cC2:00\\\\end\\"
                if lang == "ru" else "Хм-м...\nГотово. Нічого не спадає на думку.\\cC2:00\\\\end\\")
    if en == "Class dismissed!\\cC2:00\\\\end\\":
        return ("Урок окончен!\\cC2:00\\\\end\\"
                if lang == "ru" else "Урок закінчено!\\cC2:00\\\\end\\")
    # 1. Collapse any hallucinated character repetition (>= 6 identical chars not in EN)
    if REP_HALLUC_RE.search(tr) and not REP_HALLUC_RE.search(en):
        tr = REP_HALLUC_RE.sub(lambda m: m.group(1) * 3, tr)
    # Never inject \n into single-line UI tables (where has_lines is False)!
    if not allow_wrap:
        if "\n" not in en and "\n" in tr:
            tr = " ".join(tr.split())
        return tr
    # 2. Wrap any single line longer than 42 visible chars (outside control tags)
    #    so FFTA2's fixed-size ARM9 line buffer NEVER overflows!
    if max((len(x) for x in tr.split("\n")), default=0) > 48:
        pages = tr.split("\\endPage\\\\end\\")
        new_pages = []
        for pg in pages:
            # Don't touch option menus or strings with complex inline tags
            if "\\endOption\\" in pg or "\\cC7:" in pg:
                new_pages.append(pg)
                continue
            # Separate trailing \cC2:00\\end\ or \end\
            tail = ""
            m_tail = re.search(r"((?:\\c[0-9A-Fa-f]{2}:[0-9A-Fa-f]{2}\\|\\end\\)+)$", pg)
            if m_tail:
                tail = m_tail.group(1)
                pg = pg[:m_tail.start()]
            # Reflow lines longer than 38 chars
            out_lines = []
            for ln in pg.split("\n"):
                vis_len = len(TAG_TOKEN_RE.sub("", ln))
                if vis_len <= 38:
                    out_lines.append(ln)
                else:
                    words = ln.split(" ")
                    cur = ""
                    for w in words:
                        cand = (cur + " " + w) if cur else w
                        if len(TAG_TOKEN_RE.sub("", cand)) <= 36 or not cur:
                            cur = cand
                        else:
                            out_lines.append(cur)
                            cur = w
                    if cur:
                        out_lines.append(cur)
            new_pages.append("\n".join(out_lines) + tail)
        tr = "\\endPage\\\\end\\".join(new_pages)
    return tr


def rebuild_string_table(orig_sf: bytes, trans_map: dict, align16: bool = True,
                         overrides: dict = None, lang: str = "ru") -> bytes:
    if not orig_sf or len(orig_sf) < 2:
        return orig_sf
    cnt = struct.unpack_from("<H", orig_sf, 0)[0]
    if cnt == 0:
        return orig_sf
    has_lines = any(struct.unpack_from("<H", orig_sf, 2 + i * 10 + 8)[0] != 0 for i in range(cnt))

    encoded_list = []
    for i in range(cnt):
        sl, so, orig_lines = struct.unpack_from("<IIH", orig_sf, 2 + i * 10)
        if overrides is not None and i in overrides:
            tr = overrides[i]
        else:
            en = decode_str(orig_sf[so:so + sl])
            tr = sanitize_translation(en, trans_map.get(en, en), lang, allow_wrap=has_lines)
        enc = encode_ffta2_str(tr)
        lines = max(1, count_max_lines(enc)) if has_lines else 0
        encoded_list.append((enc, lines))

    header_len = 2 + cnt * 10
    out = bytearray(struct.pack("<H", cnt))
    offset = header_len
    body = bytearray()
    for enc, lines in encoded_list:
        out.extend(struct.pack("<IIH", len(enc), offset, lines))
        body.extend(enc)
        offset += len(enc)
    out.extend(body)
    target = align32(len(out)) if align16 else align4(len(out))
    out.extend(b"\x00" * (target - len(out)))
    return bytes(out)


def rebuild_string_single(orig_sf: bytes, trans_map: dict) -> bytes:
    if not orig_sf or len(orig_sf) < 14:
        return orig_sf
    h0, h2, sl, h8, _ = struct.unpack_from("<HHIIH", orig_sf, 0)
    en = decode_str(orig_sf[14:14 + sl])
    tr = trans_map.get(en, en)
    enc = encode_ffta2_str(tr)
    lines = max(1, count_max_lines(enc))
    out = bytearray(struct.pack("<HHIIH", h0, h2, len(enc), h8, lines))
    out.extend(enc)
    target = align32(len(out))
    out.extend(b"\x00" * (target - len(out)))
    return bytes(out)


def repack_idx_pak(subfiles: list):
    n = len(subfiles)
    new_idx_size = 4 + 6 * (n + 1) + (2 if (n % 2 != 1) else 0)
    idx = bytearray(struct.pack("<I", 0))
    pak = bytearray()
    offset = 0
    for sf in subfiles:
        if sf is None:
            idx.extend(struct.pack("<IH", (2 * offset + 7) & 0xFFFFFFFF, 0))
            continue
        idx.extend(struct.pack("<IH", (2 * offset) & 0xFFFFFFFF, 0))
        pak.extend(sf)
        new_off = align32(offset + len(sf))
        pak.extend(b"\x00" * (new_off - (offset + len(sf))))
        offset = new_off
    idx.extend(struct.pack("<IH", (2 * offset + 7) & 0xFFFFFFFF, 0))
    while len(idx) < new_idx_size:
        idx.append(0)
    while len(idx) % 4 != 0:
        idx.append(0)
    while len(pak) % 4 != 0:
        pak.append(0)
    return bytes(idx), bytes(pak)


def encode_table_id(offset: int, size: int):
    a = (offset // 2) + (((size // 4) & 0x3F) << 26)
    b = 0x360000 + ((size // 4) // 64)
    return a, b


def get_jd_message_overrides(lang: str) -> dict:
    """Exact overrides for Name Entry keyboard (SF 19/20/21) and short Name Entry headers (SF 9)."""
    latin_up = list("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    latin_lo = list("abcdefghijklmnopqrstuvwxyz")
    if lang == "ru":
        sf19 = (
            list("АБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЬЭЮЯ")
            + list("абвгдежзийклмнопрстуфхцчшщьэюя")
            + [" "] * 10
        )
        sf20 = (
            list("ЁЪЫ") + latin_up + [" "]
            + list("ёъы") + latin_lo + [" "]
            + [" "] * 10
        )
        sf9 = {125: "Введите имя.", 126: "Имя клана."}
    else:  # uk
        sf19 = (
            list("АБВГДЕЄЖЗИІЇЙКЛМНОПРСТУФХЦЧШЮЯ")
            + list("абвгдеєжзиіїйклмнопрстуфхцчшюя")
            + [" "] * 10
        )
        sf20 = (
            list("ҐЩЬ") + latin_up + [" "]
            + list("ґщь") + latin_lo + [" "]
            + [" "] * 10
        )
        sf9 = {125: "Введіть ім'я.", 126: "Назва клану."}

    sf21 = (
        list("0123456789")
        + ["!", "?", "-", "'", '"', "_", ",", ".", ":", ";"]
        + ["/", "`", "°", "%", "#", "&", "*", "+", "=", "♪"]
        + ["←", "→", "↑", "↓", " ", " ", " ", " ", " ", " "]
        + ["(", ")", "{", "}", "<96>", "<97>", "<", ">", "«", "»"]
        + [" "] * 20
    )
    return {
        9: sf9,
        19: {i: ch for i, ch in enumerate(sf19)},
        20: {i: ch for i, ch in enumerate(sf20)},
        21: {i: ch for i, ch in enumerate(sf21)},
    }


def build_ffpatch(rom_path: str, lang: str):
    trans_map = {}
    if lang != "en":
        trans_path = os.path.join(TRANS_DIR, f"strings_{lang}.json")
        assert os.path.exists(trans_path), f"Missing {trans_path}"
        trans_map = json.load(open(trans_path, encoding="utf-8"))
        print(f"[{lang}] Loaded {len(trans_map)} translated strings", flush=True)
    else:
        print("[en] Building Cyrillic-font-capable English patch ( identical pc.bin layout for live F7 hot-swap! )", flush=True)

    rom = ndspy.rom.NintendoDSRom.fromFile(rom_path)
    orig_pc_idx = rom.getFileByName("master/pc.idx")
    orig_pc_bin = rom.getFileByName("master/pc.bin")
    arc = Ffta2Archive(orig_pc_idx, orig_pc_bin)

    # Track exact original offsets inside orig_pc_bin for every archive entry
    # so untouched entries emit tiny 13-byte op=0 copy commands!
    replacements = {}  # name -> new_bytes

    # 1. Cyrillic+Latin Unified Font (UseMoji_image.bin & FontWidthTable.bin) — included for ALL languages (en, ru, uk)!
    new_font_img, new_font_wtab, _ = build_cyrillic_font(
        arc.get_file("menu/font/UseMoji_image.bin"),
        arc.get_file("menu/font/FontWidthTable.bin"),
    )
    replacements["menu/font/UseMoji_image.bin"] = new_font_img
    replacements["menu/font/FontWidthTable.bin"] = new_font_wtab

    if lang != "en":
        # 2. All 5 Text Archives (33,198 strings!)
        jd_overrides = get_jd_message_overrides(lang)
        for idx_n, pak_n, is_tbl in [
            ("system/rom/JD_message_rom_0.idx", "system/rom/JD_message_0.pak", True),
            ("event/rom/ev_msg0_rom.idx", "event/rom/ev_msg0.pak", True),
            ("system/rom/JH_questtext_rom_0.idx", "system/rom/JH_questtext_0.pak", False),
            ("system/rom/JH_uwasatext_rom_0.idx", "system/rom/JH_uwasatext_0.pak", False),
            ("system/rom/JH_freepapermes_rom_0.idx", "system/rom/JH_freepapermes_0.pak", False),
        ]:
            subs = unpack_idx_pak(arc.get_file(idx_n), arc.get_file(pak_n))
            new_subs = []
            is_jd = (pak_n == "system/rom/JD_message_0.pak")
            for sf_idx, sf in enumerate(subs):
                if sf is None:
                    new_subs.append(None)
                elif is_tbl:
                    ov = jd_overrides.get(sf_idx) if is_jd else None
                    new_subs.append(rebuild_string_table(sf, trans_map, align16=True, overrides=ov, lang=lang))
                else:
                    new_subs.append(rebuild_string_single(sf, trans_map))
            n_idx, n_pak = repack_idx_pak(new_subs)
            replacements[idx_n] = n_idx
            replacements[pak_n] = n_pak
            print(f"[{lang}] Repacked {pak_n}: {len(n_pak)} bytes", flush=True)

        # 3. All Menu & UI Graphics (nc.pak + all 17 localized US DST sprite sheets!)
        nc_subs = unpack_idx_pak(arc.get_file("menu/nc_rom/us/nc_rom.idx"), arc.get_file("menu/nc_rom/us/nc.pak"))
        loc_nc_subs = localize_nc_pak(nc_subs, lang)
        n_nc_idx, n_nc_pak = repack_idx_pak(loc_nc_subs)
        replacements["menu/nc_rom/us/nc_rom.idx"] = n_nc_idx
        replacements["menu/nc_rom/us/nc.pak"] = n_nc_pak
        print(f"[{lang}] Repacked localized menu graphics nc.pak: {len(n_nc_pak)} bytes", flush=True)

        replacements["menu/dst_bin/us/title_2_dst.bin"] = localize_title_dst(
            arc.get_file("menu/dst_bin/us/title_2_dst.bin"), lang
        )
        replacements["menu/dst_bin/us/name_dst.bin"] = localize_name_dst(
            arc.get_file("menu/dst_bin/us/name_dst.bin"), lang
        )
        orig_cha_8bit = arc.get_file("menu/dst_bin/us/cha_make_8bit_dst.bin")
        replacements["menu/dst_bin/us/cha_make_8bit_dst.bin"] = localize_cha_make_8bit(
            orig_cha_8bit, lang
        )
        replacements["menu/dst_bin/us/cha_make_4bit_dst.bin"] = localize_cha_make_4bit(
            arc.get_file("menu/dst_bin/us/cha_make_4bit_dst.bin"), lang, clean_8bit_data=orig_cha_8bit
        )
        replacements["menu/dst_bin/us/battle_clear_dst.bin"] = localize_battle_clear(
            arc.get_file("menu/dst_bin/us/battle_clear_dst.bin"), lang
        )
        replacements["menu/dst_bin/us/win_title_dst.bin"] = localize_win_title_dst(
            arc.get_file("menu/dst_bin/us/win_title_dst.bin"), lang
        )
        replacements["menu/dst_bin/us/Save_Load_dst.bin"] = localize_save_load_dst(
            arc.get_file("menu/dst_bin/us/Save_Load_dst.bin"), lang
        )
        replacements["menu/dst_bin/us/shop_menu_dst.bin"] = localize_shop_menu_dst(
            arc.get_file("menu/dst_bin/us/shop_menu_dst.bin"), lang
        )
        replacements["menu/dst_bin/us/pub_pubmenu_dst.bin"] = localize_pub_pubmenu_dst(
            arc.get_file("menu/dst_bin/us/pub_pubmenu_dst.bin"), lang
        )
        replacements["menu/dst_bin/us/pub_pubmenu_2_dst.bin"] = localize_pub_pubmenu_2_dst(
            arc.get_file("menu/dst_bin/us/pub_pubmenu_2_dst.bin"), lang
        )
        replacements["menu/dst_bin/us/Hensei_4bit_dst.bin"] = localize_hensei_4bit_dst(
            arc.get_file("menu/dst_bin/us/Hensei_4bit_dst.bin"), lang
        )
        replacements["menu/dst_bin/us/quest_dst.bin"] = localize_quest_dst(
            arc.get_file("menu/dst_bin/us/quest_dst.bin"), lang
        )
        rep4, rep8 = localize_report_dst(
            arc.get_file("menu/dst_bin/us/report_4bit_dst.bin"),
            arc.get_file("menu/dst_bin/us/report_8bit_dst.bin"),
            lang,
        )
        replacements["menu/dst_bin/us/report_4bit_dst.bin"] = rep4
        replacements["menu/dst_bin/us/report_8bit_dst.bin"] = rep8
        replacements["menu/dst_bin/us/auc_foundation_4bit_dst.bin"] = localize_auc_foundation_dst(
            arc.get_file("menu/dst_bin/us/auc_foundation_4bit_dst.bin"), lang
        )
        bt_st, com_sg = localize_bt_status_and_signal(
            arc.get_file("menu/dst_bin/us/bt_battle_status_dst.bin"),
            arc.get_file("menu/dst_bin/us/com_signal_dst.bin"),
            lang,
        )
        replacements["menu/dst_bin/us/bt_battle_status_dst.bin"] = bt_st
        replacements["menu/dst_bin/us/com_signal_dst.bin"] = com_sg
        replacements["menu/dst_bin/us/bt_win_gauge_dst.bin"] = localize_bt_win_gauge(
            arc.get_file("menu/dst_bin/us/bt_win_gauge_dst.bin"), lang
        )

        # 4. Battle Banner .obn Graphics (OBJECTIVE, FORBIDDEN, COMMENCE!, GAME OVER, VIOLATION!)
        for obn_kind, obn_path in [
            ("Battle_Start_1", "battle/bt_title/us/Battle_Start_1.obn"),
            ("Battle_Start_2", "battle/bt_title/us/Battle_Start_2.obn"),
            ("GameOver",       "battle/bt_title/us/GameOver.obn"),
            ("Law_Ihan",       "battle/low/laweff/us/Law_Ihan.obn"),
        ]:
            replacements[obn_path] = localize_battle_obn(obn_kind, arc.get_file(obn_path), lang)
        replacements["battle/st_num/us/ST_00.obn"] = localize_st_00_obn(
            arc.get_file("battle/st_num/us/ST_00.obn"), lang
        )
        print(f"[{lang}] Localized all 17 US DST UI sprite sheets!", flush=True)

    # Map replacements to (fid, list_idx_or_None)
    rep_by_slot = {}
    for name, data in replacements.items():
        assert len(data) % 4 == 0, f"{name} len {len(data)} not multiple of 4"
        fid = filename_crc(name)
        entry = arc.files[fid]
        assert entry is not None, f"Missing slot for {name}"
        kind, payload = entry
        if kind == "single":
            rep_by_slot[(fid, None)] = data
        else:
            matched = False
            for j, (ch, ch_pos, _) in enumerate(payload):
                if ch_pos < len(name) and ord(name[ch_pos]) == ch:
                    rep_by_slot[(fid, j)] = data
                    matched = True
                    break
            assert matched, f"Failed to match list entry for {name}"

    # Rebuild pc.idx + emit FFP1 patch ops (op=0 copy from orig_pc_bin, op=1 zlib new bytes)
    num_ids = len(arc.table)
    idx_header_size = num_ids * 9 + 8
    bottom_off = idx_header_size

    new_idx_top = bytearray(struct.pack("<II", num_ids, 0))
    new_idx_bottom = bytearray()
    ops = []
    cur_bin_off = 0

    for i, (a, b) in enumerate(arc.table):
        if a == 0 and b == 0:
            new_idx_top.extend(b"\x00" * 9)
            continue
        of = (a & 0x3FFFFFF) * 2
        sz = ((a >> 26) + (b & 0xFFFF) * 64) * 4

        if (a & 1) == 1:
            index = (of // 4) - arc.extra_start
            entries = arc.bottom[index]
            new_idx_bottom.append(len(entries))
            for j, (e_off, e_sz, ch, ch_pos) in enumerate(entries):
                orig_sz = sz if e_sz == 0 else e_sz
                rep = rep_by_slot.get((i, j))
                fsize = len(rep) if rep is not None else orig_sz

                new_idx_bottom.extend(struct.pack("<I", cur_bin_off // 4))
                if j == 0:
                    ea, eb = encode_table_id(bottom_off * 4, fsize)
                    new_idx_top.extend(struct.pack("<I", ea + 1))
                    new_idx_top.extend(struct.pack("<HB", eb & 0xFFFF, 0x42))
                    new_idx_top.extend(b"\x00\x00")
                else:
                    new_idx_bottom.extend(struct.pack("<II", fsize // 4, 0))
                new_idx_bottom.extend(struct.pack("<BBB", ch, ch_pos, 0))

                if rep is not None:
                    ops.append((1, cur_bin_off, rep))
                else:
                    ops.append((0, cur_bin_off, e_off, orig_sz))
                cur_bin_off = align32(cur_bin_off + fsize)
            bottom_off = len(new_idx_bottom) + idx_header_size
        else:
            rep = rep_by_slot.get((i, None))
            fsize = len(rep) if rep is not None else sz
            ea, eb = encode_table_id(cur_bin_off, fsize)
            new_idx_top.extend(struct.pack("<I", ea))
            new_idx_top.extend(struct.pack("<HB", eb & 0xFFFF, 0x42))
            new_idx_top.extend(b"\x00\x00")

            if rep is not None:
                ops.append((1, cur_bin_off, rep))
            else:
                ops.append((0, cur_bin_off, of, sz))
            cur_bin_off = align32(cur_bin_off + fsize)

    new_pc_idx = bytearray(new_idx_top + new_idx_bottom)
    while len(new_pc_idx) % 4 != 0:
        new_pc_idx.append(0)
    new_pc_idx = bytes(new_pc_idx)
    z_idx = zlib.compress(new_pc_idx, level=9)

    out_path = os.path.join(DIST_TRANS_DIR, f"ffta2_{lang}.ffpatch")
    with open(out_path, "wb") as f:
        f.write(b"FFP1")
        f.write(struct.pack("<IIII", len(new_pc_idx), cur_bin_off, len(z_idx), len(ops)))
        f.write(z_idx)
        for op in ops:
            if op[0] == 0:
                _, dst_off, src_off, length = op
                f.write(struct.pack("<BIII", 0, dst_off, src_off, length))
            else:
                _, dst_off, raw = op
                zraw = zlib.compress(raw, level=9)
                f.write(struct.pack("<BIII", 1, dst_off, len(raw), len(zraw)))
                f.write(zraw)

    size_mb = os.path.getsize(out_path) / (1024 * 1024)
    # Keep root translations/ in sync with dist/translations/
    root_copy = os.path.join(TRANS_DIR, f"ffta2_{lang}.ffpatch")
    if os.path.abspath(root_copy) != os.path.abspath(out_path):
        import shutil
        shutil.copy2(out_path, root_copy)
    print(f"[{lang}] WROTE {out_path} & {root_copy} ({size_mb:.2f} MB, {len(ops)} ops, new pc.bin={cur_bin_off} bytes)", flush=True)


if __name__ == "__main__":
    for lang in sys.argv[1:] or ["en", "ru", "uk"]:
        build_ffpatch(ROM_PATH, lang)

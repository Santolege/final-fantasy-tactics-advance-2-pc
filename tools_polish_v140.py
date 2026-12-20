import json
import re
import struct
import sys
import time
import ndspy.rom

sys.path.insert(0, r"D:\AI\ffta2-pc")
from tools_ffta2_inspect import Ffta2Archive, unpack_idx_pak, decode_str

ROM_PATH = r"D:\Games\Emu\NDS\Final Fantasy Tactics A2 - Grimoire of the Rift (US).nds"
RU_PATH = r"D:\AI\ffta2-pc\translations\strings_ru.json"
UK_PATH = r"D:\AI\ffta2-pc\translations\strings_uk.json"

TAG_RE = re.compile(r"\\(?:end|endPage|endOption|squareleft|squareright|small[2-5]|c[0-9A-Fa-f]{2}:[0-9A-Fa-f]{2})\\|<[0-9A-Fa-f]{2}>")
TAIL_RE = re.compile(r"((?:\\c[0-9A-Fa-f]{2}:[0-9A-Fa-f]{2}\\|\\end\\)+)$")
LEAD_TAG_RE = re.compile(r"^((?:\\c[0-9A-Fa-f]{2}:[0-9A-Fa-f]{2}\\)+)")

EXACT_V140 = {
    "You can only accept 15 quests at a time. To accept\nan additional quest, you must first complete or\ncancel one of your current quests.\\cC9:00\\\\end\\": (
        "Одновременно можно принять не более 15 заданий.\nЧтобы взять новое, сначала выполните или отмените\nодно из текущих заданий.\\cC9:00\\\\end\\",
        "Одночасно можна прийняти не більше 15 завдань.\nЩоб узяти нове, спершу виконайте або скасуйте\nодне з поточних завдань.\\cC9:00\\\\end\\",
    ),
    "Grants immunity to POISON, BLINDNESS, SILENCE,\nIMMOBILIZE, DISABLE, CONFUSE, CHARM, DOOM, STONE,\nBERSERK, SLEEP, SLOW, STOP, and TOAD.\\cC2:00\\\\end\\": (
        "Даёт иммунитет к Яду, Слепоте, Немоте, Путам,\nБессилию, Конфузу, Чарам, Року, Камню, Берсерку,\nСну, Замедлению, Стопу и Жабе.\\cC2:00\\\\end\\",
        "Дає імунітет до Отрути, Сліпоти, Німоти, Пут,\nБезсилля, Конфузу, Чарів, Приречення, Каменю,\nБерсерку, Сну, Сповільнення, Стопу та Жаби.\\cC2:00\\\\end\\",
    ),
    "Concentrate solely on protecting one's self. Raises\nDEFENSE and RESISTANCE, and halves damage from all\nattacks until the user's next turn.\\cC2:00\\\\end\\": (
        "Полная концентрация на защите. Повышает Защиту\nи Сопротивление, снижая вдвое весь урон\nдо следующего хода.\\cC2:00\\\\end\\",
        "Повна концентрація на захисті. Підвищує Захист\nта Опір, зменшуючи вдвічі всю шкоду\nдо наступного ходу.\\cC2:00\\\\end\\",
    ),
}


def wrap_to_width(text: str, max_vis: int) -> list:
    words = text.split(" ")
    lines, cur = [], ""
    for w in words:
        cand = (cur + " " + w) if cur else w
        if len(TAG_RE.sub("", cand)) <= max_vis or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def max_page_lines(s: str) -> int:
    mx = 1
    for pg in s.split("\\endPage\\\\end\\"):
        if "\\endOption\\" in pg or "\\cC7:" in pg:
            continue
        nl = pg.count("\n") + 1
        if nl > mx:
            mx = nl
    return mx


def reflow_jd_card(en: str, tr: str, keep_title_line: bool = False) -> str:
    """Reflow wide JD_message_0 info-box pages (44..48 visible chars/line) so they fit in <=3 lines!"""
    pages = tr.split("\\endPage\\\\end\\")
    new_pages = []
    changed = False
    for pi, pg in enumerate(pages):
        if "\\endOption\\" in pg or "\\cC7:" in pg or (pg.count("\n") + 1) <= 3:
            new_pages.append(pg)
            continue
        changed = True
        lead = ""
        m_lead = LEAD_TAG_RE.match(pg)
        if m_lead:
            lead = m_lead.group(1)
            pg_body = pg[m_lead.end():]
        else:
            pg_body = pg
        tail = ""
        m_tail = TAIL_RE.search(pg_body)
        if m_tail:
            tail = m_tail.group(1)
            pg_body = pg_body[:m_tail.start()]

        if keep_title_line and pi == 0 and "\n" in pg_body:
            title_ln, rest = pg_body.split("\n", 1)
            flat = re.sub(r"\s*\n\s*", " ", rest).strip()
            lines = [title_ln.strip()] + wrap_to_width(flat, 44)
            if len(lines) > 3:
                lines = [title_ln.strip()] + wrap_to_width(flat, 48)
        else:
            flat = re.sub(r"\s*\n\s*", " ", pg_body).strip()
            lines = wrap_to_width(flat, 44)
            if len(lines) > 3:
                lines = wrap_to_width(flat, 48)

        if len(lines) <= 3:
            new_pages.append(lead + "\n".join(lines) + tail)
        else:
            # Cleanly split remaining very long descriptions across pages (<=3 lines each)
            chunks = [lines[i:i + 3] for i in range(0, len(lines), 3)]
            for ci, ch in enumerate(chunks):
                p_lead = lead if ci == 0 else ""
                p_tail = tail if ci == len(chunks) - 1 else ""
                new_pages.append(p_lead + "\n".join(ch) + p_tail)
    return "\\endPage\\\\end\\".join(new_pages) if changed else tr


def main():
    t0 = time.time()
    ru_map = json.load(open(RU_PATH, encoding="utf-8"))
    uk_map = json.load(open(UK_PATH, encoding="utf-8"))

    # 1. Strip stray \u200B / \u0301 globally and apply EXACT_V140
    for en in list(ru_map.keys()):
        if en in EXACT_V140:
            ru_map[en], uk_map[en] = EXACT_V140[en]
        if "\u200B" in ru_map[en] or "\u0301" in ru_map[en]:
            ru_map[en] = ru_map[en].replace("\u200B", "").replace("\u0301", "")
        if "\u200B" in uk_map[en] or "\u0301" in uk_map[en]:
            uk_map[en] = uk_map[en].replace("\u200B", "").replace("\u0301", "")

    # 2. Reflow all JD_message_0 SF[30..54] 4+ line descriptions
    rom = ndspy.rom.NintendoDSRom.fromFile(ROM_PATH)
    arc = Ffta2Archive(rom.getFileByName("master/pc.idx"), rom.getFileByName("master/pc.bin"))
    jd = unpack_idx_pak(arc.get_file("system/rom/JD_message_rom_0.idx"), arc.get_file("system/rom/JD_message_0.pak"))

    ru_fixed = uk_fixed = 0
    jd_keys = []
    seen = set()
    for sfi in range(30, len(jd)):
        sf = jd[sfi]
        if not sf or len(sf) < 2:
            continue
        cnt = struct.unpack_from("<H", sf, 0)[0]
        for i in range(cnt):
            sl, so, _ = struct.unpack_from("<IIH", sf, 2 + i * 10)
            en = decode_str(sf[so:so + sl])
            if en in seen or "AAAA" in en or "\\cC7:" in en:
                continue
            seen.add(en)
            jd_keys.append((sfi, en))

    for sfi, en in jd_keys:
        if max_page_lines(en) <= 3:
            keep_t = (sfi == 35)  # Quest cards in SF[35] start with a Title line
            if en in ru_map and max_page_lines(ru_map[en]) >= 4:
                ru_map[en] = reflow_jd_card(en, ru_map[en], keep_title_line=keep_t)
                ru_fixed += 1
            if en in uk_map and max_page_lines(uk_map[en]) >= 4:
                uk_map[en] = reflow_jd_card(en, uk_map[en], keep_title_line=keep_t)
                uk_fixed += 1

    rem_ru = sum(1 for _, en in jd_keys if max_page_lines(en) <= 3 and en in ru_map and max_page_lines(ru_map[en]) >= 4)
    rem_uk = sum(1 for _, en in jd_keys if max_page_lines(en) <= 3 and en in uk_map and max_page_lines(uk_map[en]) >= 4)
    print(f"Reflowed JD_message_0 SF[30..54] 4+ line cards: RU={ru_fixed} (rem={rem_ru}), UK={uk_fixed} (rem={rem_uk})", flush=True)

    with open(RU_PATH, "w", encoding="utf-8") as f:
        json.dump(ru_map, f, ensure_ascii=False, indent=0)
    with open(UK_PATH, "w", encoding="utf-8") as f:
        json.dump(uk_map, f, ensure_ascii=False, indent=0)
    print(f"DONE in {time.time() - t0:.2f}s!", flush=True)


if __name__ == "__main__":
    main()

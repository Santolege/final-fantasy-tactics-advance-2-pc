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

EXACT_V130 = {
    "Vitals Shot": ("Прицельный выстрел", "Прицільний постріл"),
    "Artifice's Embrace": ("Объятия ремесла", "Обійми ремесла"),
    "Swipe": ("Хлёсткий удар", "Хльосткий удар"),
    "Hibernate": ("Спячка", "Сплячка"),
    "Elfin Bow": ("Эльфийский лук", "Ельфійський лук"),
    "Prime Tanned Hide": ("Отборная кожа", "Добірна шкіра"),
    "Quality Lumber": ("Качеств. древесина", "Якісна деревина"),
    "Aged Turtle Shell": ("Старый панцирь", "Старий панцир"),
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


def fix_4line_pages(tr: str) -> str:
    """Reflow any >=4-line dialogue page to fit <=3 lines at width 38; if still >=4 lines, split cleanly with \\endPage\\\\end\\!"""
    pages = tr.split("\\endPage\\\\end\\")
    new_pages = []
    changed = False
    for pg in pages:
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

        flat = re.sub(r"\s*\n\s*", " ", pg_body).strip()
        lines = wrap_to_width(flat, 38)
        if len(lines) <= 3:
            new_pages.append(lead + "\n".join(lines) + tail)
        else:
            # Split cleanly into chunks of at most 3 lines per speech bubble page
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

    # 1. Apply EXACT_V130 & fix any stray typo "стрільецький"
    for en in list(ru_map.keys()):
        if en in EXACT_V130:
            ru_map[en], uk_map[en] = EXACT_V130[en]
        if "стрільецький" in uk_map[en]:
            uk_map[en] = uk_map[en].replace("стрільецький ", "").replace("стрільецький", "")

    # 2. Scan ev_msg0.pak and fix ALL >=4-line pages when EN had <=3 lines
    rom = ndspy.rom.NintendoDSRom.fromFile(ROM_PATH)
    arc = Ffta2Archive(rom.getFileByName("master/pc.idx"), rom.getFileByName("master/pc.bin"))
    ev = unpack_idx_pak(arc.get_file("event/rom/ev_msg0_rom.idx"), arc.get_file("event/rom/ev_msg0.pak"))

    ev_keys = set()
    for sf in ev:
        if not sf or len(sf) < 2:
            continue
        cnt = struct.unpack_from("<H", sf, 0)[0]
        for i in range(cnt):
            sl, so, _ = struct.unpack_from("<IIH", sf, 2 + i * 10)
            en = decode_str(sf[so:so + sl])
            if "AAAA" not in en:
                ev_keys.add(en)

    ru_fixed = 0
    uk_fixed = 0
    for en in ev_keys:
        if max_page_lines(en) <= 3:
            if en in ru_map and max_page_lines(ru_map[en]) >= 4:
                ru_map[en] = fix_4line_pages(ru_map[en])
                ru_fixed += 1
            if en in uk_map and max_page_lines(uk_map[en]) >= 4:
                uk_map[en] = fix_4line_pages(uk_map[en])
                uk_fixed += 1

    # Verify remaining >=4-line pages
    rem_ru = sum(1 for en in ev_keys if max_page_lines(en) <= 3 and en in ru_map and max_page_lines(ru_map[en]) >= 4)
    rem_uk = sum(1 for en in ev_keys if max_page_lines(en) <= 3 and en in uk_map and max_page_lines(uk_map[en]) >= 4)
    print(f"Fixed 4+ line bubble overflows: RU={ru_fixed} (rem={rem_ru}), UK={uk_fixed} (rem={rem_uk})", flush=True)

    with open(RU_PATH, "w", encoding="utf-8") as f:
        json.dump(ru_map, f, ensure_ascii=False, indent=0)
    with open(UK_PATH, "w", encoding="utf-8") as f:
        json.dump(uk_map, f, ensure_ascii=False, indent=0)
    print(f"DONE in {time.time() - t0:.2f}s!", flush=True)


if __name__ == "__main__":
    main()

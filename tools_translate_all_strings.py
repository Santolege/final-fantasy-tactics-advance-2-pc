import concurrent.futures
import json
import os
import re
import struct
import sys
import time
import urllib.parse
import urllib.request
import ndspy.rom

sys.path.insert(0, r"D:\AI\ffta2-pc")
from tools_ffta2_inspect import Ffta2Archive, unpack_idx_pak, decode_str

ROM_PATH = r"D:\Games\Emu\NDS\Final Fantasy Tactics A2 - Grimoire of the Rift (US).nds"
OUT_DIR = r"D:\AI\ffta2-pc\translations"
os.makedirs(OUT_DIR, exist_ok=True)

TAG_RE = re.compile(r"\\(?:end|endPage|endOption|squareleft|squareright|small[2-5]|c[0-9A-Fa-f]{2}:[0-9A-Fa-f]{2})\\")

GLOSSARY_RU = [
    ("Лузо", "Лусо"), ("Люсо", "Лусо"), ("Адель", "Адель"),
    ("Ивалис", "Ивалис"), ("Ивализ", "Ивалис"), ("Бангаа", "Банга"),
    ("Виера", "Виера"), ("Мугл", "Мугл"), ("Чокобо", "Чокобо"),
    ("Гримуар", "Гримуар"), ("Гил", "Гил"),
]
GLOSSARY_UK = [
    ("Лузо", "Лусо"), ("Люсо", "Лусо"), ("Адель", "Адель"),
    ("Іваліс", "Іваліс"), ("Іваліз", "Іваліс"), ("Бангаа", "Банга"),
    ("Вієра", "Вієра"), ("Мугл", "Мугл"), ("Чокобо", "Чокобо"),
    ("Гримуар", "Гримуар"),
]


def extract_unique_strings():
    en_path = os.path.join(OUT_DIR, "strings_en.json")
    if os.path.exists(en_path):
        return json.load(open(en_path, encoding="utf-8"))

    rom = ndspy.rom.NintendoDSRom.fromFile(ROM_PATH)
    arc = Ffta2Archive(rom.getFileByName("master/pc.idx"), rom.getFileByName("master/pc.bin"))

    uniq = []
    seen = set()
    for idx_n, pak_n, is_tbl in [
        ("system/rom/JD_message_rom_0.idx", "system/rom/JD_message_0.pak", True),
        ("event/rom/ev_msg0_rom.idx", "event/rom/ev_msg0.pak", True),
        ("system/rom/JH_questtext_rom_0.idx", "system/rom/JH_questtext_0.pak", False),
        ("system/rom/JH_uwasatext_rom_0.idx", "system/rom/JH_uwasatext_0.pak", False),
        ("system/rom/JH_freepapermes_rom_0.idx", "system/rom/JH_freepapermes_0.pak", False),
    ]:
        for sf in unpack_idx_pak(arc.get_file(idx_n), arc.get_file(pak_n)):
            if not sf:
                continue
            if is_tbl:
                c = struct.unpack_from("<H", sf, 0)[0]
                for i in range(c):
                    sl, so, _ = struct.unpack_from("<IIH", sf, 2 + i * 10)
                    s = decode_str(sf[so:so + sl])
                    if s and s != "\\end\\" and s not in seen:
                        seen.add(s)
                        uniq.append(s)
            else:
                if len(sf) >= 14:
                    sl = struct.unpack_from("<I", sf, 4)[0]
                    s = decode_str(sf[14:14 + sl])
                    if s and s != "\\end\\" and s not in seen:
                        seen.add(s)
                        uniq.append(s)

    with open(en_path, "w", encoding="utf-8") as f:
        json.dump(uniq, f, ensure_ascii=False)
    print(f"Extracted {len(uniq)} unique strings to {en_path}", flush=True)
    return uniq


def protect_tags(s: str):
    tags = []
    def repl(m):
        idx = len(tags)
        tags.append(m.group(0))
        return f"@@{idx}@@"
    # Also replace literal newlines with @@NL@@ so batch separator stays clean
    masked = TAG_RE.sub(repl, s).replace("\n", " @@NL@@ ")
    return masked, tags


def restore_tags(s: str, tags):
    s = re.sub(r"\s*@@\s*NL\s*@@\s*", "\n", s)
    for i, t in enumerate(tags):
        s = re.sub(rf"@@\s*{i}\s*@@", lambda _, val=t: val, s)
    # Clean any stray @@ artifacts
    return s


def gtranslate_request(text: str, target_lang: str) -> str:
    url = "https://translate.googleapis.com/translate_a/single"
    data = urllib.parse.urlencode({
        "client": "gtx",
        "sl": "en",
        "tl": target_lang,
        "dt": "t",
        "q": text,
    }).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                obj = json.loads(resp.read().decode("utf-8"))
                return "".join(seg[0] for seg in obj[0] if seg and seg[0])
        except Exception:
            time.sleep(0.5 * (attempt + 1))
    return text


def apply_glossary(s: str, lang: str) -> str:
    gl = GLOSSARY_RU if lang == "ru" else GLOSSARY_UK
    for a, b in gl:
        if a != b and a in s:
            s = s.replace(a, b)
    return s


def translate_batch(batch_items, lang: str):
    # batch_items: list of (orig_str, masked_str, tags)
    sep = "\n[[[SEP]]]\n"
    joined = sep.join(item[1] for item in batch_items)
    translated = gtranslate_request(joined, lang)
    parts = re.split(r"\s*\[\[\[\s*SEP\s*\]\]\]\s*", translated)

    results = {}
    if len(parts) == len(batch_items):
        for (orig, _, tags), tr_part in zip(batch_items, parts):
            res = apply_glossary(restore_tags(tr_part.strip(), tags), lang)
            results[orig] = res
    else:
        # Fallback: split into smaller sub-batches of 5
        if len(batch_items) > 1:
            mid = len(batch_items) // 2
            results.update(translate_batch(batch_items[:mid], lang))
            results.update(translate_batch(batch_items[mid:], lang))
        else:
            orig, masked, tags = batch_items[0]
            tr_single = gtranslate_request(masked, lang)
            results[orig] = apply_glossary(restore_tags(tr_single.strip(), tags), lang)
    return results


def translate_language(strings, lang: str):
    out_path = os.path.join(OUT_DIR, f"strings_{lang}.json")
    done = {}
    if os.path.exists(out_path):
        done = json.load(open(out_path, encoding="utf-8"))
    todo = [s for s in strings if s not in done]
    print(f"[{lang}] Total={len(strings)}, already done={len(done)}, remaining={len(todo)}", flush=True)
    if not todo:
        return done

    # Build batches of up to ~3200 chars or 22 strings
    batches = []
    cur = []
    cur_len = 0
    for s in todo:
        # Skip strings that have zero Latin letters (numbers, symbols, control-only)
        masked, tags = protect_tags(s)
        stripped = re.sub(r"@@\w+@@", "", masked)
        if not re.search(r"[A-Za-z]", stripped):
            done[s] = s
            continue
        if cur and (len(cur) >= 22 or cur_len + len(masked) > 3200):
            batches.append(cur)
            cur = []
            cur_len = 0
        cur.append((s, masked, tags))
        cur_len += len(masked) + 12
    if cur:
        batches.append(cur)

    print(f"[{lang}] Translating {len(batches)} batches with 12 threads...", flush=True)
    t0 = time.time()
    completed = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        futs = {ex.submit(translate_batch, b, lang): idx for idx, b in enumerate(batches)}
        for fut in concurrent.futures.as_completed(futs):
            res = fut.result()
            done.update(res)
            completed += 1
            if completed % 40 == 0 or completed == len(batches):
                with open(out_path, "w", encoding="utf-8") as f:
                    json.dump(done, f, ensure_ascii=False)
                elapsed = time.time() - t0
                print(f"[{lang}] {completed}/{len(batches)} batches ({len(done)}/{len(strings)} strings) in {elapsed:.1f}s", flush=True)
    return done


if __name__ == "__main__":
    strings = extract_unique_strings()
    translate_language(strings, "ru")
    translate_language(strings, "uk")
    print("ALL TRANSLATIONS COMPLETE!", flush=True)

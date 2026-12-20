import glob
import json
import os
import re
import sys
import time

for _dll in glob.glob(r"C:\Users\santo\AppData\Local\Programs\Python\Python313\Lib\site-packages\nvidia\**\bin", recursive=True):
    os.add_dll_directory(_dll)
    os.environ["PATH"] = _dll + ";" + os.environ["PATH"]

import ctranslate2
import sentencepiece as spm
from huggingface_hub import snapshot_download

sys.path.insert(0, r"D:\AI\ffta2-pc")
from tools_proofread_translations import (
    TAG_RE, SPLIT_TAG_AND_SYM_RE, HAS_CYR_RE,
    prepare_ru_for_uk_mt, postprocess_uk, wrap_lines, fix_option_buttons,
)

RU_PATH = r"D:\AI\ffta2-pc\translations\strings_ru.json"
UK_PATH = r"D:\AI\ffta2-pc\translations\strings_uk.json"
UK_MODEL_DIR = r"D:\AI\ffta2-pc\build\ct2_ru_uk"

KUPO_TAIL_RE = re.compile(r"([,\s]*[Кк]упо(?:-[Пп]о)?[!?.]*)$")

EXACT_V110 = {
    # Characters & Bosses (SF[0])
    "Al-Cid": ("Аль-Сид", "Аль-Сід"),
    "Mewt": ("Мьют", "М'ют"),
    "Blanch": ("Бланш", "Бланш"),
    "Monid": ("Монид", "Монід"),
    "Lightland Warder": ("Страж Светоземья", "Вартовий Світозем'я"),
    "Gaiasea Warder": ("Страж Гайасеи", "Вартовий Гайасеї"),
    "Flaresky Warder": ("Страж Пылающего Неба", "Вартовий Палкого Неба"),
    "Fury": ("Ярость", "Лють"),
    # Classic FF Spells, Items & Abilities (SF[3])
    "Mirror Potion": ("Зеркальное зелье", "Дзеркальне зілля"),
    "Mirror Hi-Potion": ("Зерк. суперзелье", "Дзерк. суперзілля"),
    "Mirror X-Potion": ("Зерк. мегазелье", "Дзерк. мегазілля"),
    "Mirror Ether": ("Зеркальный эфир", "Дзеркальний ефір"),
    "Mirror Elixir": ("Зеркальный эликсир", "Дзеркальний еліксир"),
    "Rend Power": ("Слом силы", "Злам сили"),
    "Rend Magick": ("Слом магии", "Злам магії"),
    "Rend MP": ("Слом MP", "Злам MP"),
    "Rend Speed": ("Слом скорости", "Злам швидкості"),
    "Rend Weapon": ("Слом оружия", "Злам зброї"),
    "Rend Armor": ("Слом брони", "Злам броні"),
    "Mug": ("Грабёж", "Грабіж"),
    "Mug Gil": ("Грабёж гил", "Грабіж гіл"),
    "Steal Items": ("Кража предмета", "Крадіжка предмета"),
    "Steal Gil": ("Кража гил", "Крадіжка гіл"),
    "Steal Accessory": ("Кража аксессуара", "Крадіжка аксесуара"),
    "Steal Limelight": ("Перехват внимания", "Перехоплення уваги"),
    "Cure": ("Исцеление", "Зцілення"),
    "Cura": ("Исцеление+", "Зцілення+"),
    "Curaga": ("Исцеление++", "Зцілення++"),
    "Raise": ("Воскрешение", "Воскресіння"),
    "Arise": ("Полн. воскрешение", "Повне воскресіння"),
    "Blizzard": ("Метель", "Завірюха"),
    "Blizzara": ("Близзара", "Бліззара"),
    "Blizzaga": ("Близзага", "Бліззага"),
    "Air Render": ("Разрез воздуха", "Розріз повітря"),
    "Earth Render": ("Разлом земли", "Розлом землі"),
    "Thunder Breath": ("Громовое дыхание", "Громовий подих"),
    "Blizzard Tackle": ("Ледяной таран", "Крижаний таран"),
    "Ultima Shot": ("Выстрел Ультима", "Постріл Ультима"),
    "Ultima Sword": ("Меч Ультима", "Меч Ультима"),
    "Ultima Blow": ("Удар Ультима", "Удар Ультима"),
    "Holy": ("Святость", "Святість"),
    "Potion Shell": ("Снаряд зелья", "Снаряд зілля"),
    "Ether Shell": ("Снаряд эфира", "Снаряд ефіру"),
    "Drain": ("Вытягивание", "Витягування"),
    "Thunder Flare Tome": ("Том Громовой Вспышки", "Том Громового Спалаху"),
    # Specific truncated RU/UK lines seen in audit
    "Steal the target's accumulated Smash Gauge points.\\cC2:00\\\\end\\": (
        "Крадёт накопленные целью очки шкалы удара.\\cC2:00\\\\end\\",
        "Краде накопичені ціллю очки шкали удару.\\cC2:00\\\\end\\",
    ),
}


def vis_len(s: str) -> int:
    return len(TAG_RE.sub("", s).strip())


def main():
    t0 = time.time()
    ru_map = json.load(open(RU_PATH, encoding="utf-8"))
    uk_map = json.load(open(UK_PATH, encoding="utf-8"))

    # 1. Apply EXACT_V110 and fix "Лев. <N>" -> "Ур. <N>" / "Рів. <N>" globally
    lv_fixed = 0
    for en in list(ru_map.keys()):
        if en in EXACT_V110:
            ru_map[en], uk_map[en] = EXACT_V110[en]
            continue
        if "Lv." in en or "Lv " in en:
            if "Лев." in ru_map[en]:
                ru_map[en] = ru_map[en].replace("Лев.", "Ур.")
                lv_fixed += 1
            if "Лев." in uk_map[en]:
                uk_map[en] = uk_map[en].replace("Лев.", "Рів.")
                lv_fixed += 1
    print(f"Applied {len(EXACT_V110)} FF spell/character fixes and {lv_fixed} 'Lv.' fixes", flush=True)

    # 2. Fix all remaining truncated UK strings (<62% of RU visible length when RU >= 22 chars)
    #    especially Moogle lines ending in ", Купо!"
    rem_keys = [
        en for en, r_cur in ru_map.items()
        if "AAAA" not in en and en not in EXACT_V110
        and vis_len(r_cur) >= 22 and vis_len(uk_map[en]) < vis_len(r_cur) * 0.62
    ]
    print(f"Remaining truncated UK strings to fix: {len(rem_keys)}", flush=True)

    if rem_keys:
        hf_uk = snapshot_download("Helsinki-NLP/opus-mt-ru-uk", allow_patterns=["*.spm", "*.json"])
        sp_ru_src = spm.SentencePieceProcessor(model_file=os.path.join(hf_uk, "source.spm"))
        sp_uk_tgt = spm.SentencePieceProcessor(model_file=os.path.join(hf_uk, "target.spm"))
        ct2_ru_uk = ctranslate2.Translator(UK_MODEL_DIR, device="cuda", compute_type="int8")

        parsed = {}
        segs_to_tr = set()
        for en in rem_keys:
            r_cur = ru_map[en]
            parts = []
            pos = 0
            for m in SPLIT_TAG_AND_SYM_RE.finditer(r_cur):
                if m.start() > pos:
                    chunk = r_cur[pos:m.start()]
                    m_ws = re.match(r"^(\s*)(.*?)(\s*)$", chunk, re.DOTALL)
                    lead, core, trail = m_ws.group(1), m_ws.group(2), m_ws.group(3)
                    joined = re.sub(r"\s*\n\s*", " ", core)
                    # Strip trailing ", Купо!" so opus-mt-ru-uk doesn't collapse the whole sentence!
                    kupo_tail = ""
                    mk = KUPO_TAIL_RE.search(joined)
                    if mk and mk.start() > 4:
                        kupo_tail = mk.group(1)
                        joined = joined[:mk.start()].rstrip(", ")
                    prep = prepare_ru_for_uk_mt(joined, en) if HAS_CYR_RE.search(joined) else joined
                    parts.append(("T", lead, prep, kupo_tail, trail, "\n" in core))
                    if HAS_CYR_RE.search(prep):
                        segs_to_tr.add(prep)
                parts.append(("D", m.group(0)))
                pos = m.end()
            if pos < len(r_cur):
                chunk = r_cur[pos:]
                m_ws = re.match(r"^(\s*)(.*?)(\s*)$", chunk, re.DOTALL)
                lead, core, trail = m_ws.group(1), m_ws.group(2), m_ws.group(3)
                joined = re.sub(r"\s*\n\s*", " ", core)
                kupo_tail = ""
                mk = KUPO_TAIL_RE.search(joined)
                if mk and mk.start() > 4:
                    kupo_tail = mk.group(1)
                    joined = joined[:mk.start()].rstrip(", ")
                prep = prepare_ru_for_uk_mt(joined, en) if HAS_CYR_RE.search(joined) else joined
                parts.append(("T", lead, prep, kupo_tail, trail, "\n" in core))
                if HAS_CYR_RE.search(prep):
                    segs_to_tr.add(prep)
            parsed[en] = parts

        seg_list = sorted(segs_to_tr)
        toks = [sp_ru_src.encode(s, out_type=str) + ["</s>"] for s in seg_list]
        res_list = ct2_ru_uk.translate_batch(toks, batch_type="tokens", max_batch_size=3072, beam_size=4, length_penalty=1.5, max_decoding_length=160, repetition_penalty=1.15)
        seg_map = {}
        for s, res in zip(seg_list, res_list):
            hyp = [t for t in res.hypotheses[0] if t != "</s>"]
            u = sp_uk_tgt.decode(hyp).strip()
            seg_map[s] = u if u else s

        fixed = 0
        for en, parts in parsed.items():
            out = []
            for p in parts:
                if p[0] == "D":
                    out.append(p[1])
                else:
                    _, lead, prep, kupo_tail, trail, had_nl = p
                    u = seg_map.get(prep, prep)
                    if kupo_tail:
                        u = u.rstrip(".!? ") + kupo_tail
                    if had_nl and len(u) > 35:
                        u = wrap_lines(u, 35)
                    out.append(lead + u + trail)
            new_u = postprocess_uk(en, fix_option_buttons(en, "".join(out), "uk"))
            if vis_len(new_u) > vis_len(uk_map[en]):
                uk_map[en] = new_u
                fixed += 1
        print(f"Fixed {fixed} / {len(rem_keys)} remaining truncated UK lines!", flush=True)

    rem_after = sum(1 for en, r_cur in ru_map.items() if "AAAA" not in en and vis_len(r_cur) >= 25 and vis_len(uk_map[en]) < vis_len(r_cur) * 0.58)
    print(f"Final severely truncated UK (<58% of RU): {rem_after}", flush=True)

    with open(RU_PATH, "w", encoding="utf-8") as f:
        json.dump(ru_map, f, ensure_ascii=False, indent=0)
    with open(UK_PATH, "w", encoding="utf-8") as f:
        json.dump(uk_map, f, ensure_ascii=False, indent=0)
    print(f"DONE in {time.time() - t0:.1f}s!", flush=True)


if __name__ == "__main__":
    main()

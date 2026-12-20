import glob
import json
import os
import re
import struct
import sys
import time

for _dll in glob.glob(r"C:\Users\santo\AppData\Local\Programs\Python\Python313\Lib\site-packages\nvidia\**\bin", recursive=True):
    os.add_dll_directory(_dll)
    os.environ["PATH"] = _dll + ";" + os.environ["PATH"]

import ctranslate2
import ndspy.rom
import sentencepiece as spm
from huggingface_hub import snapshot_download

sys.path.insert(0, r"D:\AI\ffta2-pc")
from tools_ffta2_inspect import Ffta2Archive, unpack_idx_pak, decode_str
from tools_proofread_translations import (
    TAG_RE, SPLIT_TAG_AND_SYM_RE, HAS_CYR_RE,
    prepare_ru_for_uk_mt, postprocess_uk, wrap_lines, fix_option_buttons,
)

ROM_PATH = r"D:\Games\Emu\NDS\Final Fantasy Tactics A2 - Grimoire of the Rift (US).nds"
RU_PATH = r"D:\AI\ffta2-pc\translations\strings_ru.json"
UK_PATH = r"D:\AI\ffta2-pc\translations\strings_uk.json"
UK_MODEL_DIR = r"D:\AI\ffta2-pc\build\ct2_ru_uk"

REP_RE = re.compile(r"(.)\1{5,}")
SENT_SPLIT_RE = re.compile(r"(?<=[.!?…])\s+(?=[А-ЯЁA-Z«\"(*—-])")

# Curated fixes for Command Sets (SF[2]), Clans (SF[13]), Bazaar Categories (SF[24]), and truncated RU lines
EXACT_POLISH = {
    # Command Sets (SF[2])
    "Flair": ("Искусство клинка", "Майстерність клинка"),
    "Intercession": ("Заступничество", "Заступництво"),
    "Sleight of Hand": ("Ловкость рук", "Спритність рук"),
    "Beast Lore": ("Знание зверей", "Знання звірів"),
    "Summoning Magick": ("Магия призыва", "Магія приклику"),
    "Cannonry": ("Артиллерия", "Артилерія"),
    "Savagery": ("Ярость", "Лють"),
    "Brutality": ("Жестокость", "Жорстокість"),
    "Thievery": ("Воровство", "Крадіжка"),
    "Chivalry": ("Рыцарство", "Лицарство"),
    "Sparring": ("Спарринг", "Спаринг"),
    "Ballistics": ("Баллистика", "Балістика"),
    # Clans (SF[13])
    "The Bonga Bugle": ("«Вестник Бонги»", "«Вісник Бонги»"),
    "Komodo Potions": ("Зелья Комодо", "Зілля Комодо"),
    "Culinary Crusade": ("Кулинарный поход", "Кулінарний похід"),
    "House Prost": ("Дом Проста", "Дім Проста"),
    "House Bowen": ("Дом Боуэна", "Дім Боуена"),
    "The Yellow Wings": ("Жёлтые Крылья", "Жовті Крила"),
    "Galerria Jewelers": ("Ювелиры Галеррии", "Ювеліри Галеррії"),
    "Chita's Weaponers": ("Оружейники Читы", "Зброярі Чіти"),
    "Nu Mou Nobles": ("Знать Ну Моу", "Знать Ну Моу"),
    "Goug Consortium": ("Консорциум Гоуга", "Консорціум Гоуга"),
    "Kthili Surveyors": ("Разведчики Ктили", "Розвідники Ктілі"),
    "Moogle Porters": ("Муглы-носильщики", "Мугли-носії"),
    "Pub Association": ("Гильдия таверн", "Гільдія таверн"),
    # Bazaar Categories (SF[24])
    "Apprentice Weapons": ("Оружие ученика", "Зброя учня"),
    "Thunder's Cry": ("Крик Грома", "Крик Грому"),
    "Storm-forged Armaments": ("Грозовое оружие", "Грозова зброя"),
    "Mark of the Goddess": ("Знак Богини", "Знак Богині"),
    "Time-tested Rods": ("Проверенные жезлы", "Перевірені жезли"),
    "Gilt Accessories": ("Позолоч. аксессуары", "Позолочені аксесуари"),
    "Heavy Maces": ("Тяжёлые булавы", "Важкі булави"),
    "Pugilist's Gear": ("Снаряжение бойца", "Спорядження бійця"),
    "Rimebound Gear": ("Морозное снаряжение", "Морозне спорядження"),
    "Steel of Living Flame": ("Сталь живого пламени", "Сталь живого полум'я"),
    "Arms of the Firelord": ("Оружие Повелителя Огня", "Зброя Володаря Вогню"),
    "Night's Embrace": ("Объятия ночи", "Обійми ночі"),
    "Seal of the Templar": ("Печать тамплиера", "Печать тамплієра"),
    "Lethal Blades": ("Смертельные клинки", "Смертельні клинки"),
    "The Drowned": ("Утопленники", "Потопельники"),
    "Turquoise Trappings": ("Бирюзовое снаряжение", "Бірюзове спорядження"),
    "Rust-stained Guns": ("Ржавые ружья", "Іржаві рушниці"),
    "Rust-stained Helms": ("Ржавые шлемы", "Іржаві шоломи"),
    "Light Blades": ("Лёгкие клинки", "Легкі клинки"),
    "Soot-stained Shields": ("Закопчённые щиты", "Закопчені щити"),
    "Ornamented Spears": ("Украшенные копья", "Прикрашені списи"),
    # Truncated RU lines caught in audit
    "Wow, that was fast!\nDid you -really- read\nthe whole thing?\\cC2:00\\\\end\\": (
        "Ого, как быстро!\nТы и правда прочитал\nвсё до конца?\\cC2:00\\\\end\\",
        "Ого, як швидко!\nТи й справді прочитав\nусе до кінця?\\cC2:00\\\\end\\",
    ),
    "\\cCE:00\\Kupo-po!\nThat's all the potions!\\cC2:00\\\\end\\": (
        "\\cCE:00\\Купо-по!\nЭто все зелья!\\cC2:00\\\\end\\",
        "\\cCE:00\\Купо-по!\nЦе всі зілля!\\cC2:00\\\\end\\",
    ),
    "Huh, you sure about that?\nAh well. I tried.\\cC2:00\\\\end\\": (
        "Хм, ты в этом уверен?\nНу ладно, я попытался.\\cC2:00\\\\end\\",
        "Хм, ти в цьому певен?\nНу гаразд, я спробував.\\cC2:00\\\\end\\",
    ),
    "Down there!\nSomeone's on the ground!\\cC2:00\\\\end\\": (
        "Вон там внизу!\nКто-то лежит на земле!\\cC2:00\\\\end\\",
        "Он там унизу!\nХтось лежить на землі!\\cC2:00\\\\end\\",
    ),
    # Dark / Blizzard / Flare spell descriptions
    "An improved version of Dark. Deals even greater\n\\cCB:18\\ dark damage to units in a small area.\\cC2:00\\\\end\\": (
        "Усиленная версия Тьмы. Наносит ещё\nбольший \\cCB:18\\ урон тьмой по области.\\cC2:00\\\\end\\",
        "Посилена версія Темряви. Завдає ще\nбільшої \\cCB:18\\ шкоди темрявою по площі.\\cC2:00\\\\end\\",
    ),
    "An improved version of Blizzard. Deals even greater\n\\cCB:15\\ ice damage to units in a small area.\\cC2:00\\\\end\\": (
        "Усиленная версия Метели. Наносит ещё\nбольший \\cCB:15\\ урон льдом по области.\\cC2:00\\\\end\\",
        "Посилена версія Завірюхи. Завдає ще\nбільшої \\cCB:15\\ шкоди льодом по площі.\\cC2:00\\\\end\\",
    ),
    "The greatest Blizzard magick. Impales target,\ndealing massive \\cCB:15\\ ice damage to a small area.\\cC2:00\\\\end\\": (
        "Высшая магия Метели. Пронзает цель,\nнанося огромный \\cCB:15\\ урон льдом по области.\\cC2:00\\\\end\\",
        "Найвища магія Завірюхи. Пронизує ціль,\nзавдаючи величезної \\cCB:15\\ шкоди льодом.\\cC2:00\\\\end\\",
    ),
    "A more powerful version of Flare.\nDeals heavy damage to the target.\\cC2:00\\\\end\\": (
        "Усиленная версия Вспышки.\nНаносит тяжёлый урон цели.\\cC2:00\\\\end\\",
        "Посилена версія Спалаху.\nЗавдає важкої шкоди цілі.\\cC2:00\\\\end\\",
    ),
}


def vis_len(s: str) -> int:
    return len(TAG_RE.sub("", s).strip())


def split_ru_to_sentences(s: str):
    """Split a Russian string by control tags, special symbols, AND sentence boundaries so opus-mt-ru-uk never truncates!"""
    parts = []
    pos = 0
    for m in SPLIT_TAG_AND_SYM_RE.finditer(s):
        if m.start() > pos:
            chunk = s[pos:m.start()]
            m_ws = re.match(r"^(\s*)(.*?)(\s*)$", chunk, re.DOTALL)
            lead, core, trail = m_ws.group(1), m_ws.group(2), m_ws.group(3)
            joined = re.sub(r"\s*\n\s*", " ", core)
            sents = SENT_SPLIT_RE.split(joined) if joined else [""]
            parts.append(("T", lead, sents, trail, "\n" in core))
        parts.append(("D", m.group(0)))
        pos = m.end()
    if pos < len(s):
        chunk = s[pos:]
        m_ws = re.match(r"^(\s*)(.*?)(\s*)$", chunk, re.DOTALL)
        lead, core, trail = m_ws.group(1), m_ws.group(2), m_ws.group(3)
        joined = re.sub(r"\s*\n\s*", " ", core)
        sents = SENT_SPLIT_RE.split(joined) if joined else [""]
        parts.append(("T", lead, sents, trail, "\n" in core))
    return parts


def main():
    t0 = time.time()
    ru_map = json.load(open(RU_PATH, encoding="utf-8"))
    uk_map = json.load(open(UK_PATH, encoding="utf-8"))

    # Identify single-line JD_message_0 strings
    rom = ndspy.rom.NintendoDSRom.fromFile(ROM_PATH)
    arc = Ffta2Archive(rom.getFileByName("master/pc.idx"), rom.getFileByName("master/pc.bin"))
    jd = unpack_idx_pak(arc.get_file("system/rom/JD_message_rom_0.idx"), arc.get_file("system/rom/JD_message_0.pak"))
    single_line_set = set()
    for sf in jd:
        if not sf or len(sf) < 2:
            continue
        cnt = struct.unpack_from("<H", sf, 0)[0]
        has_lines = any(struct.unpack_from("<H", sf, 2 + i * 10 + 8)[0] != 0 for i in range(cnt))
        if not has_lines:
            for i in range(cnt):
                sl, so, _ = struct.unpack_from("<IIH", sf, 2 + i * 10)
                single_line_set.add(decode_str(sf[so:so + sl]))

    # 1. Apply EXACT_POLISH and collapse any hallucinated >=6 char repetitions in RU
    ru_rep_fixed = 0
    for en, r_cur in list(ru_map.items()):
        if en in EXACT_POLISH:
            ru_map[en], uk_map[en] = EXACT_POLISH[en]
            continue
        if "AAAA" in en:
            ru_map[en] = en
            uk_map[en] = en
            continue
        if REP_RE.search(r_cur) and not REP_RE.search(en):
            ru_map[en] = REP_RE.sub(lambda m: m.group(1) * 3, r_cur)
            ru_rep_fixed += 1
    print(f"Applied {len(EXACT_POLISH)} curated polish entries and collapsed {ru_rep_fixed} RU char-repetitions", flush=True)

    # 2. Find ALL UK strings that were truncated (<68% of RU visible length when RU >= 20 chars)
    #    OR where UK has hallucinated repetitions or known bad words ("булеві", "удирства", "потовники")
    uk_fix_keys = []
    for en, r_cur in ru_map.items():
        if en in EXACT_POLISH or "AAAA" in en:
            continue
        u_cur = uk_map.get(en, "")
        vr = vis_len(r_cur)
        vu = vis_len(u_cur)
        if (vr >= 20 and vu < vr * 0.68) or (REP_RE.search(u_cur) and not REP_RE.search(en)):
            uk_fix_keys.append(en)

    print(f"Queued {len(uk_fix_keys)} truncated/short UK strings for sentence-by-sentence CUDA translation!", flush=True)

    if uk_fix_keys:
        hf_uk = snapshot_download("Helsinki-NLP/opus-mt-ru-uk", allow_patterns=["*.spm", "*.json"])
        sp_ru_src = spm.SentencePieceProcessor(model_file=os.path.join(hf_uk, "source.spm"))
        sp_uk_tgt = spm.SentencePieceProcessor(model_file=os.path.join(hf_uk, "target.spm"))
        ct2_ru_uk = ctranslate2.Translator(UK_MODEL_DIR, device="cuda", compute_type="int8")

        parsed = {}
        sent_set = set()
        for en in uk_fix_keys:
            parts = split_ru_to_sentences(ru_map[en])
            prepped = []
            for p in parts:
                if p[0] == "D":
                    prepped.append(p)
                else:
                    _, lead, sents, trail, had_nl = p
                    p_sents = []
                    for st in sents:
                        st_p = prepare_ru_for_uk_mt(st, en) if HAS_CYR_RE.search(st) else st
                        p_sents.append(st_p)
                        if HAS_CYR_RE.search(st_p):
                            sent_set.add(st_p)
                    prepped.append(("T", lead, p_sents, trail, had_nl))
            parsed[en] = prepped

        sent_list = sorted(sent_set)
        print(f"  Translating {len(sent_list)} individual Russian sentences -> Ukrainian (beam=4, len_penalty=1.35)...", flush=True)
        toks = [sp_ru_src.encode(s, out_type=str) + ["</s>"] for s in sent_list]
        res_list = ct2_ru_uk.translate_batch(
            toks,
            batch_type="tokens",
            max_batch_size=3072,
            beam_size=4,
            length_penalty=1.35,
            max_decoding_length=160,
            repetition_penalty=1.15,
        )
        sent_map = {}
        for s, res in zip(sent_list, res_list):
            hyp = [t for t in res.hypotheses[0] if t != "</s>"]
            u = sp_uk_tgt.decode(hyp).strip()
            sent_map[s] = u if u else s

        fixed_ok = 0
        for en, parts in parsed.items():
            allow_wrap = (en not in single_line_set) and ("\n" in en)
            out = []
            for p in parts:
                if p[0] == "D":
                    out.append(p[1])
                else:
                    _, lead, p_sents, trail, had_nl = p
                    u_joined = " ".join(sent_map.get(st, st) for st in p_sents if st != "")
                    if allow_wrap and had_nl and len(u_joined) > 35:
                        u_joined = wrap_lines(u_joined, 35)
                    out.append(lead + u_joined + trail)
            new_u = postprocess_uk(en, fix_option_buttons(en, "".join(out), "uk"))
            if "\n\\cC7:" in en and "\n\\cC7:" not in new_u:
                new_u = re.sub(r"[ \t]*(\\cC7:[0-9A-Fa-f]{2}\\)", r"\n\1", new_u)
            if en in single_line_set and "\n" not in en and "\n" in new_u:
                new_u = " ".join(new_u.split())
            # Only replace if the new sentence-by-sentence translation is longer/better!
            if vis_len(new_u) > vis_len(uk_map[en]):
                uk_map[en] = new_u
                fixed_ok += 1
        print(f"  Improved {fixed_ok} / {len(uk_fix_keys)} truncated UK strings!", flush=True)

    # Final verification count of remaining severe UK truncations (<58% of RU)
    rem_trunc = sum(1 for en, r_cur in ru_map.items()
                    if "AAAA" not in en and vis_len(r_cur) >= 25 and vis_len(uk_map[en]) < vis_len(r_cur) * 0.58)
    print(f"Remaining severely truncated UK (<58% of RU): {rem_trunc}", flush=True)

    with open(RU_PATH, "w", encoding="utf-8") as f:
        json.dump(ru_map, f, ensure_ascii=False, indent=0)
    with open(UK_PATH, "w", encoding="utf-8") as f:
        json.dump(uk_map, f, ensure_ascii=False, indent=0)
    print(f"DONE in {time.time() - t0:.1f}s!", flush=True)


if __name__ == "__main__":
    main()

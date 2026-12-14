import glob
import json
import os
import re
import time

for _dll in glob.glob(r"C:\Users\santo\AppData\Local\Programs\Python\Python313\Lib\site-packages\nvidia\**\bin", recursive=True):
    os.add_dll_directory(_dll)
    os.environ["PATH"] = _dll + ";" + os.environ["PATH"]

import ctranslate2
import sentencepiece as spm
from huggingface_hub import snapshot_download

RU_PATH = r"D:\AI\ffta2-pc\translations\strings_ru.json"
UK_PATH = r"D:\AI\ffta2-pc\translations\strings_uk.json"
MODEL_DIR = r"D:\AI\ffta2-pc\build\ct2_ru_uk"

PAGE_SPLIT_RE = re.compile(r"(\\endPage\\\\end\\|\\endOption\\|\\c[0-9A-Fa-f]{2}:[0-9A-Fa-f]{2}\\|\\end\\|<[0-9A-Fa-f]{2}>)")
REP_RE = re.compile(r"(.)\1{5,}")
HAS_CYR = re.compile(r"[А-Яа-яЁё]")

EXACT_UK = {
    "New Game": "Нова гра", "Continue": "Продовжити", "Difficulty": "Складність",
    "Normal": "Звичайна", "Hard": "Складна", "Yes": "Так", "No": "Ні", "OK": "ОК",
    "Cancel": "Скасувати", "Back": "Назад", "Attack": "Атака", "Action": "Дія",
    "Move": "Рух", "Wait": "Чекати", "Item": "Предмет", "Items": "Предмети",
    "Status": "Статус", "Equip": "Спорядження", "Abilities": "Уміння", "Ability": "Уміння",
    "Job": "Професія", "Jobs": "Професії", "Clan": "Клан", "Party": "Загін",
    "Quest": "Завдання", "Quests": "Завдання", "Pub": "Таверна", "Shop": "Крамниця",
    "Bazaar": "Базар", "Save": "Зберегти", "Load": "Завантажити", "Options": "Налаштування",
    "System": "Система", "Law": "Закон", "Laws": "Закони", "None": "Немає", "Empty": "Порожньо",
}


def ensure_ct2_model():
    if not os.path.exists(os.path.join(MODEL_DIR, "model.bin")):
        print("Converting Helsinki-NLP/opus-mt-ru-uk to CTranslate2 int8...", flush=True)
        os.makedirs(MODEL_DIR, exist_ok=True)
        conv = ctranslate2.converters.TransformersConverter("Helsinki-NLP/opus-mt-ru-uk")
        conv.convert(MODEL_DIR, quantization="int8", force=True)
    hf_dir = snapshot_download("Helsinki-NLP/opus-mt-ru-uk", allow_patterns=["*.spm", "*.json"])
    sp_src = spm.SentencePieceProcessor(model_file=os.path.join(hf_dir, "source.spm"))
    sp_tgt = spm.SentencePieceProcessor(model_file=os.path.join(hf_dir, "target.spm"))
    return sp_src, sp_tgt


def main():
    t0 = time.time()
    sp_src, sp_tgt = ensure_ct2_model()
    device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
    print(f"Using CTranslate2 device={device} (Helsinki-NLP/opus-mt-ru-uk)", flush=True)
    translator = ctranslate2.Translator(MODEL_DIR, device=device, compute_type="int8")

    ru_map = json.load(open(RU_PATH, encoding="utf-8"))
    print(f"Loaded {len(ru_map)} Russian strings to translate RU -> UK", flush=True)

    seg_set = set()
    parsed = {}
    for en, ru in ru_map.items():
        if en in EXACT_UK:
            parsed[en] = EXACT_UK[en]
            continue
        if "AAAAA" in en:
            parsed[en] = en
            continue
        ru_clean = REP_RE.sub(lambda m: m.group(1) * 3, ru) if (REP_RE.search(ru) and not REP_RE.search(en)) else ru
        parts = []
        pos = 0
        for m in PAGE_SPLIT_RE.finditer(ru_clean):
            if m.start() > pos:
                raw_seg = ru_clean[pos:m.start()]
                joined = re.sub(r"\s*\n\s*", " ", raw_seg)
                parts.append(("T", joined, "\n" in raw_seg))
                if HAS_CYR.search(joined):
                    seg_set.add(joined)
            parts.append(("D", m.group(0), False))
            pos = m.end()
        if pos < len(ru_clean):
            raw_seg = ru_clean[pos:]
            joined = re.sub(r"\s*\n\s*", " ", raw_seg)
            parts.append(("T", joined, "\n" in raw_seg))
            if HAS_CYR.search(joined):
                seg_set.add(joined)
        parsed[en] = parts

    segs = sorted(seg_set)
    print(f"Unique full-sentence Russian segments: {len(segs)}", flush=True)

    tokens_list = [sp_src.encode(s, out_type=str) + ["</s>"] for s in segs]
    results = translator.translate_batch(
        tokens_list,
        batch_type="tokens",
        max_batch_size=3072,
        beam_size=2,
        max_decoding_length=160,
        repetition_penalty=1.15,
    )
    seg_uk = {}
    for s, res in zip(segs, results):
        hyp = [t for t in res.hypotheses[0] if t != "</s>"]
        uk = sp_tgt.decode(hyp).strip()
        lead = s[:len(s) - len(s.lstrip(" "))]
        trail = s[len(s.rstrip(" ")):]
        uk = (lead + uk + trail) if uk else s
        for a, b in [("Лузо", "Лусо"), ("Люсо", "Лусо"), ("Іваліз", "Іваліс"), ("Бангаа", "Банга")]:
            uk = uk.replace(a, b)
        seg_uk[s] = uk

    def wrap_34(text: str) -> str:
        if len(text) <= 34:
            return text
        words = text.split(" ")
        lines, cur = [], ""
        for w in words:
            cand = (cur + " " + w) if cur else w
            if len(cand) <= 34 or not cur:
                cur = cand
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        return "\n".join(lines)

    uk_map = {}
    for en, parts in parsed.items():
        if isinstance(parts, str):
            uk_map[en] = parts
            continue
        out = []
        for kind, val, had_nl in parts:
            if kind == "D":
                out.append(val)
            else:
                u = seg_uk.get(val, val)
                if had_nl and len(u) > 34:
                    u = wrap_34(u)
                out.append(u)
        uk_map[en] = "".join(out)

    # Hand-polish key intro & classroom lines so they read 100% natively!
    polish = {
        "Summer vacation's so close\nI can taste it.\\endPage\\\\end\\I'm out that door as soon as\nthe teacher stops talking.\\cC2:00\\\\end\\":
            "Літні канікули вже так близько!\nЯ вибіжу за двері, щойно\\endPage\\\\end\\вчитель закінчить урок.\\cC2:00\\\\end\\",
        "Mmmmm...\nDone. I got nothing.\\cC2:00\\\\end\\":
            "Хм-м...\nГотово. Нічого не вигадав.\\cC2:00\\\\end\\",
        "Class dismissed!\\cC2:00\\\\end\\":
            "Урок закінчено!\\cC2:00\\\\end\\",
        "\"Summer Vacation, Day 1:\nAuntie busted me. Grounded\nfor a week.\"\\endPage\\\\end\\Doesn't make for a very\ninteresting journal.\\cC2:00\\\\end\\":
            "«Літні канікули, день 1:\nТітка мене спіймала.\nПокараний на тиждень.»\\endPage\\\\end\\Не дуже цікавий вийде\nщоденник.\\cC2:00\\\\end\\",
        "Let's take a trip down\nmemory lane...to this\nmorning!\\endPage\\\\end\\When you were late to my\nclass for theーhow many\ntimes is it now?\\cC2:00\\\\end\\":
            "Давай пригадаємо сьогоднішній\nранок!\\endPage\\\\end\\Коли ти запізнився на мій урок\nвже вкотре за цей рік?\\cC2:00\\\\end\\",
    }
    for k, v in polish.items():
        if k in uk_map:
            uk_map[k] = v

    with open(UK_PATH, "w", encoding="utf-8") as f:
        json.dump(uk_map, f, ensure_ascii=False, indent=0)
    print(f"DONE! Translated {len(uk_map)} strings RU -> UK in {time.time() - t0:.1f}s -> {UK_PATH}", flush=True)

    for sub in ("Grounded", "how many", "vacation", "library"):
        for k, v in uk_map.items():
            if sub.lower() in k.lower():
                print(f"  SAMPLE EN: {k[:75]!r}")
                print(f"         UK: {v[:75]!r}")
                break


if __name__ == "__main__":
    main()

import glob
import json
import os
import re
import time
for _dll in glob.glob(r"C:\Users\santo\AppData\Local\Programs\Python\Python313\Lib\site-packages\nvidia\**\bin", recursive=True):
    os.add_dll_directory(_dll)
    os.environ["PATH"] = _dll + ";" + os.environ["PATH"]
import argostranslate.package
import ctranslate2
import sentencepiece as spm

TRANS_DIR = r"D:\AI\ffta2-pc\translations"
TAG_RE = re.compile(r"\\(?:end|endPage|endOption|squareleft|squareright|small[2-5]|c[0-9A-Fa-f]{2}:[0-9A-Fa-f]{2})\\|<[0-9A-Fa-f]{2}>")
CYR_RE = re.compile(r"[А-Яа-яЁёЄєІіЇїҐґ]")
LATIN_WORD_RE = re.compile(r"[A-Za-z]{2,}")

EXACT_RU = {
    "New Game": "Новая игра", "Continue": "Продолжить", "Difficulty": "Сложность",
    "Normal": "Обычная", "Hard": "Сложная", "Yes": "Да", "No": "Нет", "OK": "ОК",
    "Cancel": "Отмена", "Back": "Назад", "Attack": "Атака", "Action": "Действие",
    "Move": "Движение", "Wait": "Ждать", "Item": "Предмет", "Items": "Предметы",
    "Status": "Статус", "Equip": "Экипировка", "Abilities": "Умения", "Ability": "Умение",
    "Job": "Профессия", "Jobs": "Профессии", "Clan": "Клан", "Party": "Отряд",
    "Quest": "Задание", "Quests": "Задания", "Pub": "Таверна", "Shop": "Магазин",
    "Bazaar": "Базар", "Save": "Сохранить", "Load": "Загрузить", "Options": "Настройки",
    "System": "Система", "Law": "Закон", "Laws": "Законы", "None": "Нет", "Empty": "Пусто",
}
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

GLOSSARY_RU = [("Лузо", "Лусо"), ("Люсо", "Лусо"), ("Ивализ", "Ивалис"), ("Бангаа", "Банга")]
GLOSSARY_UK = [("Лузо", "Лусо"), ("Люсо", "Лусо"), ("Іваліз", "Іваліс"), ("Бангаа", "Банга")]


def ensure_model_pkg(to_code: str):
    installed = argostranslate.package.get_installed_packages()
    for p in installed:
        if p.from_code == "en" and p.to_code == to_code:
            return p
    print(f"[{to_code}] Downloading offline model en->{to_code}...", flush=True)
    argostranslate.package.update_package_index()
    avail = argostranslate.package.get_available_packages()
    pkg = next(p for p in avail if p.from_code == "en" and p.to_code == to_code)
    dl_path = pkg.download()
    argostranslate.package.install_from_path(dl_path)
    installed = argostranslate.package.get_installed_packages()
    return next(p for p in installed if p.from_code == "en" and p.to_code == to_code)


def wrap_if_needed(tr: str, had_nl: bool) -> str:
    if not had_nl or len(tr) <= 36:
        return tr
    words = tr.split()
    lines, cur = [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > 36:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return "\n".join(lines)


def process_language(lang: str):
    pkg = ensure_model_pkg(lang)
    pkg_dir = str(pkg.package_path)
    model_dir = os.path.join(pkg_dir, "model")
    sp_path = os.path.join(pkg_dir, "sentencepiece.model")

    sp = spm.SentencePieceProcessor()
    sp.load(sp_path)
    translator = ctranslate2.Translator(model_dir, device="cuda", compute_type="int8")

    en_list = json.load(open(os.path.join(TRANS_DIR, "strings_en.json"), encoding="utf-8"))
    out_path = os.path.join(TRANS_DIR, f"strings_{lang}.json")
    done = json.load(open(out_path, encoding="utf-8")) if os.path.exists(out_path) else {}

    exact = EXACT_RU if lang == "ru" else EXACT_UK
    gl = GLOSSARY_RU if lang == "ru" else GLOSSARY_UK

    # Collect all text segments that need translation
    todo_strings = []
    for s in en_list:
        if s.strip() in exact:
            done[s] = exact[s.strip()]
            continue
        cur = done.get(s)
        if cur and CYR_RE.search(cur):
            continue
        no_tags = TAG_RE.sub("", s)
        if not LATIN_WORD_RE.search(no_tags):
            done[s] = s
            continue
        todo_strings.append(s)

    print(f"[{lang}] Batched CTranslate2 translating {len(todo_strings)} strings...", flush=True)
    if not todo_strings:
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(done, f, ensure_ascii=False)
        return

    # Split each string into (tags + translatable text segments)
    parsed = []
    unique_segs = {}
    for s in todo_strings:
        parts = []
        pos = 0
        for m in TAG_RE.finditer(s):
            if m.start() > pos:
                parts.append(("txt", s[pos:m.start()]))
            parts.append(("tag", m.group(0)))
            pos = m.end()
        if pos < len(s):
            parts.append(("txt", s[pos:]))
        parsed.append((s, parts))
        for kind, seg in parts:
            if kind == "txt" and LATIN_WORD_RE.search(seg):
                core = seg.strip(" \n")
                if core and core not in exact:
                    clean_in = re.sub(r"\s*\n\s*", " ", core)
                    unique_segs[clean_in] = None

    # Sort by length so short strings pack tightly and long quests never OOM CUDA!
    seg_keys = sorted(unique_segs.keys(), key=len)
    print(f"[{lang}] Unique text segments to translate: {len(seg_keys)}", flush=True)

    t0 = time.time()
    CHUNK = 1024
    for i in range(0, len(seg_keys), CHUNK):
        chunk = seg_keys[i:i + CHUNK]
        tokenized = [sp.encode(x[:600], out_type=str) for x in chunk]
        results = translator.translate_batch(
            tokenized, beam_size=1, batch_type="tokens", max_batch_size=3072, max_decoding_length=160
        )
        for src_txt, res in zip(chunk, results):
            tr = sp.decode(res.hypotheses[0])
            for a, b in gl:
                if a != b and a in tr:
                    tr = tr.replace(a, b)
            unique_segs[src_txt] = tr
        done_n = min(i + CHUNK, len(seg_keys))
        el = max(0.1, time.time() - t0)
        print(f"[{lang}] {done_n}/{len(seg_keys)} segments ({done_n/el:.1f} seg/s)", flush=True)

    # Reassemble full strings with exact control tags preserved
    for s, parts in parsed:
        out = []
        for kind, seg in parts:
            if kind == "tag" or not LATIN_WORD_RE.search(seg):
                out.append(seg)
                continue
            lead_ws = seg[:len(seg) - len(seg.lstrip(" \n"))]
            trail_ws = seg[len(seg.rstrip(" \n")):]
            core = seg.strip(" \n")
            if core in exact:
                tr = exact[core]
            else:
                had_nl = "\n" in core
                clean_in = re.sub(r"\s*\n\s*", " ", core)
                tr = wrap_if_needed(unique_segs.get(clean_in, core), had_nl)
            out.append(lead_ws + tr + trail_ws)
        done[s] = "".join(out)

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(done, f, ensure_ascii=False)
    cyr_cnt = sum(1 for v in done.values() if CYR_RE.search(v))
    print(f"[{lang}] DONE! Total={len(done)}, with Cyrillic={cyr_cnt} in {time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    for lang in ["ru", "uk"]:
        process_language(lang)

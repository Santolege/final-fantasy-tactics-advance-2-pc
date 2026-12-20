import json
import re
import time

RU_PATH = r"D:\AI\ffta2-pc\translations\strings_ru.json"
UK_PATH = r"D:\AI\ffta2-pc\translations\strings_uk.json"

TAG_SPLIT_RE = re.compile(r"(\\(?:end|endPage|endOption|squareleft|squareright|small[2-5]|c[0-9A-Fa-f]{2}:[0-9A-Fa-f]{2})\\|<[0-9A-Fa-f]{2}>)")
TAG_RE = re.compile(r"\\(?:end|endPage|endOption|squareleft|squareright|small[2-5]|c[0-9A-Fa-f]{2}:[0-9A-Fa-f]{2})\\|<[0-9A-Fa-f]{2}>")
ROMAN_OR_STAT = {"I","II","III","IV","V","VI","VII","VIII","IX","X","XI","XII","HP","MP","AP","CP","JP","EXP","MVP","LV","Lv","KO","OK","VS","A","B","X","Y","L","R","S","DS","PC","NDS","F","G"}

EXACT_V150 = {
    # 6 RU truncated lines + UK pairs
    "*Ahem*\nPerhaps I might convince you\nto stop right there.\\cC2:00\\\\end\\": (
        "*Кхе-кхе*\nПожалуй, я попрошу вас\nостановиться прямо здесь.\\cC2:00\\\\end\\",
        "*Кхе-кхе*\nМабуть, я попрошу вас\nзупинитися просто тут.\\cC2:00\\\\end\\",
    ),
    "Erm... Eh...\nI need, erm...undies.\nThe perfect boxers!\\cC2:00\\\\end\\": (
        "Э-э... Кхм...\nМне нужно, э-э... бельё.\nИдеальные шорты!\\cC2:00\\\\end\\",
        "Е-е... Кхм...\nМені потрібна, е-е... білизна.\nІдеальні шорти!\\cC2:00\\\\end\\",
    ),
    "Gwor! Gworrr! Gworrrrrgh!\\cC2:00\\\\end\\": (
        "Гвор! Гвор-р! Гвор-р-ргх!\\cC2:00\\\\end\\",
        "Гвор! Гвор-р! Гвор-р-ргх!\\cC2:00\\\\end\\",
    ),
    "Aahh... Um, thank you!\nThank you so much!\\cC2:00\\\\end\\": (
        "А-ах... Эм, спасибо!\nБольшое вам спасибо!\\cC2:00\\\\end\\",
        "А-ах... Ем, дякую!\nЩиро вам дякую!\\cC2:00\\\\end\\",
    ),
    "Hrrrr...\nAgain you come to\ndefile our land.\\cC2:00\\\\end\\": (
        "Хр-р-р...\nВы снова пришли осквернить\nнашу землю.\\cC2:00\\\\end\\",
        "Хр-р-р...\nВи знову прийшли осквернити\nнашу землю.\\cC2:00\\\\end\\",
    ),
    # 16 UK Russian-letter fixes + key truncated UK lines
    "Ragnarok": ("Рагнарёк", "Раґнарок"),
    "Clan \\cCA:01\\ has\nswept the board!\nWell done, sir!\\cC9:00\\\\end\\": (
        "Клан \\cCA:01\\ выиграл\nвсе лоты! Отлично, сэр!\\cC9:00\\\\end\\",
        "Клан \\cCA:01\\ виграв\nусі лоти! Чудово, сере!\\cC9:00\\\\end\\",
    ),
    "Then you may fight.\nI am Cid. And you are?\\cC2:00\\\\end\\": (
        "Тогда можешь сражаться.\nЯ Сид. А ты?\\cC2:00\\\\end\\",
        "Тоді можеш битися.\nЯ Сід. А ти?\\cC2:00\\\\end\\",
    ),
    "Hyoooorrrn...\\cC2:00\\\\end\\": ("Хьо-о-орн...\\cC2:00\\\\end\\", "Хьо-о-орн...\\cC2:00\\\\end\\"),
    "You...\nWhat have you done!?\\cC2:00\\\\end\\": (
        "Ты...\nЧто ты наделал?!\\cC2:00\\\\end\\",
        "Ти...\nЩо ти накоїв?!\\cC2:00\\\\end\\",
    ),
    "Um...\n\\cC7:00\\I'm Marnot.\\endOption\\I'm \\cCA:00\\.\\endOption\\\\end\\": (
        "Эм...\n\\cC7:00\\Я Марно.\\endOption\\Я \\cCA:00\\.\\endOption\\\\end\\",
        "Ем...\n\\cC7:00\\Я Марно.\\endOption\\Я \\cCA:00\\.\\endOption\\\\end\\",
    ),
    "Hey hey hey hey!!!\nStand there like that and the\nflames will knock you off your feet!\\cC2:00\\\\end\\": (
        "Эй, эй, эй!\nБудешь так стоять — и пламя\nсобьёт тебя с ног!\\cC2:00\\\\end\\",
        "Гей, гей, гей!\nБудеш так стояти — і полум'я\nзіб'є тебе з ніг!\\cC2:00\\\\end\\",
    ),
}

# Clean common remaining Latin terms in RU & UK
LAT_SUBS_RU = [
    ("Chocobo", "чокобо"), ("Ivalice", "Ивалис"), ("Komodo Potions", "Зелья Комодо"),
    ("Galmia Pepe", "Галмия Пепе"), ("Galleria Deep", "Впадина Галеррия"),
    ("The Bonga Bugle", "«Вестник Бонги»"), ("Bonga Bugle", "Вестник Бонги"),
    ("*snort*", "*фырк*"), ("Nu Mou", "Ну Моу"), ("Nu mou", "Ну Моу"),
    ("1-coin", "1-монетный"), ("2-coin", "2-монетный"), ("3-coin", "3-монетный"), ("5-coin", "5-монетный"),
    ("1-Coin Token", "Жетон на 1 монету"), ("2-Coin Token", "Жетон на 2 монеты"),
    ("3-Coin Token", "Жетон на 3 монеты"), ("5-Coin Token", "Жетон на 5 монет"),
    ("I'm \\cCA:00\\.", "Я \\cCA:00\\."),
]
LAT_SUBS_UK = [
    ("Chocobo", "чокобо"), ("Ivalice", "Іваліс"), ("Komodo Potions", "Зілля Комодо"),
    ("Galmia Pepe", "Галмія Пепе"), ("Galleria Deep", "Западина Галеррія"),
    ("The Bonga Bugle", "«Вісник Бонги»"), ("Bonga Bugle", "Вісник Бонги"),
    ("*snort*", "*фирк*"), ("Nu Mou", "Ну Моу"), ("Nu mou", "Ну Моу"),
    ("1-coin", "1-монетний"), ("2-coin", "2-монетний"), ("3-coin", "3-монетний"), ("5-coin", "5-монетний"),
    ("1-Coin Token", "Жетон на 1 монету"), ("2-Coin Token", "Жетон на 2 монети"),
    ("3-Coin Token", "Жетон на 3 монети"), ("5-Coin Token", "Жетон на 5 монет"),
    ("I'm \\cCA:00\\.", "Я \\cCA:00\\."),
]


def clean_punct_preserve_tags(s: str, en: str) -> str:
    """Clean spacing/punctuation quirks (' ,', ' .', ',,', '  +') while preserving exact tags and intentional trailing spaces."""
    parts = TAG_SPLIT_RE.split(s)
    out = []
    for idx, p in enumerate(parts):
        if idx % 2 == 1:
            out.append(p)
            continue
        # Preserve leading/trailing single space if adjacent to tag or original EN trailing space
        has_lead = p.startswith(" ")
        has_trail = p.endswith(" ")
        lines = p.split("\n")
        cleaned_lines = []
        for ln in lines:
            ln = re.sub(r" {2,}", " ", ln)
            ln = re.sub(r" +([,.;:!?])", r"\1", ln)
            ln = re.sub(r",,+", ",", ln)
            ln = ln.replace("« ", "«").replace(" »", "»")
            cleaned_lines.append(ln)
        res = "\n".join(cleaned_lines)
        if has_lead and not res.startswith(" ") and res:
            res = " " + res
        if has_trail and not res.endswith(" ") and res:
            res = res + " "
        out.append(res)
    final = "".join(out)
    if en.endswith(" ") and not final.endswith(" ") and "\\" not in en:
        final += " "
    return final


def fix_ru_letters_in_uk(u: str) -> str:
    """Eliminate any stray Russian letters (ы, ъ, э, ё) in Ukrainian strings."""
    if not re.search(r"[ыъэёЫЪЭЁ]", u):
        return u
    # Common word-level fixes first
    word_map = [
        ("Вылет", "Виліт"), ("Пушистый", "Пухнастий"), ("Молодец", "Молодець"),
        ("сэр", "сере"), ("Эй,", "Гей,"), ("эй,", "гей,"), ("Эм...", "Ем..."),
        ("Ты...", "Ти..."), ("А ты?", "А ти?"), ("Полотенце", "Рушник"),
        ("Рагнарёк", "Раґнарок"), ("Ореховського", "Ордалії"),
    ]
    for a, b in word_map:
        u = u.replace(a, b)
    # Character-level fallback for any remaining stray Russian letter in Ukrainian text
    trans = str.maketrans({"ы": "и", "Ы": "И", "э": "е", "Э": "Е", "ё": "ьо", "Ё": "Йо", "ъ": "'", "Ъ": "'"})
    return u.translate(trans)


def main():
    t0 = time.time()
    ru_map = json.load(open(RU_PATH, encoding="utf-8"))
    uk_map = json.load(open(UK_PATH, encoding="utf-8"))

    for en in list(ru_map.keys()):
        if "AAAA" in en:
            continue
        if en in EXACT_V150:
            ru_map[en], uk_map[en] = EXACT_V150[en]
            continue

        r_s = ru_map[en]
        u_s = uk_map[en]

        # Fix "НОЧЬ ЧОКобо" -> "РЫЦАРЬ ЧОКОБО"
        if "НОЧЬ ЧОКобо" in r_s:
            r_s = r_s.replace("НОЧЬ ЧОКобо", "РЫЦАРЬ ЧОКОБО")
            u_s = "ЛИЦАР ЧОКОБО володіє силами свого скакуна.\\cC2:00\\\\end\\"
        if u_s.startswith("що ти почуваєшся краще."):
            u_s = "О, приємно бачити, " + u_s
        if u_s.startswith("що ти щаслива."):
            u_s = "Ну, рада, " + u_s
        if u_s == "100 віджимань, негайно!\\cC2:00\\\\end\\":
            u_s = "Ти ідіот! 100 віджимань, негайно!\\cC2:00\\\\end\\"
        if "!!!!!!!!!" in u_s:
            u_s = re.sub(r"!{4,}", "!!!", u_s)
        if "!!!!!!!!!" in r_s:
            r_s = re.sub(r"!{4,}", "!!!", r_s)

        for a, b in LAT_SUBS_RU:
            if a in r_s:
                r_s = r_s.replace(a, b)
        for a, b in LAT_SUBS_UK:
            if a in u_s:
                u_s = u_s.replace(a, b)

        u_s = fix_ru_letters_in_uk(u_s)
        r_s = clean_punct_preserve_tags(r_s, en)
        u_s = clean_punct_preserve_tags(u_s, en)

        ru_map[en] = r_s
        uk_map[en] = u_s

    def vis(s): return TAG_RE.sub("", s).strip()
    uk_ru_ch = sum(1 for k, v in uk_map.items() if "AAAA" not in k and re.search(r"[ыъэёЫЪЭЁ]", v))
    ru_pq = sum(1 for k, v in ru_map.items() if "AAAA" not in k and re.search(r" ,| \.|,,|  +", vis(v)))
    uk_pq = sum(1 for k, v in uk_map.items() if "AAAA" not in k and re.search(r" ,| \.|,,|  +", vis(v)))
    ru_lat = sum(1 for k, v in ru_map.items() if "AAAA" not in k and [w for w in re.findall(r"[A-Za-z]{2,}", TAG_RE.sub(" ", v)) if w not in ROMAN_OR_STAT])
    uk_lat = sum(1 for k, v in uk_map.items() if "AAAA" not in k and [w for w in re.findall(r"[A-Za-z]{2,}", TAG_RE.sub(" ", v)) if w not in ROMAN_OR_STAT])
    ru_tr = sum(1 for k in ru_map if "AAAA" not in k and len(vis(k)) >= 25 and len(vis(ru_map[k])) < len(vis(k)) * 0.45)
    uk_tr = sum(1 for k in ru_map if "AAAA" not in k and len(vis(ru_map[k])) >= 25 and len(vis(uk_map[k])) < len(vis(ru_map[k])) * 0.58)
    print(f"POST-V150 METRICS:")
    print(f"  UK Russian letters (ы/ъ/э/ё): {uk_ru_ch}")
    print(f"  Punctuation/spacing quirks: RU={ru_pq}, UK={uk_pq}")
    print(f"  Remaining Latin words: RU={ru_lat}, UK={uk_lat}")
    print(f"  Truncated lines: RU={ru_tr}, UK={uk_tr}")

    with open(RU_PATH, "w", encoding="utf-8") as f:
        json.dump(ru_map, f, ensure_ascii=False, indent=0)
    with open(UK_PATH, "w", encoding="utf-8") as f:
        json.dump(uk_map, f, ensure_ascii=False, indent=0)
    print(f"DONE in {time.time() - t0:.2f}s!", flush=True)


if __name__ == "__main__":
    main()

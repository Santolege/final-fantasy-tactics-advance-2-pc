import json
import re
import time

RU_PATH = r"D:\AI\ffta2-pc\translations\strings_ru.json"
UK_PATH = r"D:\AI\ffta2-pc\translations\strings_uk.json"

# 1. Exact curated fixes for all 13 Scion summons, SF[11] items, battle hints, and slot prompts
EXACT_V120 = {
    # All 13 Scion / Esper Summon 1-line descriptions
    "Summon Belias, the Gigas": ("Призыв Белиаса, Гиганта", "Приклик Беліаса, Гіганта"),
    "Summon Mateus, the Corrupt": ("Призыв Матеуса, Порочного", "Приклик Матеуса, Порочного"),
    "Summon Adrammelech, the Wroth": ("Призыв Адраммелеха, Гневного", "Приклик Адраммелеха, Гнівного"),
    "Summon Hashmal, Bringer of Order": ("Призыв Хашмала, Несущего Порядок", "Приклик Хашмала, Носія Порядку"),
    "Summon C<64>chulainn, the Impure": ("Призыв Кухулина, Нечистого", "Приклик Кухуліна, Нечистого"),
    "Summon Zalera, the Death Seraph": ("Призыв Залеры, Серафима Смерти", "Приклик Залери, Серафима Смерті"),
    "Summon Shemhazai, the Whisperer": ("Призыв Шемхазаи, Шепчущей", "Приклик Шемхазаї, Шепотухи"),
    "Summon Exodus, the Judge-Sal": ("Призыв Эксодуса, Судьи-Сала", "Приклик Ексодуса, Судді-Сала"),
    "Summon Zeromus, the Condemner": ("Призыв Зеромуса, Карателя", "Приклик Зеромуса, Карателя"),
    "Summon Famfrit, the Darkening Cloud": ("Призыв Фамфрита, Мрачной Тучи", "Приклик Фамфріта, Темної Хмари"),
    "Summon Ultima, the High Seraph": ("Призыв Ультимы, Высшего Серафима", "Приклик Ультими, Вищого Серафима"),
    "Summon Chaos, Walker of the Wheel": ("Призыв Хаоса, Странника Колеса", "Приклик Хаосу, Мандрівника Колеса"),
    "Summon Zodiark, Keeper of Precepts": ("Призыв Зодиарка, Хранителя Заветов", "Приклик Зодіарка, Хранителя Завітів"),

    # Battle 1-line effect summaries (with '+' & web-scrape hallucinations!)
    "Immobilize + Disable": ("Обездвиживание + Бессилие", "Знерухомлення + Безсилля"),
    "Addle + Disable": ("Забвение + Бессилие", "Забуття + Безсилля"),
    "Doom + Sleep": ("Рок + Сон", "Приречення + Сон"),
    "Damage + Disable": ("Урон + Бессилие", "Шкода + Безсилля"),
    "Damage + Debuff": ("Урон + Дебафф", "Шкода + Дебаф"),
    "Killing Blow + Poach Loot": ("Добивание + Трофей", "Добивання + Трофей"),
    "Deplete MP + Confuse": ("Сжигание MP + Конфуз", "Спалення MP + Конфуз"),
    "Debuff Foes + Buff Allies": ("Дебафф врагам + Бафф союзникам", "Дебаф ворогам + Баф союзникам"),
    "Disarm Trap + Obtain Loot": ("Снятие ловушки + Трофей", "Знешкодження пастки + Трофей"),
    "Knockback + Disable": ("Отбрасывание + Бессилие", "Відкидання + Безсилля"),
    "\\cCB:18\\ Dark Damage + Deplete MP": ("\\cCB:18\\ Урон тьмой + Сжигание MP", "\\cCB:18\\ Шкода темрявою + Спалення MP"),
    "\\cCB:11\\ Fire Damage + Disable": ("\\cCB:11\\ Урон огнём + Бессилие", "\\cCB:11\\ Шкода вогнем + Безсилля"),
    "Heavy Damage + Immobilize Next Turn (self)": ("Сильный урон + Путы себе след. ход", "Сильна шкода + Пута собі наст. хід"),
    "Disable units with bladed weapons": ("Бессилие бойцам с клинками", "Безсилля бійцям із клинками"),
    "Obtain Loot on Kill": ("Трофей при победе над врагом", "Трофей за перемогу над ворогом"),
    "Remove Immobilize + Remove Disable": ("Снятие пут + Снятие бессилия", "Зняття пут + Зняття безсилля"),
    "Restore HP + Remove Debuffs + KO (self)": ("Лечение + Очищение + Нокаут (себе)", "Зцілення + Очищення + Нокаут (собі)"),
    "Restore MP + Magick↑ + Resistance↑": ("Восст. MP + Магия↑ + Сопрот.↑", "Відн. MP + Магія↑ + Опір↑"),
    "Defense↑ (self) + Resistance↑ (self)": ("Защита↑ (себе) + Сопрот.↑ (себе)", "Захист↑ (собі) + Опір↑ (собі)"),
    "Need something to fix Disable.\nGot anything?\\cC2:00\\\\end\\": (
        "Нужно средство от бессилия.\nЕсть что-нибудь?\\cC2:00\\\\end\\",
        "Потрібен засіб від безсилля.\nМаєте щось?\\cC2:00\\\\end\\",
    ),

    # SF[11] Equipment & Loot Fixes
    "Pearl Blade": ("Жемчужный клинок", "Перлинний клинок"),
    "Trident": ("Трезубец", "Тризуб"),
    "Stardust Rod": ("Жезл звёздной пыли", "Жезл зоряного пилу"),
    "Spring Staff": ("Весенний посох", "Весняний посох"),
    "Cheer Staff": ("Посох бодрости", "Посох бадьорості"),
    "Glass Bell": ("Стеклянный колокольчик", "Скляний дзвіночок"),
    "Heal Chime": ("Целительный колокольчик", "Цілющий дзвіночок"),
    "Druid Mace": ("Булава друида", "Булава друїда"),
    "Ace of Spades": ("Пиковый туз", "Піковий туз"),
    "Star Fragments": ("Звёздные осколки", "Зоряні уламки"),
    "Hedychium Pollen": ("Пыльца гедихиума", "Пилок гедихіуму"),
    "Aurea Pollen": ("Пыльца Ауреа", "Пилок Ауреа"),

    # Save Slot & Token Prompts
    "Overwrite data in Slot \\cCA:13\\?\n\\cC7:01\\Overwrite and Save\\endOption\\Cancel\\endOption\\\\end\\": (
        "Перезаписать данные в слоте \\cCA:13\\?\n\\cC7:01\\Перезаписать\\endOption\\Отмена\\endOption\\\\end\\",
        "Перезаписати дані у слоті \\cCA:13\\?\n\\cC7:01\\Перезаписати\\endOption\\Скасувати\\endOption\\\\end\\",
    ),
    "\\cCB:0C\\Purchase a 1-coin token?\n\\cC7:01\\Purchase\\endOption\\Cancel\\endOption\\\\end\\": (
        "\\cCB:0C\\Купить жетон на 1 монету?\n\\cC7:01\\Купить\\endOption\\Отмена\\endOption\\\\end\\",
        "\\cCB:0C\\Купити жетон на 1 монету?\n\\cC7:01\\Купити\\endOption\\Скасувати\\endOption\\\\end\\",
    ),
    "\\cCB:0D\\Purchase a 2-coin token?\n\\cC7:01\\Purchase\\endOption\\Cancel\\endOption\\\\end\\": (
        "\\cCB:0D\\Купить жетон на 2 монеты?\n\\cC7:01\\Купить\\endOption\\Отмена\\endOption\\\\end\\",
        "\\cCB:0D\\Купити жетон на 2 монети?\n\\cC7:01\\Купити\\endOption\\Скасувати\\endOption\\\\end\\",
    ),
    "\\cCB:0E\\Purchase a 3-coin token?\n\\cC7:01\\Purchase\\endOption\\Cancel\\endOption\\\\end\\": (
        "\\cCB:0E\\Купить жетон на 3 монеты?\n\\cC7:01\\Купить\\endOption\\Отмена\\endOption\\\\end\\",
        "\\cCB:0E\\Купити жетон на 3 монети?\n\\cC7:01\\Купити\\endOption\\Скасувати\\endOption\\\\end\\",
    ),
    "\\cCB:0F\\Purchase a 5-coin token?\n\\cC7:01\\Purchase\\endOption\\Cancel\\endOption\\\\end\\": (
        "\\cCB:0F\\Купить жетон на 5 монет?\n\\cC7:01\\Купить\\endOption\\Отмена\\endOption\\\\end\\",
        "\\cCB:0F\\Купити жетон на 5 монет?\n\\cC7:01\\Купити\\endOption\\Скасувати\\endOption\\\\end\\",
    ),
}

CUPS = {
    "The Camoa Cup": ("Кубок Камоа", "Кубок Камоа"),
    "Camoa Cup": ("Кубок Камоа", "Кубок Камоа"),
    "The Graszton Cup": ("Кубок Грасстона", "Кубок Грасстона"),
    "Graszton Cup": ("Кубок Грасстона", "Кубок Грасстона"),
    "The Moorabella Cup": ("Кубок Мурабеллы", "Кубок Мурабелли"),
    "Moorabella Cup": ("Кубок Мурабеллы", "Кубок Мурабелли"),
    "The Fluorgis Cup": ("Кубок Флуоргиса", "Кубок Флуоргіса"),
    "Fluorgis Cup": ("Кубок Флуоргиса", "Кубок Флуоргіса"),
    "The Goug Cup": ("Кубок Гоуга", "Кубок Гоуга"),
    "Goug Cup": ("Кубок Гоуга", "Кубок Гоуга"),
    "Loar Cup": ("Кубок Лоара", "Кубок Лоара"),
    "Ordalia Cup": ("Кубок Ордалии", "Кубок Ордалії"),
    "Jylland Cup": ("Кубок Ютландии", "Кубок Ютландії"),
    "Champions' Cup": ("Кубок Чемпионов", "Кубок Чемпіонів"),
}
BOUTS = {
    "Entry Bout": ("Отборочный бой", "Відбірковий бій"),
    "Elimination Bout": ("Полуфинал", "Півфінал"),
    "Final Bout": ("Финал", "Фінал"),
}
OPPONENTS = {
    "The Yellow Wings": ("Жёлтые Крылья", "Жовті Крила"),
    "The Edge of Reason": ("Грань Разума", "Межа Розуму"),
    "The Bangaa Brotherhood": ("Братство Банга", "Братерство Банга"),
    "The Nu Mou Nobles": ("Знать Ну Моу", "Знать Ну Моу"),
    "The Camoa Braves": ("Храбрецы Камоа", "Хоробрі Камоа"),
    "House Bowen": ("Дом Боуэна", "Дім Боуена"),
    "The Arbiters of Death": ("Вершители Смерти", "Вершителі Смерті"),
    "Bedeviled": ("Одержимые", "Одержимі"),
    "Eastwatch": ("Восточный Дозор", "Східний Дозор"),
    "Prima Donna": ("Примадонна", "Примадонна"),
}

TOURNEY_BOUT_RE = re.compile(
    r"^[ー—]\s*Clan Tourney\s*[ー—]\n(.+?)\s+[ー—]\s+(Entry Bout|Elimination Bout|Final Bout)\nvs\.\s*(.+?)(\\cC2:00\\\\end\\)$"
)
TOURNEY_RES_RE = re.compile(
    r"^[ー—]\s*Clan Tourney\s*[ー—]\n(.+?)\s+Final Results\n\nWinners:\s*Clan\s*(\\cCA:01\\)(.*)$",
    re.DOTALL,
)


def main():
    t0 = time.time()
    ru_map = json.load(open(RU_PATH, encoding="utf-8"))
    uk_map = json.load(open(UK_PATH, encoding="utf-8"))

    fixed_exact = 0
    fixed_tourney = 0
    fixed_clean = 0

    for en in list(ru_map.keys()):
        if en in EXACT_V120:
            ru_map[en], uk_map[en] = EXACT_V120[en]
            fixed_exact += 1
            continue

        # Clan Tourney Bouts
        mb = TOURNEY_BOUT_RE.match(en)
        if mb:
            cup, bout, opp, tail = mb.groups()
            cr, cu = CUPS.get(cup.strip(), (cup.strip(), cup.strip()))
            br, bu = BOUTS[bout]
            orr, ou = OPPONENTS.get(opp.strip(), (opp.strip(), opp.strip()))
            ru_map[en] = f"— Турнир кланов —\n{cr} — {br}\nПротив: {orr}{tail}"
            uk_map[en] = f"— Турнір кланів —\n{cu} — {bu}\nПроти: {ou}{tail}"
            fixed_tourney += 1
            continue

        # Clan Tourney Final Results
        mr = TOURNEY_RES_RE.match(en)
        if mr:
            cup, tag, rest = mr.groups()
            cr, cu = CUPS.get(cup.strip(), (cup.strip(), cup.strip()))
            ru_map[en] = f"— Турнир кланов —\nИтоги: {cr}\n\nПобедитель: клан {tag}\\cC2:00\\\\end\\"
            uk_map[en] = f"— Турнір кланів —\nПідсумки: {cu}\n\nПереможець: клан {tag}\\cC2:00\\\\end\\"
            fixed_tourney += 1
            continue

        # Clean remaining web-scrape artifacts anywhere else
        r_s, u_s = ru_map[en], uk_map[en]
        r_new = (r_s
                 .replace("Оригинальное название: ", "")
                 .replace("Оригинальный слоган: ", "")
                 .replace("Dnеvник путанницы", "Дневник путника")
                 .replace("Дневник путанницы", "Дневник путника")
                 .replace("Турнир-ланы", "Турниры кланов")
                 .replace(" (альбом)", ""))
        u_new = (u_s
                 .replace("Початкова назва: ", "")
                 .replace("Оригінальна назва: ", "")
                 .replace("Оригінальний слоган: ", "")
                 .replace(" (альбом)", ""))
        if r_new != r_s or u_new != u_s:
            ru_map[en] = r_new
            uk_map[en] = u_new
            fixed_clean += 1

    # Verify zero web-scrape hallucinations remain!
    BAD = ["скачать бесплатно", "скачать игру", "(альбом)", "оригинальное название", "оригинальный слоган", "початкова назва", "инвалид", "інвалід"]
    rem = sum(1 for en in ru_map if "AAAA" not in en and any(b in ru_map[en].lower() or b in uk_map[en].lower() for b in BAD))
    print(f"Fixed exact={fixed_exact}, tourney={fixed_tourney}, clean={fixed_clean}. Remaining web-scrape/invalid bugs: {rem}", flush=True)

    with open(RU_PATH, "w", encoding="utf-8") as f:
        json.dump(ru_map, f, ensure_ascii=False, indent=0)
    with open(UK_PATH, "w", encoding="utf-8") as f:
        json.dump(uk_map, f, ensure_ascii=False, indent=0)
    print(f"DONE in {time.time() - t0:.2f}s!", flush=True)


if __name__ == "__main__":
    main()

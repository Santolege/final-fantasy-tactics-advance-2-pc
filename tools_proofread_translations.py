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

import argostranslate.package
import ctranslate2
import ndspy.rom
import sentencepiece as spm
from huggingface_hub import snapshot_download

sys.path.insert(0, r"D:\AI\ffta2-pc")
from tools_ffta2_inspect import Ffta2Archive, unpack_idx_pak, decode_str

ROM_PATH = r"D:\Games\Emu\NDS\Final Fantasy Tactics A2 - Grimoire of the Rift (US).nds"
RU_PATH = r"D:\AI\ffta2-pc\translations\strings_ru.json"
UK_PATH = r"D:\AI\ffta2-pc\translations\strings_uk.json"
UK_MODEL_DIR = r"D:\AI\ffta2-pc\build\ct2_ru_uk"

TAG_RE = re.compile(r"\\(?:end|endPage|endOption|squareleft|squareright|small[2-5]|c[0-9A-Fa-f]{2}:[0-9A-Fa-f]{2})\\|<[0-9A-Fa-f]{2}>")
SPLIT_TAG_AND_SYM_RE = re.compile(
    r"(\\endPage\\\\end\\|\\endOption\\|\\squareleft\\|\\squareright\\|\\small[2-5]\\|\\c[0-9A-Fa-f]{2}:[0-9A-Fa-f]{2}\\|\\end\\|<[0-9A-Fa-f]{2}>|[↑↓←→♪≤≥≠—])"
)
REP_RE = re.compile(r"(.)\1{5,}")
HAS_CYR_RE = re.compile(r"[А-Яа-яЁёЄєІіЇїҐґ]")
HAS_LAT_RE = re.compile(r"[A-Za-z]")

ROMAN_OR_STAT = {
    "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII",
    "HP", "MP", "AP", "CP", "JP", "EXP", "MVP", "LV", "Lv", "KO", "OK", "VS",
    "A", "B", "X", "Y", "L", "R", "S", "DS", "PC", "NDS", "F", "G",
}

# ==============================================================================
# 1. Exact Curated Glossary & UI/Story Overrides (EN -> (RU, UK))
# ==============================================================================
EXACT_BOTH = {
    # Main UI & Menus
    "None": ("Нет", "Немає"),
    "Empty": ("Пусто", "Порожньо"),
    "New Game": ("Новая игра", "Нова гра"),
    "Continue": ("Продолжить", "Продовжити"),
    "Difficulty": ("Сложность", "Складність"),
    "Normal": ("Обычная", "Звичайна"),
    "Hard": ("Сложная", "Складна"),
    "Instant": ("Мгновенно", "Миттєво"),
    "Yes": ("Да", "Так"),
    "No": ("Нет", "Ні"),
    "YES": ("ДА", "ТАК"),
    "NO": ("НЕТ", "НІ"),
    "OK": ("ОК", "ОК"),
    "Cancel": ("Отмена", "Скасувати"),
    "Back": ("Назад", "Назад"),
    "Save": ("Сохранить", "Зберегти"),
    "Load": ("Загрузить", "Завантажити"),
    "Quick Save": ("Быстрое сохр.", "Швидке збереж."),
    "Config": ("Настройки", "Налаштування"),
    "Options": ("Настройки", "Налаштування"),
    "System": ("Система", "Система"),
    "System Menu": ("Системное меню", "Системне меню"),
    "Return to Title": ("В главное меню", "У головне меню"),
    "Pub": ("Таверна", "Таверна"),
    "Shop": ("Магазин", "Крамниця"),
    "Bazaar": ("Базар", "Базар"),
    "Auction House": ("Аукционный дом", "Аукціонний дім"),
    "Aerodrome": ("Аэродром", "Аеродром"),
    "Clan": ("Клан", "Клан"),
    "Clan Info": ("Инфо о клане", "Інфо про клан"),
    "Party": ("Отряд", "Загін"),
    "Quest": ("Задание", "Завдання"),
    "Quests": ("Задания", "Завдання"),
    "Quest Report": ("Отчёт о задании", "Звіт про завдання"),
    "Dispatch Report": ("Отчёт о поручении", "Звіт про доручення"),
    "Task Report": ("Отчёт о хронике", "Звіт про хроніку"),
    "Law": ("Закон", "Закон"),
    "Laws": ("Законы", "Закони"),
    "View Law": ("Закон боя", "Закон бою"),
    "Status": ("Статус", "Статус"),
    "Equip": ("Снаряжение", "Спорядження"),
    "Item": ("Предмет", "Предмет"),
    "Items": ("Предметы", "Предмети"),
    "Item List": ("Список предметов", "Список предметів"),
    "Optimize": ("Оптимально", "Оптимально"),
    "Effect": ("Эффект", "Ефект"),
    "Ability": ("Умение", "Уміння"),
    "Abilities": ("Умения", "Уміння"),
    "Ability Name": ("Название умения", "Назва уміння"),
    "Job": ("Профессия", "Професія"),
    "Jobs": ("Профессии", "Професії"),
    "NOT USED": ("НЕ ИСПОЛЬЗ.", "НЕ ВИКОРИСТ."),

    # Stats & Battle Commands
    "HP": ("HP", "HP"),
    "MP": ("MP", "MP"),
    "CP": ("CP", "CP"),
    "AP": ("AP", "AP"),
    "EXP": ("EXP", "EXP"),
    "MVP": ("MVP", "MVP"),
    "0 HP": ("0 HP", "0 HP"),
    "HP Critical": ("Крит. HP", "Крит. HP"),
    "Level": ("Уровень", "Рівень"),
    "Attack": ("Атака", "Атака"),
    "Defense": ("Защита", "Захист"),
    "Magick": ("Магия", "Магія"),
    "Resistance": ("Сопротивление", "Опір"),
    "Move": ("Ход", "Хід"),
    "Jump": ("Прыжок", "Стрибок"),
    "Evasion": ("Уклонение", "Ухилення"),
    "Speed": ("Скорость", "Швидкість"),
    "Action": ("Действие", "Дія"),
    "Wait": ("Ждать", "Чекати"),
    "Flee": ("Сбежать", "Втекти"),
    "Miss": ("Промах", "Промах"),
    "Summon Scion": ("Призыв Эспера", "Приклик Еспера"),
    "Dismount": ("Спешиться", "Спішитися"),
    "Mount": ("Оседлать", "Осідлати"),
    "Take Treasure": ("Взять сокровище", "Взяти скарб"),
    "Empower": ("Усилить", "Посилити"),
    "Talk": ("Говорить", "Говорити"),
    "Examine": ("Осмотреть", "Оглянути"),
    "Search": ("Искать", "Шукати"),
    "Investigate": ("Изучить", "Дослідити"),
    "Gather": ("Собрать", "Зібрати"),
    "Collect": ("Собрать", "Зібрати"),
    "Experiment": ("Опыт", "Дослід"),
    "Inquire": ("Расспросить", "Розпитати"),
    "Place Urn": ("Поставить урну", "Поставити урну"),
    "Check Detector": ("Проверить датчик", "Перевірити датчик"),
    "Taste": ("Попробовать", "Скуштувати"),
    "Charge": ("Зарядить", "Зарядити"),
    "Swab the Deck": ("Драить палубу", "Драїти палубу"),
    "Press": ("Нажать", "Натиснути"),

    # Unit / Party / Config Menu Commands (SF[9])
    "\\cCB:06\\Begin Battle": ("\\cCB:06\\Начать бой", "\\cCB:06\\Почати бій"),
    "\\cCB:07\\Equip Units": ("\\cCB:07\\Снарядить бойцов", "\\cCB:07\\Спорядити бійців"),
    "\\cCB:07\\Help": ("\\cCB:07\\Справка", "\\cCB:07\\Довідка"),
    "\\cCB:07\\Unit Info": ("\\cCB:07\\Инфо о бойце", "\\cCB:07\\Інфо про бійця"),
    "Unit Info": ("Инфо о бойце", "Інфо про бійця"),
    "View Equipment": ("Снаряжение", "Спорядження"),
    "View Abilities": ("Умения", "Уміння"),
    "Change Equipment": ("Сменить снаряжение", "Змінити спорядження"),
    "Set Abilities": ("Выбрать умения", "Обрати уміння"),
    "Change Jobs": ("Сменить профессию", "Змінити професію"),
    "Sort Units": ("Сортировать бойцов", "Сортувати бійців"),
    "Dismiss Unit": ("Исключить бойца", "Виключити бійця"),
    "Unit Number": ("Номер бойца", "Номер бійця"),
    "Manual Sort": ("Ручная сортировка", "Ручне сортування"),
    "Hire Unit": ("Принять бойца", "Прийняти бійця"),
    "Turn Unit Away": ("Отказать бойцу", "Відмовити бійцю"),
    "Lv. 1 Loot": ("Трофеи ур. 1", "Трофеї рів. 1"),
    "Lv. 2 Loot": ("Трофеи ур. 2", "Трофеї рів. 2"),
    "Lv. 3 Loot": ("Трофеи ур. 3", "Трофеї рів. 3"),
    "Lv. 4 Loot": ("Трофеи ур. 4", "Трофеї рів. 4"),
    "Purse": ("Кошелёк", "Гаманець"),
    "\\cCA:0C\\ Gil": ("\\cCA:0C\\ гил", "\\cCA:0C\\ гіл"),
    "\\cCB:06\\Item List": ("\\cCB:06\\Список предметов", "\\cCB:06\\Список предметів"),
    "\\cCB:06\\Remove Equipment": ("\\cCB:06\\Снять снаряжение", "\\cCB:06\\Зняти спорядження"),
    "\\cCB:06\\Clear Ability": ("\\cCB:06\\Убрать умение", "\\cCB:06\\Прибрати уміння"),
    "Clear Ability": ("Убрать умение", "Прибрати уміння"),
    "\\cCB:08\\\\cCB:09\\Item Info": ("\\cCB:08\\\\cCB:09\\Инфо о предмете", "\\cCB:08\\\\cCB:09\\Інфо про предмет"),
    "\\cCB:08\\Job List": ("\\cCB:08\\Список профессий", "\\cCB:08\\Список професій"),
    "Original Equipment": ("Исходное снаряжение", "Початкове спорядження"),
    "\\cCB:07\\Remove": ("\\cCB:07\\Снять", "\\cCB:07\\Зняти"),
    "\\cCB:06\\Main Menu": ("\\cCB:06\\Главное меню", "\\cCB:06\\Головне меню"),
    "\\cCB:06\\Confirm Party": ("\\cCB:06\\Подтвердить отряд", "\\cCB:06\\Підтвердити загін"),
    "\\cCB:06\\Dispatch!": ("\\cCB:06\\Отправить!", "\\cCB:06\\Відправити!"),
    "\\cCB:04\\Dispatch": ("\\cCB:04\\Поручить", "\\cCB:04\\Доручити"),
    "\\cCB:04\\Quest Roster": ("\\cCB:04\\Журнал заданий", "\\cCB:04\\Журнал завдань"),
    "\\cCB:04\\Abandon Quest": ("\\cCB:04\\Отменить задание", "\\cCB:04\\Скасувати завдання"),
    "\\cCB:04\\Place Unit": ("\\cCB:04\\Разместить бойца", "\\cCB:04\\Розмістити бійця"),
    "\\cCB:09\\Swap Units": ("\\cCB:09\\Поменять местами", "\\cCB:09\\Поміняти місцями"),
    "\\cCB:05\\Cancel": ("\\cCB:05\\Отмена", "\\cCB:05\\Скасувати"),
    "\\cCB:05\\Back": ("\\cCB:05\\Назад", "\\cCB:05\\Назад"),
    "\\cCB:05\\Remove Unit": ("\\cCB:05\\Убрать бойца", "\\cCB:05\\Прибрати бійця"),
    "\\cCB:07\\Sort All": ("\\cCB:07\\Сортировать всё", "\\cCB:07\\Сортувати все"),
    "\\cCB:09\\Ability Info": ("\\cCB:09\\Инфо об умении", "\\cCB:09\\Інфо про уміння"),
    "\\cCB:08\\\\cCB:09\\Change Categories": ("\\cCB:08\\\\cCB:09\\Сменить категорию", "\\cCB:08\\\\cCB:09\\Змінити категорію"),
    "\\cCB:06\\Config": ("\\cCB:06\\Настройки", "\\cCB:06\\Налаштування"),
    "List Unequippable Items": ("Недоступные предметы", "Недоступні предмети"),
    "Message Speed": ("Скорость текста", "Швидкість тексту"),
    "Cursor Movement": ("Движение курсора", "Рух курсора"),
    "Main Display": ("Главный экран", "Головний екран"),
    "Lower Screen": ("Нижний экран", "Нижній екран"),
    "Upper Screen": ("Верхний экран", "Верхній екран"),
    "1-Line Help": ("Подсказка в 1 стр.", "Підказка в 1 ряд."),

    # Concatenated prefixes/suffixes (preserve trailing spaces!)
    "of ": (" ", " "),
    "End of Round ": ("Конец раунда ", "Кінець раунду "),
    "SELECT: ": ("ВЫБОР: ", "ВИБІР: "),
    "\\cCB:07\\Sort: ": ("\\cCB:07\\Сортировка: ", "\\cCB:07\\Сортування: "),
    "Quest Type: ": ("Тип задания: ", "Тип завдання: "),
    "Reward: ": ("Награда: ", "Нагорода: "),
    "Leader: ": ("Лидер: ", "Лідер: "),
    "Destination: ": ("Место: ", "Місце: "),
    "Result: ": ("Итог: ", "Підсумок: "),
    "Quest: ": ("Задание: ", "Завдання: "),

    # Pub / Quest / Auction UI (SF[16] & SF[17])
    "Rumors": ("Слухи", "Чутки"),
    "Notices": ("Новости", "Новини"),
    "Quest Roster": ("Журнал заданий", "Журнал завдань"),
    "Current Quests": ("Текущие задания", "Поточні завдання"),
    "Clan Trials": ("Испытания клана", "Випробування клану"),
    "New": ("Новые", "Нові"),
    "Recent": ("Недавние", "Нещодавні"),
    "Other": ("Прочие", "Інші"),
    "Accepted": ("Принято", "Прийнято"),
    "Dispatched": ("Отправлено", "Відправлено"),
    "Newest First": ("Сначала новые", "Спочатку нові"),
    "Oldest First": ("Сначала старые", "Спочатку старі"),
    "By Fee": ("По взносу", "За внеском"),
    "By Rank": ("По рангу", "За рангом"),
    "By Duration": ("По сроку", "За строком"),
    "By Type": ("По типу", "За типом"),
    "Items (Required)": ("Предметы (нужны)", "Предмети (потрібні)"),
    "Talents (Required)": ("Таланты (нужны)", "Таланти (потрібні)"),
    "Recommended for Dispatch": ("Подходит для поручения", "Підходить для доручення"),
    "Dispatch: Yes": ("Поручение: Да", "Доручення: Так"),
    "Dispatch: No": ("Поручение: Нет", "Доручення: Ні"),
    "Dispatch": ("Поручение", "Доручення"),
    "Battle": ("Битва", "Битва"),
    "Headhunt": ("Охота за головами", "Полювання за головами"),
    "Item Recovery": ("Поиск предметов", "Пошук предметів"),
    "Investigation": ("Расследование", "Розслідування"),
    "Delivery": ("Доставка", "Доставка"),
    "Meet Objectives": ("Выполнить условия", "Виконати умови"),
    "Satisfy Petitioner": ("Помочь заказчику", "Допомогти замовнику"),
    "Uphold the Law": ("Соблюсти закон", "Дотриматися закону"),
    "Escort": ("Сопровождение", "Супровід"),
    "Defeat Mark": ("Одолеть цель", "Здолати ціль"),
    "Complete!": ("Выполнено!", "Виконано!"),
    "Success": ("Успех", "Успіх"),
    "Battle Lost": ("Бой проигран", "Бій програно"),
    "Task Failed": ("Не выполнено", "Не виконано"),
    "Failed": ("Провал", "Провал"),
    "Entry Fee:": ("Взнос:", "Внесок:"),
    "Enter": ("Участвовать", "Брати участь"),
    "Areas": ("Зоны", "Зони"),
    "Records": ("Рекорды", "Рекорди"),
    "Token Emporium": ("Лавка жетонов", "Лавка жетонів"),
    "Tokens": ("Жетоны", "Жетони"),
    "Retire": ("Выйти", "Вийти"),
    "\\cCB:06\\Prizes": ("\\cCB:06\\Призы", "\\cCB:06\\Призи"),
    "Camoa Auction House": ("Аукционный дом Камоа", "Аукціонний дім Камоа"),
    "Graszton Auction House": ("Аукционный дом Грасстона", "Аукціонний дім Грасстона"),
    "Moorabella Auction House": ("Аукционный дом Мурабеллы", "Аукціонний дім Мурабелли"),
    "Fluorgis Auction House": ("Аукционный дом Флуоргиса", "Аукціонний дім Флуоргіса"),
    "Goug Auction House": ("Аукционный дом Гоуга", "Аукціонний дім Гоуга"),

    # Clan Talents & Races
    "Teamwork": ("Команда", "Команда"),
    "Adaptability": ("Адаптация", "Адаптація"),
    "Negotiation": ("Переговоры", "Переговори"),
    "Aptitude": ("Талант", "Хист"),
    "Hume": ("Хьюм", "Г'юм"),
    "Bangaa": ("Банга", "Банга"),
    "Nu Mou": ("Ну Моу", "Ну Моу"),
    "Viera": ("Виера", "Вієра"),
    "Moogle": ("Мугл", "Мугл"),
    "Seeq": ("Сик", "Сік"),
    "Gria": ("Грия", "Грія"),

    # 12 Ivalice Months
    "Blackfrost": ("Хладочернь", "Холодочорнь"),
    "Skyfrost": ("Небостужа", "Небостужа"),
    "Greenfire": ("Зеленопламень", "Зеленопломінь"),
    "Bloodfire": ("Кровопламень", "Кровопломінь"),
    "Rosefire": ("Розопламень", "Розопломінь"),
    "Coppersun": ("Медносолнце", "Мідносонце"),
    "Goldsun": ("Златосолнце", "Златосонце"),
    "Silversun": ("Сребросолнце", "Срібносонце"),
    "Ashleaf": ("Пеплолист", "Попелолист"),
    "Mistleaf": ("Туманолист", "Туманолист"),
    "Emberleaf": ("Углелист", "Вуглелист"),
    "Plumfrost": ("Сливостужа", "Сливостужа"),

    # 20 Regions (SF[4])
    "Targ Wood": ("Лес Тарг", "Ліс Тарг"),
    "Camoa": ("Камоа", "Камоа"),
    "Baptiste Hill": ("Холм Баптист", "Пагорб Баптист"),
    "The Bisga Greenlands": ("Луга Бисги", "Луки Бісги"),
    "Graszton": ("Грасстон", "Грасстон"),
    "The Aldanna Range": ("Хребет Алданна", "Хребет Алданна"),
    "Zedlei Forest": ("Лес Зедлей", "Ліс Зедлей"),
    "The Galerria Deep": ("Впадина Галеррия", "Западина Галеррія"),
    "Moorabella": ("Мурабелла", "Мурабелла"),
    "Fluorgis": ("Флуоргис", "Флуоргіс"),
    "Tramdine Fens": ("Топи Трамдин", "Болота Трамдін"),
    "Nazan Mines": ("Шахты Назан", "Шахти Назан"),
    "Aisenfield": ("Айзенфилд", "Айзенфілд"),
    "Sant D'alsa Bluff": ("Утёс Сант-Д'Альса", "Скеля Сант-Д'Альса"),
    "The Rupie Mountains": ("Горы Рупи", "Гори Рупі"),
    "The Ruins of Delgantua": ("Руины Дельгантуа", "Руїни Дельгантуа"),
    "Goug": ("Гоуг", "Гоуг"),
    "Kthili Sands": ("Пески Ктили", "Піски Ктілі"),
    "The Neslowe Passage": ("Проход Неслоу", "Прохід Неслоу"),
    "Zellea, the Forbidden Land": ("Зеллея, Запретная земля", "Зеллея, Заборонена земля"),

    # All 56 Playable Jobs + Key Monster Classes (SF[1])
    "Soldier": ("Солдат", "Солдат"),
    "Warrior": ("Воин", "Воїн"),
    "Paladin": ("Паладин", "Паладин"),
    "Fighter": ("Боец", "Боєць"),
    "Gladiator": ("Гладиатор", "Гладіатор"),
    "Dragoon": ("Драгун", "Драгун"),
    "Defender": ("Защитник", "Захисник"),
    "Templar": ("Тамплиер", "Тамплієр"),
    "Moogle Knight": ("Рыцарь-мугл", "Лицар-мугл"),
    "Fencer": ("Фехтовальщик", "Фехтувальник"),
    "Spellblade": ("Маг клинка", "Маг клинка"),
    "Berserker": ("Берсерк", "Берсерк"),
    "Lanista": ("Ланиста", "Ланіста"),
    "Viking": ("Викинг", "Вікінг"),
    "Raptor": ("Раптор", "Раптор"),
    "Ravager": ("Разоритель", "Руйнівник"),
    "White Mage": ("Белый маг", "Білий маг"),
    "Black Mage": ("Чёрный маг", "Чорний маг"),
    "Green Mage": ("Зелёный маг", "Зелений маг"),
    "Time Mage": ("Маг времени", "Маг часу"),
    "Blue Mage": ("Синий маг", "Синій маг"),
    "Red Mage": ("Красный маг", "Червоний маг"),
    "Arcanist": ("Арканист", "Арканіст"),
    "Illusionist": ("Иллюзионист", "Ілюзіоніст"),
    "Alchemist": ("Алхимик", "Алхімік"),
    "Summoner": ("Призыватель", "Прикликач"),
    "Seer": ("Провидец", "Провидець"),
    "Elementalist": ("Стихийник", "Стихійник"),
    "Bishop": ("Епископ", "Єпископ"),
    "Sage": ("Мудрец", "Мудрець"),
    "Geomancer": ("Геомант", "Геомант"),
    "Bard": ("Бард", "Бард"),
    "Thief": ("Вор", "Злодій"),
    "Ninja": ("Ниндзя", "Ніндзя"),
    "White Monk": ("Белый монах", "Білий монах"),
    "Master Monk": ("Мастер-монах", "Майстер-монах"),
    "Parivir": ("Паривир", "Паривір"),
    "Assassin": ("Ассасин", "Асасин"),
    "Trickster": ("Трикстер", "Трікстер"),
    "Heritor": ("Наследник", "Спадкоємець"),
    "Animist": ("Анимист", "Аніміст"),
    "Beastmaster": ("Зверолов", "Звіролов"),
    "Chocobo Knight": ("Рыцарь чокобо", "Лицар чокобо"),
    "Ranger": ("Рейнджер", "Рейнджер"),
    "Juggler": ("Жонглёр", "Жонглер"),
    "Tinker": ("Механик", "Механік"),
    "Scholar": ("Учёный", "Вчений"),
    "Archer": ("Лучник", "Лучник"),
    "Hunter": ("Охотник", "Мисливець"),
    "Sniper": ("Снайпер", "Снайпер"),
    "Fusilier": ("Фузилёр", "Фузилер"),
    "Cannoneer": ("Канонир", "Канонір"),
    "Flintlock": ("Мушкетёр", "Мушкетер"),
    "Sky Pirate": ("Небесный пират", "Небесний пірат"),
    "Dancer": ("Танцор", "Танцюрист"),
    "Agent": ("Агент", "Агент"),
    "Wolf": ("Волк", "Вовк"),
    "Paper-Rock-Scissors": ("Камень-ножницы-бумага", "Камінь-ножиці-папір"),

    # Status Effects (SF[12])
    "KO": ("Нокаут", "Нокаут"),
    "Quicken": ("Ускорение", "Прискорення"),
    "Reraise": ("Автовоскрешение", "Автовоскресіння"),
    "\\cCB:17\\ Reraise": ("\\cCB:17\\ Автовоскрешение", "\\cCB:17\\ Автовоскресіння"),
    "Regen": ("Регенерация", "Регенерація"),
    "Astra": ("Астра", "Астра"),
    "Reflect": ("Отражение", "Відбиття"),
    "Stone": ("Окаменение", "Скам'яніння"),
    "Berserk": ("Берсерк", "Берсерк"),
    "Toad": ("Жаба", "Жаба"),
    "Poison": ("Яд", "Отрута"),
    "Blind": ("Слепота", "Сліпота"),
    "Invisible": ("Невидимость", "Невидимість"),
    "Shield": ("Щит", "Щит"),
    "Focus": ("Концентрация", "Концентрація"),
    "Evasion 0": ("Уклонение 0", "Ухилення 0"),
    "Critical↑": ("Крит. шанс↑", "Крит. шанс↑"),
    "Cover": ("Прикрытие", "Прикриття"),
    "Covered": ("Под прикрытием", "Під прикриттям"),
    "Doom": ("Рок", "Приречення"),
    "Haste": ("Спешка", "Поспіх"),
    "Slow": ("Медлительность", "Сповільнення"),
    "Stop": ("Остановка", "Зупинка"),
    "Shell": ("Панцирь", "Панцир"),
    "Protect": ("Защита", "Захист"),
    "Sleep": ("Сон", "Сон"),
    "Silence": ("Немота", "Німота"),
    "Confuse": ("Замешательство", "Конфуз"),
    "Charm": ("Чары", "Чари"),
    "Immobilize": ("Обездвиживание", "Знерухомлення"),
    "Disable": ("Бессилие", "Безсилля"),
    "Addle": ("Забвение", "Забуття"),
    "Bulwark": ("Оплот", "Оплот"),
    "Speed↓": ("Скорость↓", "Швидкість↓"),
    "Attack↑": ("Атака↑", "Атака↑"),
    "Attack↓": ("Атака↓", "Атака↓"),
    "Magick↑": ("Магия↑", "Магія↑"),
    "Magick↓": ("Магия↓", "Магія↓"),
    "Defense↑": ("Защита↑", "Захист↑"),
    "Defense↓": ("Защита↓", "Захист↓"),
    "Resistance↑": ("Сопротивление↑", "Опір↑"),
    "Resistance↓": ("Сопротивление↓", "Опір↓"),
    "Resilience↑": ("Стойкость↑", "Стійкість↑"),
    "Resilience↓": ("Стойкость↓", "Стійкість↓"),
    "Accuracy↑": ("Точность↑", "Точність↑"),
    "Move↑": ("Ход↑", "Хід↑"),
    "Evasion↑": ("Уклонение↑", "Ухилення↑"),
    "Critical: Evasion↑": ("Крит.: Уклонение↑", "Крит.: Ухилення↑"),
    "Counter": ("Контратака", "Контратака"),
    "Always Counter": ("Всегда контратака", "Завжди контратака"),
    "Primed": ("Взведён", "Зведений"),
    "Targeted": ("Под прицелом", "Під прицілом"),
    "Oil": ("Масло", "Олія"),
    "Libra": ("Либра", "Лібра"),

    # Laws (SF[14])
    "Harming Monsters": ("Вред монстрам", "Шкода монстрам"),
    "Harming Humes": ("Вред хьюмам", "Шкода г'юмам"),
    "Harming Bangaa": ("Вред банга", "Шкода банга"),
    "Harming Nu Mou": ("Вред ну моу", "Шкода ну моу"),
    "Harming Viera": ("Вред виера", "Шкода вієра"),
    "Harming Moogles": ("Вред муглам", "Шкода муглам"),
    "Harming Seeq": ("Вред сикам", "Шкода сікам"),
    "Harming Gria": ("Вред гриям", "Шкода гріям"),
    "Harming Males": ("Вред мужчинам", "Шкода чоловікам"),
    "Harming Females": ("Вред женщинам", "Шкода жінкам"),
    "Harming the Opposite Sex": ("Вред другому полу", "Шкода іншій статі"),
    "Harming the Weak": ("Вред слабым", "Шкода слабким"),
    "Summoning Scions": ("Призыв Эсперов", "Приклик Есперів"),
    "Opportunity Commands": ("Ответные команды", "Команди шансу"),
    "Actions by Humes": ("Действия хьюмов", "Дії г'юмів"),
    "Actions by Bangaa": ("Действия банга", "Дії банга"),
    "Actions by Nu Mou": ("Действия ну моу", "Дії ну моу"),
    "Actions by Viera": ("Действия виера", "Дії вієра"),
    "Actions by Moogles": ("Действия муглов", "Дії муглів"),
    "Actions by Seeq": ("Действия сиков", "Дії сіків"),
    "Actions by Gria": ("Действия грий", "Дії грій"),
    "Targeting Adjacent Units": ("Цель рядом", "Ціль поруч"),
    "Targeting Distant Units": ("Дальняя цель", "Дальня ціль"),
    "Targeting an Area": ("Удар по площади", "Удар по площі"),
    "Targeting Self": ("Действие на себя", "Дія на себе"),
    "Targeting All Units": ("Действие на всех", "Дія на всіх"),
    "Restoring HP": ("Восстановление HP", "Відновлення HP"),
    "Restoring MP": ("Восстановление MP", "Відновлення MP"),
    "Back Attack": ("Удар в спину", "Удар у спину"),
    "Missing": ("Промахи", "Промахи"),
    "Being Robbed": ("Кража у вас", "Крадіжка у вас"),
    "Reaction Abilities": ("Ответные умения", "Реакції"),
    "Using ≥ 20 MP": ("Трата ≥ 20 MP", "Витрата ≥ 20 MP"),
    "Using MP": ("Трата MP", "Витрата MP"),
    "Not Using MP": ("Без траты MP", "Без витрати MP"),
    "Smash Gauge ≥ 60%": ("Шкала удара ≥ 60%", "Шкала удару ≥ 60%"),
    "Not Moving 1 Tile": ("Ход меньше 1 кл.", "Хід менше 1 кл."),
    "Not Moving 3 Tiles": ("Ход меньше 3 кл.", "Хід менше 3 кл."),
    "Not Moving": ("Без движения", "Без руху"),
    "Height ≥ 10": ("Высота ≥ 10", "Висота ≥ 10"),

    # Common Items & Equipment False Friends
    "Potion": ("Зелье", "Зілля"),
    "Hi-Potion": ("Суперзелье", "Суперзілля"),
    "X-Potion": ("Мегазелье", "Мегазілля"),
    "Ether": ("Эфир", "Ефір"),
    "Elixir": ("Эликсир", "Еліксір"),
    "Phoenix Down": ("Перо феникса", "Перо фенікса"),
    "Bandage": ("Повязка", "Пов'язка"),
    "Chainmail": ("Кольчуга", "Кольчуга"),
    "Carabineer Mail": ("Доспех карабинера", "Обладунок карабінера"),
    "Circlet": ("Диадема", "Діадема"),
    "Black Robe": ("Чёрная мантия", "Чорна мантія"),
    "White Robe": ("Белая мантия", "Біла мантія"),
    "Red Robe": ("Красная мантия", "Червона мантія"),
    "Rod": ("Жезл", "Жезл"),
    "Brawn!": ("Сила!", "Сила!"),
    "Brains!": ("Ум!", "Розум!"),
    "Yikes!\\cC2:00\\\\end\\": ("Ой-ой!\\cC2:00\\\\end\\", "Ой-ой!\\cC2:00\\\\end\\"),
    "*snap* *snap*\\cC2:00\\\\end\\": ("*щёлк* *щёлк*\\cC2:00\\\\end\\", "*клац* *клац*\\cC2:00\\\\end\\"),
    "Unggrrrrr...\\cC2:00\\\\end\\": ("Унгр-р-р...\\cC2:00\\\\end\\", "Унгр-р-р...\\cC2:00\\\\end\\"),
    "Gwwwooorg!\\cC2:00\\\\end\\": ("Гву-о-орг!\\cC2:00\\\\end\\", "Гву-о-орг!\\cC2:00\\\\end\\"),
    "No job assigned.\\cC2:00\\\\end\\": ("Профессия не выбрана.\\cC2:00\\\\end\\", "Професію не обрано.\\cC2:00\\\\end\\"),
    "Nothing equipped.\\cC2:00\\\\end\\": ("Ничего не надето.\\cC2:00\\\\end\\", "Нічого не одягнуто.\\cC2:00\\\\end\\"),
    "The \\cCA:18\\ job is now available!\\cC2:00\\\\end\\": ("Профессия «\\cCA:18\\» теперь доступна!\\cC2:00\\\\end\\", "Професія «\\cCA:18\\» тепер доступна!\\cC2:00\\\\end\\"),
    "Party dispatched.\nDays remaining: \\cCA:25\\\\cC9:00\\\\end\\": ("Отряд отправлен.\nОсталось дней: \\cCA:25\\\\cC9:00\\\\end\\", "Загін відправлено.\nЗалишилося днів: \\cCA:25\\\\cC9:00\\\\end\\"),

    # Opening Monologue ev[42] (100% Literary Polish!)
    "Summer vacation's so close\nI can taste it.\\endPage\\\\end\\I'm out that door as soon as\nthe teacher stops talking.\\cC2:00\\\\end\\": (
        "Летние каникулы уже совсем\nрядом!\\endPage\\\\end\\Вылечу за дверь, как только\nучитель договорит.\\cC2:00\\\\end\\",
        "Літні канікули вже зовсім\nпоруч!\\endPage\\\\end\\Вилечу за двері, щойно\nвчитель закінчить урок.\\cC2:00\\\\end\\",
    ),
    "Summer homework: keep a journal.\nThat's not too bad.\\endPage\\\\end\\Better write my name on my\nnotebook before I forget.\\cC2:00\\\\end\\": (
        "Задание на лето — вести дневник.\nНе так уж и плохо.\\endPage\\\\end\\Надо подписать тетрадь,\nпока не забыл.\\cC2:00\\\\end\\",
        "Завдання на літо — вести щоденник.\nНе так уже й погано.\\endPage\\\\end\\Треба підписати зошит,\nпоки не забув.\\cC2:00\\\\end\\",
    ),
    "Don't get me wrong, I'm not crazy about\nhomework. Just, it could be worse.\\endPage\\\\end\\And I can already guess what my\nfirst entry's going to be:\\endPage\\\\end\\\"Summer Vacation, Day 1: Aunt chewed\nme out. Grounded for a week.\"\\cC2:00\\\\end\\": (
        "Не поймите превратно, я не фанат\nдомашки. Просто могло быть и хуже.\\endPage\\\\end\\И я уже знаю, какой будет моя\nпервая запись:\\endPage\\\\end\\«Летние каникулы, день 1: Тётя\nотчитала меня. Наказан на неделю.»\\cC2:00\\\\end\\",
        "Не подумайте зайвого, я не фанат\nдомашки. Просто могло бути й гірше.\\endPage\\\\end\\І я вже знаю, яким буде мій\nперший запис:\\endPage\\\\end\\«Літні канікули, день 1: Тітка\nвідчитала мене. Покараний на тиждень.»\\cC2:00\\\\end\\",
    ),
    "Maybe this journal thing's not\nsuch a great idea after all.\\endPage\\\\end\\Oh, we got another assignment, due\ntoday: \"My Summer Vacation.\"\\endPage\\\\end\\We're supposed to write our goals for\nthe summer. Well, here goes...\\cC2:00\\\\end\\": (
        "Пожалуй, не такой уж интересный\nвыйдет дневник.\\endPage\\\\end\\Ах да, ещё одно задание на сегодня:\n«Мои летние каникулы».\\endPage\\\\end\\Нужно записать свои цели на лето.\nЧто ж, приступим...\\cC2:00\\\\end\\",
        "Мабуть, не надто цікавий вийде\nщоденник.\\endPage\\\\end\\Ах так, ще одне завдання на сьогодні:\n«Мої літні канікули».\\endPage\\\\end\\Треба записати свої цілі на літо.\nЩо ж, почнімо...\\cC2:00\\\\end\\",
    ),
    "Heh, that all sounds pretty convincing.\nSummer vacation, here I come!\\cC2:00\\\\end\\": (
        "Хех, звучит вполне убедительно.\nЛетние каникулы, я иду!\\cC2:00\\\\end\\",
        "Хех, звучить цілком переконливо.\nЛітні канікули, я йду!\\cC2:00\\\\end\\",
    ),
    "...Not that I have any idea\nwhat I'm doing this summer.\\cC2:00\\\\end\\": (
        "...Хотя я без понятия,\nчем займусь этим летом.\\cC2:00\\\\end\\",
        "...Хоча я й гадки не маю,\nчим займуся цього літа.\\cC2:00\\\\end\\",
    ),
    "But, I guess not having any\nexpectations isn't all bad.\\cC2:00\\\\end\\": (
        "Впрочем, когда ничего заранее\nне планируешь — тоже неплохо.\\cC2:00\\\\end\\",
        "Утім, коли нічого наперед\nне плануєш — теж непогано.\\cC2:00\\\\end\\",
    ),
    "I mean, whatever ends up happening,\nit'll be a surprise!\\cC2:00\\\\end\\": (
        "Ведь что бы ни случилось,\nэто будет сюрприз!\\cC2:00\\\\end\\",
        "Адже що б не сталося,\nце буде сюрприз!\\cC2:00\\\\end\\",
    ),

    # Key Opening Classroom & Library Cutscene Lines ev[103]
    "Defeat Klesta!\\cC2:00\\\\end\\": ("Одолейте Клесту!\\cC2:00\\\\end\\", "Здолайте Клесту!\\cC2:00\\\\end\\"),
    "There's the bell.\\cC2:00\\\\end\\": ("Вот и звонок.\\cC2:00\\\\end\\", "Ось і дзвоник.\\cC2:00\\\\end\\"),
    "Have a good summer.\\cC2:00\\\\end\\": ("Хороших вам каникул.\\cC2:00\\\\end\\", "Гарних вам канікул.\\cC2:00\\\\end\\"),
    "Class dismissed!\\cC2:00\\\\end\\": ("Урок окончен!\\cC2:00\\\\end\\", "Урок закінчено!\\cC2:00\\\\end\\"),
    "Not you, \\cCA:00\\\nClemens!\\endPage\\\\end\\Sorry, but your vacation\ndoesn't start quite yet.\\endPage\\\\end\\Your friends are going home,\nbut you're going straight to\nthe library, young man.\\cC2:00\\\\end\\": (
        "А ты останься, \\cCA:00\\\nКлеменс!\\endPage\\\\end\\Увы, твои каникулы начнутся\nчуть позже.\\endPage\\\\end\\Твои друзья идут домой, а ты\nотправишься прямиком в библиотеку,\nмолодой человек.\\cC2:00\\\\end\\",
        "А ти залишся, \\cCA:00\\\nКлеменс!\\endPage\\\\end\\На жаль, твої канікули почнуться\nтрохи пізніше.\\endPage\\\\end\\Твої друзі йдуть додому, а ти\nвирушиш просто до бібліотеки,\nюначе.\\cC2:00\\\\end\\",
    ),
    "Aw, c'mon, Mr. Blair!\nWhy?\\cC2:00\\\\end\\": (
        "Ну мистер Блэр!\nЗа что?\\cC2:00\\\\end\\",
        "Ну містере Блер!\nЗа що?\\cC2:00\\\\end\\",
    ),
    "Think about it.\\cC2:00\\\\end\\": ("Сам подумай.\\cC2:00\\\\end\\", "Сам подумай.\\cC2:00\\\\end\\"),
    "Mmmmm...\nDone. I got nothing.\\cC2:00\\\\end\\": (
        "Хм-м...\nГотово. Ничего не придумал.\\cC2:00\\\\end\\",
        "Хм-м...\nГотово. Нічого не спадає на думку.\\cC2:00\\\\end\\",
    ),
    "Let's take a trip down\nmemory lane...to this\nmorning!\\endPage\\\\end\\When you were late to my\nclass for theーhow many\ntimes is it now?\\cC2:00\\\\end\\": (
        "Давай освежим память...\nи вспомним сегодняшнее утро!\\endPage\\\\end\\Когда ты опоздал на мой урок\nуже в который раз по счёту?\\cC2:00\\\\end\\",
        "Давай освіжимо пам'ять...\nі згадаємо сьогоднішній ранок!\\endPage\\\\end\\Коли ти запізнився на мій урок\nуже вкотре за цей рік?\\cC2:00\\\\end\\",
    ),
    "That would be...\nI don't know.\\cC2:00\\\\end\\": (
        "Это было... не знаю.\\cC2:00\\\\end\\",
        "Це було... не знаю.\\cC2:00\\\\end\\",
    ),
    "Enough times that you've\nforgotten, apparently!\\endPage\\\\end\\\\cCA:00\\...\nYou're not a bad student\nby any means.\\endPage\\\\end\\But, occasionally, you\nrequire a little...\ncorrection, shall we say.\\cC2:00\\\\end\\": (
        "Столько раз, что ты уже\nи со счёту сбился!\\endPage\\\\end\\\\cCA:00\\...\nТы вовсе не плохой ученик.\\endPage\\\\end\\Но порой тебе требуется\nнебольшое... перевоспитание,\nскажем так.\\cC2:00\\\\end\\",
        "Стільки разів, що ти вже\nй лік утратив!\\endPage\\\\end\\\\cCA:00\\...\nТи зовсім не поганий учень.\\endPage\\\\end\\Але часом тобі потрібне\nневеличке... перевиховання,\nскажімо так.\\cC2:00\\\\end\\",
    ),
    "Which is why, I have decided\nto put you in charge of\ncleaning up the library.\\endPage\\\\end\\Maybe a little straightening\nup there will help straighten\nyou out, too.\\cC2:00\\\\end\\": (
        "Поэтому я решил поручить тебе\nуборку школьной библиотеки.\\endPage\\\\end\\Быть может, наводя порядок там,\nты наведёшь порядок и в голове.\\cC2:00\\\\end\\",
        "Тому я вирішив доручити тобі\nприбирання шкільної бібліотеки.\\endPage\\\\end\\Можливо, наводячи лад там,\nти наведеш лад і в голові.\\cC2:00\\\\end\\",
    ),
    "Vacations are to be earned.\nAnd you've got a lot of earning\nto do, my boy.\\endPage\\\\end\\Mr. Randell's down in the library.\nDon't keep him waiting.\\cC2:00\\\\end\\": (
        "Каникулы нужно заслужить.\nА тебе ещё стараться и стараться,\nмой мальчик.\\endPage\\\\end\\Мистер Рэнделл ждёт в библиотеке.\nНе заставляй его ждать.\\cC2:00\\\\end\\",
        "Канікули треба заслужити.\nА тобі ще старатися й старатися,\nмій хлопче.\\endPage\\\\end\\Містер Ренделл чекає в бібліотеці.\nНе змушуй його чекати.\\cC2:00\\\\end\\",
    ),
    "Wonder what it's about?\nThe pictures are pretty cool.\nSwords...wizards...\\cC2:00\\\\end\\": (
        "Интересно, о чём она?\nКартинки классные.\nМечи... волшебники...\\cC2:00\\\\end\\",
        "Цікаво, про що вона?\nМалюнки класні.\nМечі... чарівники...\\cC2:00\\\\end\\",
    ),
    "Why is it always the vicious ones\nthat pay the worst?\\endPage\\\\end\\250 gil is barely enough to\npay for our time sweeping up\nthe feathers when we're done.\\cC2:00\\\\end\\": (
        "И почему за самых свирепых тварей\nвсегда платят меньше всего?\\endPage\\\\end\\250 гил едва хватит за время,\nпока мы будем сметать перья\nпосле боя.\\cC2:00\\\\end\\",
        "І чому за найлютіших тварюк\nзавжди платять найменше?\\endPage\\\\end\\250 гіл ледве вистачить за час,\nпоки ми замітатимемо пір'я\nпісля бою.\\cC2:00\\\\end\\",
    ),
    "Hop to it then!\\cC2:00\\\\end\\": ("Тогда за дело!\\cC2:00\\\\end\\", "Тоді до діла!\\cC2:00\\\\end\\"),
    "You there!\\cC2:00\\\\end\\": ("Эй, ты!\\cC2:00\\\\end\\", "Гей, ти!\\cC2:00\\\\end\\"),
    "Ack!\nWho are you!? You're\nn-not even human!\\cC2:00\\\\end\\": (
        "Ай!\nКто вы такой?! Вы даже\nн-не человек!\\cC2:00\\\\end\\",
        "Ай!\nХто ви такий?! Ви навіть\nн-не людина!\\cC2:00\\\\end\\",
    ),
    "Swear your oath to the Judge.\nSay you'll join the clan!\\cC2:00\\\\end\\": (
        "Принеси клятву Судье.\nСкажи, что вступаешь в клан!\\cC2:00\\\\end\\",
        "Принеси клятву Судді.\nСкажи, що вступаєш до клану!\\cC2:00\\\\end\\",
    ),
}

# ==============================================================================
# 2. Pre-Substitution Glossaries for EN->RU Re-Translation
# ==============================================================================
EN_GLOSSARY_SUBS = [
    ("\u30fc", " — "),
    ("The Bonga Bugle", "«Вестник Бонги»"),
    ("Bonga Bugle", "Вестник Бонги"),
    ("Carm Mercantile", "Торговый дом Карм"),
    ("The Jylland Free Press", "«Свободная пресса Ютландии»"),
    ("Jylland Free Press", "Свободная пресса Ютландии"),
    ("Wayfarers' Association", "Ассоциация путников"),
    ("Wayfarer's Log", "Дневник путника"),
    ("Clan Tourney", "Турнир кланов"),
    ("Champions' Cup", "Кубок чемпионов"),
    ("Brightmoon Tor", "Пик Ясной Луны"),
    ("The Bisga Greenlands", "Луга Бисги"),
    ("Bisga Greenlands", "Луга Бисги"),
    ("The Aldanna Range", "Хребет Алданна"),
    ("Aldanna Range", "Хребет Алданна"),
    ("The Galerria Deep", "Впадина Галеррия"),
    ("Galerria Deep", "Впадина Галеррия"),
    ("The Rupie Mountains", "Горы Рупи"),
    ("Rupie Mountains", "Горы Рупи"),
    ("The Ruins of Delgantua", "Руины Дельгантуа"),
    ("Ruins of Delgantua", "Руины Дельгантуа"),
    ("The Neslowe Passage", "Проход Неслоу"),
    ("Neslowe Passage", "Проход Неслоу"),
    ("Targ Wood", "Лес Тарг"),
    ("Baptiste Hill", "Холм Баптист"),
    ("Zedlei Forest", "Лес Зедлей"),
    ("Tramdine Fens", "Топи Трамдин"),
    ("Nazan Mines", "Шахты Назан"),
    ("Kthili Sands", "Пески Ктили"),
    ("Sant D'alsa Bluff", "Утёс Сант-Д'Альса"),
    ("Aisenfield", "Айзенфилд"),
    ("Zellea", "Зеллея"),
    ("Jylland", "Ютландия"),
    ("Loar", "Лоар"),
    ("Ordalia", "Ордалия"),
    ("Camoa", "Камоа"),
    ("Graszton", "Грасстон"),
    ("Moorabella", "Мурабелла"),
    ("Fluorgis", "Флуоргис"),
    ("Goug", "Гоуг"),
    ("Galmia", "Галмия"),
    ("Marsa", "Марса"),
    ("Montblanc", "Монблан"),
    ("Montblenc", "Монблан"),
    ("Hurdy", "Харди"),
    ("Adelle", "Адель"),
    ("Illua", "Иллуа"),
    ("Frimelda", "Фримельда"),
    ("Lezaford", "Лезафорд"),
    ("Blackfrost", "Хладочернь"),
    ("Skyfrost", "Небостужа"),
    ("Greenfire", "Зеленопламень"),
    ("Bloodfire", "Кровопламень"),
    ("Rosefire", "Розопламень"),
    ("Coppersun", "Медносолнце"),
    ("Goldsun", "Златосолнце"),
    ("Silversun", "Сребросолнце"),
    ("Ashleaf", "Пеплолист"),
    ("Mistleaf", "Туманолист"),
    ("Emberleaf", "Углелист"),
    ("Plumfrost", "Сливостужа"),
    ("Smash Gauge", "Шкала удара"),
    ("Nu Mou", "Ну Моу"),
    ("Bangaa", "Банга"),
    ("Viera", "Виера"),
    ("Moogles", "Муглы"),
    ("Moogle", "Мугл"),
    ("Humes", "Хьюмы"),
    ("Hume", "Хьюм"),
    ("Seeq", "Сик"),
    ("Gria", "Грия"),
    ("*cough*", "*кхе-кхе*"),
    ("*koff*", "*кхе*"),
    ("*gulp*", "*глоть*"),
    ("kupo", "купо"),
    ("Kupo", "Купо"),
    # ALL-CAPS gameplay keywords that MarianMT leaves untranslated in uppercase
    ("SPELLBLADES", "МАГИ КЛИНКА"),
    ("SPELLBLADE", "МАГ КЛИНКА"),
    ("TINKERS", "МЕХАНИКИ"),
    ("TINKER", "МЕХАНИК"),
    ("RERAISE", "АВТОВОСКРЕШЕНИЕ"),
    ("RERASE", "АВТОВОСКРЕШЕНИЕ"),
    ("ESUNA", "ЭСУНА"),
    ("REFRESH", "ОЧИЩЕНИЕ"),
    ("TOAD", "ЖАБА"),
    ("DOOM", "РОК"),
    ("SHELL", "ПАНЦИРЬ"),
    ("PROTECT", "ЗАЩИТА"),
    ("HASTE", "СПЕШКА"),
    ("SLOW", "МЕДЛИТЕЛЬНОСТЬ"),
    ("STOP", "ОСТАНОВКА"),
    ("REGEN", "РЕГЕН"),
    ("SLEEP", "СОН"),
    ("SILENCE", "НЕМОТА"),
    ("BLIND", "СЛЕПОТА"),
    ("POISON", "ЯД"),
    ("CHARM", "ЧАРЫ"),
    ("CONFUSE", "КОНФУЗ"),
    ("BERSERK", "БЕРСЕРК"),
    ("DISABLE", "БЕССИЛИЕ"),
    ("IMMOBILIZE", "ОБЕЗДВИЖИВАНИЕ"),
    ("ADDLE", "ЗАБВЕНИЕ"),
    ("PETRIFY", "ОКАМЕНЕНИЕ"),
    ("STONE", "ОКАМЕНЕНИЕ"),
    ("ASTRA", "АСТРА"),
    ("REFLECT", "ОТРАЖЕНИЕ"),
    ("QUICKEN", "УСКОРЕНИЕ"),
    ("COVER", "ПРИКРЫТИЕ"),
    ("WANTED", "РАЗЫСКИВАЕТСЯ"),
    ("Wanted:", "Разыскивается:"),
    ("Teamwork-Aptitude", "Команда и Талант"),
    ("Aptitude-Adaptability", "Талант и Адаптация"),
    ("Negotiation-Teamwork", "Переговоры и Команда"),
    ("Adaptability-Negotiation", "Адаптация и Переговоры"),
    ("Teamwork", "Команда"),
    ("Aptitude", "Талант"),
    ("Adaptability", "Адаптация"),
    ("Negotiation", "Переговоры"),
    ("Shadowflare", "Теневая вспышка"),
    ("Blizzard", "Метель"),
    ("Flare", "Вспышка"),
    ("Eligibility:", "Условие:"),
    ("Benefits:", "Награда:"),
]

# Exact menu/dialog choice button translations (inside \cC7:...\endOption\)
OPT_EXACT_RU_UK = {
    "Yes": ("Да", "Так"),
    "No": ("Нет", "Ні"),
    "Back": ("Назад", "Назад"),
    "Cancel": ("Отмена", "Скасувати"),
    "Dispatch": ("Поручить", "Доручити"),
    "Save": ("Сохранить", "Зберегти"),
    "Flee": ("Сбежать", "Втекти"),
    "Skip": ("Пропустить", "Пропустити"),
    "Surrender": ("Сдаться", "Здатися"),
    "Continue": ("Продолжить", "Продовжити"),
    "Quit": ("Выйти", "Вийти"),
    "Confirm": ("Подтвердить", "Підтвердити"),
    "Buy": ("Купить", "Купити"),
    "Sell": ("Продать", "Продати"),
    "Equip": ("Надеть", "Одягнути"),
}

TALENT_RU = {"Negotiation": "Переговоры", "Aptitude": "Талант", "Teamwork": "Команда", "Adaptability": "Адаптация"}
TALENT_UK = {"Negotiation": "Переговори", "Aptitude": "Хист", "Teamwork": "Команда", "Adaptability": "Адаптація"}

CLAN_TALENT_RE = re.compile(
    r"^([+-]\d+)\s+(Negotiation|Aptitude|Teamwork|Adaptability),\s*([+-]\d+)\s+(Negotiation|Aptitude|Teamwork|Adaptability)"
    r"(?:\nQuest Fees\s+([+-]\d+%),\s*Item Prices\s+([+-]\d+%))?(\\cC9:00\\\\end\\)$"
)
ORDINAL_SPACE_RE = re.compile(r"^(\d+)(?:st|nd|rd|th) $")


def bad_latin_words(s: str) -> list:
    clean = TAG_RE.sub(" ", s)
    return [w for w in re.findall(r"[A-Za-z]{2,}", clean) if w not in ROMAN_OR_STAT]


def try_structured_override(en: str):
    """Return (ru_str, uk_str) if `en` matches a deterministic FFTA2 pattern, else None."""
    if en in EXACT_BOTH:
        return EXACT_BOTH[en]
    if "AAAA" in en:
        return (en, en)
    # Hex byte tags like '<5A>'
    if re.fullmatch(r"<[0-9A-Fa-f]{2}>", en):
        return (en, en)
    # Ordinal dates '1st ' .. '31st '
    m_ord = ORDINAL_SPACE_RE.match(en)
    if m_ord:
        n = m_ord.group(1)
        return (f"{n}-е ", f"{n}-е ")
    # Clan Talent bonus descriptions (+18 Negotiation, -8 Aptitude\nQuest Fees -6%, Item Prices -6%)
    m_ct = CLAN_TALENT_RE.match(en)
    if m_ct:
        v1, t1, v2, t2, qf, ip, tail = m_ct.groups()
        ru_s = f"{v1} {TALENT_RU[t1]}, {v2} {TALENT_RU[t2]}"
        uk_s = f"{v1} {TALENT_UK[t1]}, {v2} {TALENT_UK[t2]}"
        if qf and ip:
            ru_s += f"\nВзносы {qf}, цены в лавках {ip}"
            uk_s += f"\nВнески {qf}, ціни в крамницях {ip}"
        return (ru_s + tail, uk_s + tail)
    # Clan Privilege numbered tiers
    m_priv = re.fullmatch(r"(Power↑|Agility↑|Speed↑|Move↑|Luck|Debuff Resistance|Smash Gauge Bonus|Bonus AP|Bonus EXP|Bonus Gil|Bonus CP) (\d)", en)
    if m_priv:
        base, num = m_priv.groups()
        table = {
            "Power↑": ("Сила↑", "Сила↑"),
            "Agility↑": ("Ловкость↑", "Спритність↑"),
            "Speed↑": ("Скорость↑", "Швидкість↑"),
            "Move↑": ("Ход↑", "Хід↑"),
            "Luck": ("Удача", "Удача"),
            "Debuff Resistance": ("Сопр. дебаффам", "Опір дебафам"),
            "Smash Gauge Bonus": ("Бонус шкалы удара", "Бонус шкали удару"),
            "Bonus AP": ("Бонус AP", "Бонус AP"),
            "Bonus EXP": ("Бонус EXP", "Бонус EXP"),
            "Bonus Gil": ("Бонус гил", "Бонус гіл"),
            "Bonus CP": ("Бонус CP", "Бонус CP"),
        }
        r_b, u_b = table[base]
        return (f"{r_b} {num}", f"{u_b} {num}")
    # Empowered <Race>
    m_emp = re.fullmatch(r"Empowered (Humes|Bangaa|Nu Mou|Viera|Moogles|Seeq|Gria)", en)
    if m_emp:
        rc = m_emp.group(1)
        mp = {
            "Humes": ("Усиление хьюмов", "Посилення г'юмів"),
            "Bangaa": ("Усиление банга", "Посилення банга"),
            "Nu Mou": ("Усиление ну моу", "Посилення ну моу"),
            "Viera": ("Усиление виера", "Посилення вієра"),
            "Moogles": ("Усиление муглов", "Посилення муглів"),
            "Seeq": ("Усиление сиков", "Посилення сіків"),
            "Gria": ("Усиление грий", "Посилення грій"),
        }
        return mp[rc]
    # < / > Damage laws
    m_dmg = re.fullmatch(r"([<>]) (\d+) Damage", en)
    if m_dmg:
        op, num = m_dmg.groups()
        return (f"Урон {op} {num}", f"Шкода {op} {num}")
    # Survey No. NNN
    m_srv = re.fullmatch(r"Survey No\. (\d+)", en)
    if m_srv:
        n = m_srv.group(1)
        return (f"Опрос #{n}", f"Опитування #{n}")
    # Bonga Bugle editions
    m_bb1 = re.fullmatch(r"The Bonga Bugle: (\w+) Edition", en)
    if m_bb1 and m_bb1.group(1) in EXACT_BOTH:
        r_m, u_m = EXACT_BOTH[m_bb1.group(1)]
        return (f"Вестник Бонги: {r_m}", f"Вісник Бонги: {u_m}")
    m_bb2 = re.fullmatch(r"Bonga Bugle [ー—-] (\w+)", en)
    if m_bb2 and m_bb2.group(1) in EXACT_BOTH:
        r_m, u_m = EXACT_BOTH[m_bb2.group(1)]
        return (f"Вестник Бонги — {r_m}", f"Вісник Бонги — {u_m}")
    return None


def prepare_en_for_ru_mt(en_seg: str, is_equip_or_ability: bool = False) -> str:
    s = en_seg
    for src, dst in EN_GLOSSARY_SUBS:
        if src in s:
            s = s.replace(src, dst)
    # Disambiguate RPG equipment head nouns so cold MarianMT never outputs "почта", "Робот", "персонал", "полюс"
    if is_equip_or_ability or len(s.split()) <= 4:
        s = re.sub(r"\bMail\b", "Armor", s)
        s = re.sub(r"\bRobe\b", "мантия", s)
        s = re.sub(r"\bStaff\b", "посох", s)
        s = re.sub(r"\bRod\b", "жезл", s)
        s = re.sub(r"\bPole\b", "боевой шест", s)
        s = re.sub(r"\bMace\b", "булава", s)
        s = re.sub(r"\bBow\b", "боевой лук", s)
        s = re.sub(r"\bBill\b", "алебарда", s)
    # Convert remaining ALL-CAPS words (>= 4 letters, not Roman/stat) to Title Case so MarianMT translates them
    def _decap(m):
        w = m.group(0)
        return w if w in ROMAN_OR_STAT else w.capitalize()
    s = re.sub(r"\b[A-Z]{4,}\b", _decap, s)
    return s


def postprocess_ru(en: str, ru_s: str, allow_wrap: bool) -> str:
    # Fix common RPG false friends in Russian
    if "gil" in en.lower():
        ru_s = re.sub(r"\b[Жж]иль\b|\bзол\b", "гил", ru_s)
    if "unit" in en.lower():
        ru_s = re.sub(r"устройств(о|а|у|ом|е)", lambda m: {"о": "боец", "а": "бойца", "у": "бойцу", "ом": "бойцом", "е": "бойце"}[m.group(1)], ru_s)
        ru_s = re.sub(r"единиц\s+измерения", "бойцов", ru_s)
    if "equip" in en.lower():
        ru_s = ru_s.replace("оборудовать", "надеть").replace("оборудовано", "надето").replace("оборудование", "снаряжение").replace("оборудования", "снаряжения")
    if "party" in en.lower():
        ru_s = ru_s.replace("вечеринку", "отряд").replace("вечеринки", "отряда").replace("вечеринка", "отряд")
    ru_s = ru_s.replace("боевой лук", "лук").replace("Боевой лук", "Лук")
    ru_s = ru_s.replace("боевой шест", "шест").replace("Боевой шест", "Шест")
    for a, b in [("Лузо", "Лусо"), ("Люсо", "Лусо"), ("Ивализ", "Ивалис"), ("Бангаа", "Банга"), ("\u30fc", "—"), ("Creбро", "Сребро")]:
        ru_s = ru_s.replace(a, b)
    # Fix any mixed Latin-prefix + Cyrillic word homoglyphs (C->С, P->Р, E->Е, O->О, A->А, B->В, K->К, M->М, T->Т, X->Х)
    _HOMO_RU = str.maketrans("ABCEHKMOPTXaceopxy", "АВСЕНКМОРТХасеорху")
    ru_s = re.sub(r"\b(?=[A-Za-zА-Яа-яЁё]*[A-Za-z])(?=[A-Za-zА-Яа-яЁё]*[А-Яа-яЁё])[A-Za-zА-Яа-яЁё]+\b",
                  lambda m: m.group(0).translate(_HOMO_RU), ru_s)
    # Restore trailing space if original English UI token ends with space
    if en.endswith(" ") and not ru_s.endswith(" ") and "\\" not in en:
        ru_s += " "
    return ru_s


def prepare_ru_for_uk_mt(ru_seg: str, en_full: str) -> str:
    s = ru_seg
    # Pre-replace "квест*" -> "задани*" so opus-mt-ru-uk NEVER hallucinates "шлюб" or "квіст"!
    quest_subs = [
        (r"\bквестов\b", "заданий"), (r"\bКвестов\b", "Заданий"),
        (r"\bквестам\b", "заданиям"), (r"\bквестами\b", "заданиями"),
        (r"\bквестах\b", "заданиях"), (r"\bквесты\b", "задания"), (r"\bКвесты\b", "Задания"),
        (r"\bквеста\b", "задания"), (r"\bКвеста\b", "Задания"),
        (r"\bквесту\b", "заданию"), (r"\bквестом\b", "заданием"), (r"\bквесте\b", "задании"),
        (r"\bквест\b", "задание"), (r"\bКвест\b", "Задание"),
    ]
    for pat, rep in quest_subs:
        s = re.sub(pat, rep, s)
    # Disambiguate Russian "лук" (weapon bow vs onion!) when English has "bow"/"Bow"
    if "bow" in en_full.lower():
        s = re.sub(r"\bлук\b", "стрілецький лук", s)
        s = re.sub(r"\bЛук\b", "Стрілецький лук", s)
    return s


def postprocess_uk(en: str, uk_s: str) -> str:
    # Strip stray UI accelerators '& ' hallucinated from KDE .po training data
    if "&" not in en:
        uk_s = re.sub(r"&\s*", "", uk_s)
    # Fix SentencePiece space-after-apostrophe inside Ukrainian words (Пов' язка -> Пов'язка)
    uk_s = re.sub(r"([БВГҐДЖЗКЛМНПРСТФХЧШЩбвгґджзклмнпрстфхчшщ])['’]\s+([яюєїЯЮЄЇ])", r"\1'\2", uk_s)
    # Fix weapon bow -> onion ("цибуля") mistranslation
    if "bow" in en.lower():
        uk_s = uk_s.replace("стрілецький лук", "лук").replace("Стрілецький лук", "Лук")
        uk_s = uk_s.replace("стрілецька цибуля", "лук").replace("Стрілецька цибуля", "Лук")
        uk_s = re.sub(r"цибул(я|і|ю|ею)", lambda m: {"я": "лук", "і": "лука", "ю": "лук", "ею": "луком"}[m.group(1)], uk_s)
        uk_s = re.sub(r"Цибул(я|і|ю|ею)", lambda m: {"я": "Лук", "і": "Лука", "ю": "Лук", "ею": "Луком"}[m.group(1)], uk_s)
        # Fix feminine adjective endings before "лук" (e.g. "Срібна лук" -> "Срібний лук", "Ельфійська лук" -> "Ельфійський лук")
        uk_s = re.sub(r"\b([А-ЯЄІЇҐа-яєіїґ]+?)ська\s+лук\b", r"\1ський лук", uk_s)
        uk_s = re.sub(r"\b([А-ЯЄІЇҐа-яєіїґ]+?)на\s+лук\b", r"\1ний лук", uk_s)
        uk_s = re.sub(r"\b([А-ЯЄІЇҐа-яєіїґ]+?)ва\s+лук\b", r"\1вий лук", uk_s)
    # Fix quest -> marriage ("шлюб" / "квіст") if any remained
    if "quest" in en.lower():
        uk_s = re.sub(r"\bшлюб(ів|ам|ами|ах|и|у|ом)?\b", "завдання", uk_s)
        uk_s = re.sub(r"\bквіст(ка|ів|и|у|ом)?\b", "завдання", uk_s)
    # Fix gil -> zloty ("250 зл")
    if "gil" in en.lower():
        uk_s = re.sub(r"\b(\d+)\s*зл\.?\b", r"\1 гіл", uk_s)
        uk_s = re.sub(r"\b[Жж]иль\b|\bгіль\b", "гіл", uk_s)
    # Fix RPG domain terms in Ukrainian
    for a, b in [
        ("Лузо", "Лусо"), ("Люсо", "Лусо"), ("Іваліз", "Іваліс"), ("Бангаа", "Банга"),
        ("Зельє", "Зілля"), ("зельє", "зілля"),
        ("булева", "булава"), ("Булева", "Булава"),
        ("до клону", "до клану"), ("у клоні", "у клані"),
        ("член парламенту", "MP"),
        ("Вестник Бонги", "Вісник Бонги"),
        ("\u30fc", "—"), ("❖", "—"),
    ]:
        uk_s = uk_s.replace(a, b)
    uk_s = re.sub(r"\bMPP\b", "MP", uk_s)
    _HOMO_UK = str.maketrans("ABCEHKMOPTXaceopxyiI", "АВСЕНКМОРТХасеорхуіІ")
    uk_s = re.sub(r"\b(?=[A-Za-zА-Яа-яЁёЄєІіЇїҐґ]*[A-Za-z])(?=[A-Za-zА-Яа-яЁёЄєІіЇїҐґ]*[А-Яа-яЁёЄєІіЇїҐґ])[A-Za-zА-Яа-яЁёЄєІіЇїҐґ]+\b",
                  lambda m: m.group(0).translate(_HOMO_UK), uk_s)
    if "party" in en.lower():
        uk_s = uk_s.replace("вечірку", "загін").replace("вечірки", "загону").replace("членами партії", "бійцями загону").replace("партії", "загону")
    if "unit" in en.lower():
        uk_s = uk_s.replace("пристрій", "бійця").replace("пристрою", "бійця").replace("пристроїв", "бійців")
    if "equip" in en.lower():
        uk_s = uk_s.replace("обладнання", "спорядження").replace("обладнано", "одягнуто").replace("обробити цей предмет", "одягнути цей предмет")
    if en.endswith(" ") and not uk_s.endswith(" ") and "\\" not in en:
        uk_s += " "
    return uk_s


def wrap_lines(text: str, limit: int = 35) -> str:
    out_lines = []
    for ln in text.split("\n"):
        if len(ln) <= limit:
            out_lines.append(ln)
            continue
        words = ln.split(" ")
        cur = ""
        for w in words:
            cand = (cur + " " + w) if cur else w
            if len(cand) <= limit or not cur:
                cur = cand
            else:
                out_lines.append(cur)
                cur = w
        if cur:
            out_lines.append(cur)
    return "\n".join(out_lines)


def split_preserving_structure(s: str, keep_first_newline: bool = False):
    """Split string into [('D', tag_or_symbol), ('T', lead_ws, core_text, trail_ws, had_internal_nl)]
       so leading/trailing newlines (like \\n before \\cC7:) and symbols (↑↓←→♪≤≥≠—) are NEVER touched by MT!
       If keep_first_newline is True (quest/notice/rumor cards), Line 1 (the Title) stays separated from Line 2!"""
    if "\n" in s and not s.startswith("\\"):
        first_ln, rest = s.split("\n", 1)
        fl_clean = TAG_RE.sub("", first_ln).strip()
        if keep_first_newline or (0 < len(fl_clean) <= 38 and len(fl_clean.split()) <= 5 and fl_clean[-1] not in ".!?,;\"'"):
            return split_preserving_structure(first_ln, False) + [("D", "\n")] + split_preserving_structure(rest, False)
    parts = []
    pos = 0
    for m in SPLIT_TAG_AND_SYM_RE.finditer(s):
        if m.start() > pos:
            chunk = s[pos:m.start()]
            m_ws = re.match(r"^(\s*)(.*?)(\s*)$", chunk, re.DOTALL)
            lead, core, trail = m_ws.group(1), m_ws.group(2), m_ws.group(3)
            joined = re.sub(r"\s*\n\s*", " ", core)
            parts.append(("T", lead, joined, trail, "\n" in core))
        parts.append(("D", m.group(0)))
        pos = m.end()
    if pos < len(s):
        chunk = s[pos:]
        m_ws = re.match(r"^(\s*)(.*?)(\s*)$", chunk, re.DOTALL)
        lead, core, trail = m_ws.group(1), m_ws.group(2), m_ws.group(3)
        joined = re.sub(r"\s*\n\s*", " ", core)
        parts.append(("T", lead, joined, trail, "\n" in core))
    return parts


def fix_option_buttons(en: str, tr: str, lang: str) -> str:
    """Ensure standard option buttons inside \\cC7:XX\\...\\endOption\\ use clean UI labels (no trailing period or '&')."""
    if "\\endOption\\" not in en or "\\endOption\\" not in tr:
        return tr
    opt_re = re.compile(r"(\\(?:cC7:[0-9A-Fa-f]{2}|endOption)\\)([^\\]+)(?=\\endOption\\)")
    en_opts = [m.group(2) for m in opt_re.finditer(en)]
    idx = [0]

    def _repl(m):
        prefix, cur_lbl = m.group(1), m.group(2)
        i = idx[0]
        idx[0] += 1
        if i < len(en_opts):
            eo = en_opts[i].strip()
            if eo in OPT_EXACT_RU_UK:
                return prefix + (OPT_EXACT_RU_UK[eo][0] if lang == "ru" else OPT_EXACT_RU_UK[eo][1])
            # Strip trailing period if English option had no period
            if not eo.endswith(".") and cur_lbl.endswith("."):
                cur_lbl = cur_lbl[:-1]
        return prefix + cur_lbl.strip()

    return opt_re.sub(_repl, tr)


def needs_ru_retranslate(en: str, r_tr: str, is_equip_ab: bool) -> bool:
    if "\u30fc" in en or "\u30fc" in r_tr or "❖" in r_tr:
        return True
    for sym in ("↑", "↓", "←", "→", "♪", "≤", "≥", "≠"):
        if en.count(sym) != r_tr.count(sym):
            return True
    if TAG_RE.findall(en) != TAG_RE.findall(r_tr):
        return True
    if bad_latin_words(r_tr):
        return True
    low = r_tr.lower()
    if is_equip_ab and any(bad in low for bad in ("почта", "почты", "робот", "персонал", "полюс", "столб", "стержень", " боу", "мака", "бант", "круглый круг", "схема эл")):
        return True
    if "quest" in en.lower() and ("поиск способностей" in low or "плата за квест на переговоры" in low):
        return True
    return False


def needs_uk_retranslate(en: str, r_tr: str, u_tr: str, ru_changed: bool) -> bool:
    if ru_changed:
        return True
    if "\n\\cC7:" in en and "\n\\cC7:" not in u_tr:
        return True
    for sym in ("↑", "↓", "←", "→", "♪", "≤", "≥", "≠"):
        if en.count(sym) != u_tr.count(sym):
            return True
    if TAG_RE.findall(en) != TAG_RE.findall(u_tr):
        return True
    if bad_latin_words(u_tr):
        return True
    low = u_tr.lower()
    if any(g in low for g in ("шлюб", "квіст", "цибул", "булев", "мереживо", "пристрасть", "вечірк", "вакансі", "пристрій", "пристрою", "член парламенту", "до клону", "txt", "medlock")):
        return True
    if ("&" in u_tr and "&" not in en) or ("#" in u_tr and "#" not in en and "№" not in r_tr) or "❖" in u_tr or "\u30fc" in u_tr:
        return True
    if "\\endOption\\" in en and ("Так." in u_tr or "Немає\\endOption\\" in u_tr):
        return True
    return False


def main():
    t0 = time.time()
    ru_map = json.load(open(RU_PATH, encoding="utf-8"))
    uk_map = json.load(open(UK_PATH, encoding="utf-8"))
    print(f"Loaded RU={len(ru_map)}, UK={len(uk_map)}", flush=True)

    # Identify single-line UI strings & equipment/ability strings from JD_message_0.pak
    rom = ndspy.rom.NintendoDSRom.fromFile(ROM_PATH)
    arc = Ffta2Archive(rom.getFileByName("master/pc.idx"), rom.getFileByName("master/pc.bin"))
    jd = unpack_idx_pak(arc.get_file("system/rom/JD_message_rom_0.idx"), arc.get_file("system/rom/JD_message_0.pak"))
    single_line_set = set()
    equip_ab_set = set()
    for sfi, sf in enumerate(jd):
        if not sf or len(sf) < 2:
            continue
        cnt = struct.unpack_from("<H", sf, 0)[0]
        has_lines = any(struct.unpack_from("<H", sf, 2 + i * 10 + 8)[0] != 0 for i in range(cnt))
        for i in range(cnt):
            sl, so, _ = struct.unpack_from("<IIH", sf, 2 + i * 10)
            s = decode_str(sf[so:so + sl])
            if not has_lines:
                single_line_set.add(s)
            if sfi in (3, 11, 24):
                equip_ab_set.add(s)

    titled_card_set = set()
    for idx_n, pak_n in [
        ("system/rom/JH_questtext_rom_0.idx", "system/rom/JH_questtext_0.pak"),
        ("system/rom/JH_uwasatext_rom_0.idx", "system/rom/JH_uwasatext_0.pak"),
        ("system/rom/JH_freepapermes_rom_0.idx", "system/rom/JH_freepapermes_0.pak"),
    ]:
        for sf in unpack_idx_pak(arc.get_file(idx_n), arc.get_file(pak_n)):
            if sf and len(sf) >= 14:
                sl = struct.unpack_from("<I", sf, 4)[0]
                titled_card_set.add(decode_str(sf[14:14 + sl]))

    # Load EN->RU CTranslate2 model
    en_ru_pkg = next(p for p in argostranslate.package.get_installed_packages() if p.from_code == "en" and p.to_code == "ru")
    sp_en = spm.SentencePieceProcessor(model_file=os.path.join(str(en_ru_pkg.package_path), "sentencepiece.model"))
    ct2_en_ru = ctranslate2.Translator(os.path.join(str(en_ru_pkg.package_path), "model"), device="cuda", compute_type="int8")

    # Load RU->UK CTranslate2 model
    hf_uk = snapshot_download("Helsinki-NLP/opus-mt-ru-uk", allow_patterns=["*.spm", "*.json"])
    sp_ru_src = spm.SentencePieceProcessor(model_file=os.path.join(hf_uk, "source.spm"))
    sp_uk_tgt = spm.SentencePieceProcessor(model_file=os.path.join(hf_uk, "target.spm"))
    ct2_ru_uk = ctranslate2.Translator(UK_MODEL_DIR, device="cuda", compute_type="int8")

    # Pass 1: Apply deterministic overrides & collect EN->RU segments needing fresh CUDA translation
    ru_changed_keys = set()
    en_to_retrans = {}
    en_seg_set = set()

    for en in list(ru_map.keys()):
        ov = try_structured_override(en)
        if ov is not None:
            new_r, new_u = ov
            if ru_map.get(en) != new_r:
                ru_map[en] = new_r
            if uk_map.get(en) != new_u:
                uk_map[en] = new_u
            continue

        r_cur = ru_map[en]
        is_eq = en in equip_ab_set
        if needs_ru_retranslate(en, r_cur, is_eq):
            en_norm = en.replace("\u30fc", "—")
            parts = split_preserving_structure(en_norm, keep_first_newline=(en in titled_card_set))
            prepped_parts = []
            for p in parts:
                if p[0] == "D":
                    prepped_parts.append(p)
                else:
                    _, lead, core, trail, had_nl = p
                    prep = prepare_en_for_ru_mt(core, is_eq) if HAS_LAT_RE.search(core) else core
                    prepped_parts.append(("T", lead, prep, trail, had_nl))
                    if HAS_LAT_RE.search(prep):
                        en_seg_set.add(prep)
            en_to_retrans[en] = prepped_parts
        else:
            # Still run light postprocess_ru
            r_fixed = postprocess_ru(en, fix_option_buttons(en, r_cur, "ru"), en not in single_line_set)
            if r_fixed != r_cur:
                ru_map[en] = r_fixed
                ru_changed_keys.add(en)

    print(f"Strings queued for EN->RU re-translation: {len(en_to_retrans)} ({len(en_seg_set)} unique segments)", flush=True)
    if en_seg_set:
        en_segs = sorted(en_seg_set)
        toks = [sp_en.encode(s, out_type=str) for s in en_segs]
        res_list = ct2_en_ru.translate_batch(toks, batch_type="tokens", max_batch_size=3072, beam_size=2, max_decoding_length=160, repetition_penalty=1.15)
        en_seg_map = {}
        for s, res in zip(en_segs, res_list):
            tr = sp_en.decode(res.hypotheses[0]).strip()
            en_seg_map[s] = tr if tr else s

        for en, parts in en_to_retrans.items():
            allow_wrap = (en not in single_line_set) and ("\n" in en)
            out = []
            for p in parts:
                if p[0] == "D":
                    out.append(p[1])
                else:
                    _, lead, prep, trail, had_nl = p
                    r_seg = en_seg_map.get(prep, prep)
                    if allow_wrap and had_nl and len(r_seg) > 35:
                        r_seg = wrap_lines(r_seg, 35)
                    out.append(lead + r_seg + trail)
            new_r = postprocess_ru(en, fix_option_buttons(en, "".join(out), "ru"), allow_wrap)
            if new_r != ru_map[en]:
                ru_map[en] = new_r
                ru_changed_keys.add(en)

    # Pass 2: Queue all broken or updated strings for clean structure-preserving RU->UK CUDA translation
    uk_to_retrans = {}
    ru_seg_set = set()
    for en, r_cur in ru_map.items():
        if try_structured_override(en) is not None:
            continue
        u_cur = uk_map.get(en, en)
        if needs_uk_retranslate(en, r_cur, u_cur, en in ru_changed_keys):
            parts = split_preserving_structure(r_cur, keep_first_newline=(en in titled_card_set))
            prepped_parts = []
            for p in parts:
                if p[0] == "D":
                    prepped_parts.append(p)
                else:
                    _, lead, core, trail, had_nl = p
                    prep = prepare_ru_for_uk_mt(core, en) if HAS_CYR_RE.search(core) else core
                    prepped_parts.append(("T", lead, prep, trail, had_nl))
                    if HAS_CYR_RE.search(prep):
                        ru_seg_set.add(prep)
            uk_to_retrans[en] = prepped_parts
        else:
            uk_map[en] = postprocess_uk(en, fix_option_buttons(en, u_cur, "uk"))

    print(f"Strings queued for RU->UK re-translation: {len(uk_to_retrans)} ({len(ru_seg_set)} unique segments)", flush=True)
    if ru_seg_set:
        ru_segs = sorted(ru_seg_set)
        toks = [sp_ru_src.encode(s, out_type=str) + ["</s>"] for s in ru_segs]
        res_list = ct2_ru_uk.translate_batch(toks, batch_type="tokens", max_batch_size=3072, beam_size=2, max_decoding_length=160, repetition_penalty=1.15)
        ru_seg_map = {}
        for s, res in zip(ru_segs, res_list):
            hyp = [t for t in res.hypotheses[0] if t != "</s>"]
            u = sp_uk_tgt.decode(hyp).strip()
            ru_seg_map[s] = u if u else s

        for en, parts in uk_to_retrans.items():
            allow_wrap = (en not in single_line_set) and ("\n" in en)
            out = []
            for p in parts:
                if p[0] == "D":
                    out.append(p[1])
                else:
                    _, lead, prep, trail, had_nl = p
                    u_seg = ru_seg_map.get(prep, prep)
                    if allow_wrap and had_nl and len(u_seg) > 35:
                        u_seg = wrap_lines(u_seg, 35)
                    out.append(lead + u_seg + trail)
            new_u = postprocess_uk(en, fix_option_buttons(en, "".join(out), "uk"))
            # Safety guarantee: if \n\cC7: was in EN, enforce \n right before \cC7:
            if "\n\\cC7:" in en and "\n\\cC7:" not in new_u:
                new_u = re.sub(r"[ \t]*(\\cC7:[0-9A-Fa-f]{2}\\)", r"\n\1", new_u)
            uk_map[en] = new_u

    # Final global safety sweep on BOTH dictionaries
    for en in list(ru_map.keys()):
        if "AAAA" in en:
            ru_map[en] = en
            uk_map[en] = en
            continue
        if "\n\\cC7:" in en:
            if "\n\\cC7:" not in ru_map[en]:
                ru_map[en] = re.sub(r"[ \t]*(\\cC7:[0-9A-Fa-f]{2}\\)", r"\n\1", ru_map[en])
            if "\n\\cC7:" not in uk_map[en]:
                uk_map[en] = re.sub(r"[ \t]*(\\cC7:[0-9A-Fa-f]{2}\\)", r"\n\1", uk_map[en])
        # Never allow \n in single-line JD_message_0 UI tables!
        if en in single_line_set and "\n" not in en:
            if "\n" in ru_map[en]:
                ru_map[en] = " ".join(ru_map[en].split())
            if "\n" in uk_map[en]:
                uk_map[en] = " ".join(uk_map[en].split())

    with open(RU_PATH, "w", encoding="utf-8") as f:
        json.dump(ru_map, f, ensure_ascii=False, indent=0)
    with open(UK_PATH, "w", encoding="utf-8") as f:
        json.dump(uk_map, f, ensure_ascii=False, indent=0)

    print(f"DONE proofreading RU & UK in {time.time() - t0:.1f}s!", flush=True)


if __name__ == "__main__":
    main()

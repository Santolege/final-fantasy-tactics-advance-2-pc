<p align="center">
  <img src="assets/logo.png" alt="Final Fantasy Tactics Advance 2 PC" width="680">
</p>

<h1 align="center">Final Fantasy Tactics Advance 2 PC</h1>

<p align="center">
  <b>Нативний порт Final Fantasy Tactics A2: Grimoire of the Rift для Windows 11 (x64)</b><br>
  Перемотування часу 100с у стилі PS5 • Повний переклад українською та російською • Чіти Action Replay DS • HD-графіка • Миша та клавіатура
</p>

<p align="center">
  <a href="README.md">English</a> &nbsp;|&nbsp; <a href="README.ru.md">Русский</a> &nbsp;|&nbsp; <b>Українська</b>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Platform-Windows%2011%20x64-0078D6?style=for-the-badge&logo=windows11" alt="Windows 11">
  <img src="https://img.shields.io/badge/Engine-ndsrecomp%20%2B%20Dynarmic%20JIT%20%2B%20SDL3-F2C65C?style=for-the-badge" alt="Engine">
  <img src="https://img.shields.io/badge/Languages-EN%20%7C%20RU%20%7C%20UK-2EA043?style=for-the-badge" alt="Languages">
  <img src="https://img.shields.io/badge/License-GPL--3.0-blue?style=for-the-badge" alt="License">
</p>

---

## Опис

**Final Fantasy Tactics Advance 2 PC** — нативний порт гри *Final Fantasy Tactics A2: Grimoire of the Rift* для **Windows 11 (x64)** на базі [ndsrecomp](https://github.com/RetroPortingToolKit/ndsrecomp) (ARM9/ARM7 AOT + Dynarmic x64 JIT + SDL3 + OpenGL + FreeBIOS).

> **Правова інформація:** Репозиторій та релізи **не містять захищених авторським правом образів ROM, дампів BIOS Nintendo DS або ресурсів Square Enix**. Для запуску потрібен власний легальний дамп US-картриджа (`Final Fantasy Tactics A2 - Grimoire of the Rift (US).nds`, SHA-1: `7ec7646c527be6af87e3c7ab0ed454f952842001`).

---

## Ключові можливості

- **Перемотування часу в стилі PS5 — Кінострічка 100 секунд [`F6` / `Backspace`]**
  - Автоматичне захоплення повних станів консолі в ОЗП зі стисненням `zlib` кожні 0.5 секунди (до 200 кадрів = останні 100 секунд гри) разом із мініатюрами обох екранів.
  - Нижнє меню у вигляді кінострічки з перфорацією, мініатюрами та таймкодами (`-0.5s` … `-100.0s`).
  - Покадровий вибір стрілками `← / →`, `A / D`, колесом миші або кліком/перетягуванням; миттєве продовження гри з будь-якого обраного кадру (`Enter` / подвійний клік).
- **Повний переклад українською та російською мовами [`F7`]**
  - Перекладено **усі 33 198 ігрових рядків** (`JD_message_0`, `ev_msg0`, `JH_questtext_0`, `JH_uwasatext_0`, `JH_freepapermes_0`: сюжетні діалоги, 300+ квестів, меню, предмети, професії, вміння, закони, чутки та оголошення).
  - Перекладено **внутрішньоігрову графіку меню** (`nc.pak`: усі 56 табличок професій, характеристики, екран клану й талантів, аукціон, банери законів і привілеїв).
  - Впроваджено власний піксельний 2bpp кириличний шрифт (`UseMoji_image.bin` + `FontWidthTable.bin`) з повною підтримкою всіх 74 літер української та російської абеток (`А–Я`, `Є`, `І`, `Ї`, `Ґ`, `Ё`) зі збереженням латиниці.
  - Компактні патчі `translations/ffta2_uk.ffpatch` і `translations/ffta2_ru.ffpatch` застосовуються прямо в оперативній пам'яті — оригінальний `.nds` файл на диску не змінюється.
  - Повна локалізація інтерфейсу порту (меню, кінострічка перемотування, чіти, керування, налаштування HD) **Українською**, **Русским** та **English**.
- **Менеджер чітів Action Replay DS [`F5`]**
  - Вбудований рушій опкодів Action Replay DS із 10 перевіреними чітами для US-версії (`A6FE`): нескінченні гіли, 9999 CP, 999 HP/MP для всього клану, таланти клану 99, опанування всіх професій, нескінченні предмети, усе спорядження та лут x99.
  - Підтримка власних кодів Action Replay у `cheats/ffta2_cheats.toml`.
- **HD-графіка та текстури [`F4`]**
  - Режими апскейлінгу в реальному часі: `HD Sharp 2x`, `HD Smooth xBR 2x`, `Retro LCD Grid`, `Native DS 1x`.
  - Підтримка власних HD-PNG у `hd_textures/` (включаючи перемальований HD-логотип `title_logo_hd.png`).
- **Керування мишею та клавіатурою**
  - Повна підтримка кліків і перетягування мишею по нижньому сенсорному екрану, скасування по ПКМ і зручна розкладка клавіатури.
- **Власний HD-логотип та іконка програми**
  - Перемальований логотип `Final Fantasy Tactics Advance 2 PC` (`assets/logo.png`) і багаторозмірна іконка (`assets/ffta2_pc.ico`), вбудована в `.exe` та вікно Windows 11.

---

## Швидкий старт

1. Завантажте останній архів із розділу **[Releases](../../releases)** та розпакуйте в будь-яку папку.
2. Покладіть ваш дамп картриджа `Final Fantasy Tactics A2 - Grimoire of the Rift (US).nds` поруч із `Final Fantasy Tactics Advance 2 PC.exe` (або в папку `rom/`, або в `D:\Games\Emu\NDS\`).
3. Запустіть **`Final Fantasy Tactics Advance 2 PC.exe`** подвійним кліком (дампи BIOS/прошивки Nintendo DS не потрібні).
4. Натисніть **`F7`** для перемикання мови (`English` / `Русский` / `Українська`). Вибір зберігається у `ffta2_lang.cfg` (для застосування нового мовного патча ROM перезапустіть гру).

---

## Керування

| Дія | Клавіатура / Миша |
| :--- | :--- |
| Хрестовина / Курсор | `Стрілки` або `W / A / S / D` |
| **A** (Підтвердити) / **B** (Скасувати) | `Z` / `Enter`  \|  `X` / `ПКМ` |
| **X** (Меню) / **Y** (Статус) | `C` / `I`  \|  `V` / `M` |
| **L** / **R** | `Q` / `E` |
| **Start** / **Select** | `Пробіл` / `Tab` |
| **Сенсорний екран / Стилус** | **ЛКМ і перетягування** по нижньому екрану |
| **Перемотування часу (PS5 Кінострічка 100с)** | **`F6`** (або **`Backspace`**) |
| **Менеджер чітів (Action Replay DS)** | **`F5`** |
| **Перемкнути HD-графіку** | **`F4`** |
| **Змінити мову (EN / RU / UK)** | **`F7`** |
| **Головне меню порту** | **`F10`** (або клік по `F10 MENU`) |
| **Швидке збереження / завантаження** | **`F1`** / **`F2`** |
| **Повний екран** | **`F11`** |

---

## Ліцензія

- Користувацькі модулі порту (`src/`, `tools_*.py`, `assets/`): MIT / GPL-3.0-or-later.
- Підсумковий бінарний файл Windows 11 з компонентами `ndsrecomp` / `melonDS`: **GPL-3.0-or-later** (див. [LICENSE](LICENSE)).

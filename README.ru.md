<p align="center">
  <img src="assets/logo.png" alt="Final Fantasy Tactics Advance 2 PC" width="680">
</p>

<h1 align="center">Final Fantasy Tactics Advance 2 PC</h1>

<p align="center">
  <b>Нативный порт Final Fantasy Tactics A2: Grimoire of the Rift для Windows 11 (x64)</b><br>
  Перемотка времени 100с в стиле PS5 • Полный перевод на русский и украинский • Читы Action Replay DS • HD-графика • Мышь и клавиатура
</p>

<p align="center">
  <a href="README.md">English</a> &nbsp;|&nbsp; <b>Русский</b> &nbsp;|&nbsp; <a href="README.uk.md">Українська</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Platform-Windows%2011%20x64-0078D6?style=for-the-badge&logo=windows11" alt="Windows 11">
  <img src="https://img.shields.io/badge/Engine-ndsrecomp%20%2B%20Dynarmic%20JIT%20%2B%20SDL3-F2C65C?style=for-the-badge" alt="Engine">
  <img src="https://img.shields.io/badge/Languages-EN%20%7C%20RU%20%7C%20UK-2EA043?style=for-the-badge" alt="Languages">
  <img src="https://img.shields.io/badge/License-GPL--3.0-blue?style=for-the-badge" alt="License">
</p>

---

## Описание

**Final Fantasy Tactics Advance 2 PC** — нативный порт игры *Final Fantasy Tactics A2: Grimoire of the Rift* для **Windows 11 (x64)** на базе [ndsrecomp](https://github.com/RetroPortingToolKit/ndsrecomp) (ARM9/ARM7 AOT + Dynarmic x64 JIT + SDL3 + OpenGL + FreeBIOS).

> **Правовая информация:** Репозиторий и релизы **не содержат защищённых авторским правом образов ROM, дампов BIOS Nintendo DS или ресурсов Square Enix**. Для запуска необходим собственный легальный дамп US-картриджа (`Final Fantasy Tactics A2 - Grimoire of the Rift (US).nds`, SHA-1: `7ec7646c527be6af87e3c7ab0ed454f952842001`).

---

## Ключевые возможности

- **Перемотка времени в стиле PS5 — Кинолента 100 секунд [`F6` / `Backspace`]**
  - Автоматический захват полных состояний консоли в ОЗУ со сжатием `zlib` каждые 0.5 секунды (до 200 кадров = последние 100 секунд игры) вместе с миниатюрами обоих экранов.
  - Нижнее меню в виде киноленты с перфорацией, миниатюрами и таймкодами (`-0.5s` … `-100.0s`).
  - Покадровый выбор стрелками `← / →`, `A / D`, колесом мыши или кликом/перетаскиванием; мгновенное продолжение игры с любого выбранного кадра (`Enter` / двойной клик).
- **Полный перевод на русский и украинский языки [`F7`]**
  - Переведены **все 33 198 игровых строк** (`JD_message_0`, `ev_msg0`, `JH_questtext_0`, `JH_uwasatext_0`, `JH_freepapermes_0`: сюжетные диалоги, 300+ квестов, меню, предметы, профессии, умения, законы, слухи и объявления).
  - Переведена **внутриигровая графика меню** (`nc.pak`: все 56 табличек профессий, характеристики, экран клана и талантов, аукцион, баннеры законов и привилегий).
  - Внедрён собственный пиксельный 2bpp кириллический шрифт (`UseMoji_image.bin` + `FontWidthTable.bin`) с полной поддержкой всех 74 букв русского и украинского алфавитов (`А–Я`, `Ё`, `Є`, `І`, `Ї`, `Ґ`) при сохранении латиницы.
  - Компактные патчи `translations/ffta2_ru.ffpatch` и `translations/ffta2_uk.ffpatch` применяются прямо в оперативной памяти — оригинальный `.nds` файл на диске не изменяется.
  - Полная локализация интерфейса порта (меню, кинолента перемотки, читы, управление, настройки HD) на **Русском**, **Українською** и **English**.
- **Менеджер читов Action Replay DS [`F5`]**
  - Встроенный движок опкодов Action Replay DS с 10 проверенными читами для US-версии (`A6FE`): бесконечные гилы, 9999 CP, 999 HP/MP для всего клана, таланты клана 99, освоение всех профессий, бесконечные предметы, всё снаряжение и лут x99.
  - Поддержка пользовательских кодов Action Replay в `cheats/ffta2_cheats.toml`.
- **HD-графика и текстуры [`F4`]**
  - Режимы апскейлинга в реальном времени: `HD Sharp 2x`, `HD Smooth xBR 2x`, `Retro LCD Grid`, `Native DS 1x`.
  - Поддержка пользовательских HD-PNG в `hd_textures/` (включая перерисованный HD-логотип `title_logo_hd.png`).
- **Управление мышью и клавиатурой**
  - Полная поддержка кликов и перетаскивания мышью по нижнему сенсорному экрану, отмена по ПКМ и удобная раскладка клавиатуры.
- **Собственный HD-логотип и иконка приложения**
  - Перерисованный логотип `Final Fantasy Tactics Advance 2 PC` (`assets/logo.png`) и многоразмерная иконка (`assets/ffta2_pc.ico`), встроенная в `.exe` и окно Windows 11.

---

## Быстрый старт

1. Скачайте последний архив из раздела **[Releases](../../releases)** и распакуйте в любую папку.
2. Положите ваш дамп картриджа `Final Fantasy Tactics A2 - Grimoire of the Rift (US).nds` рядом с `Final Fantasy Tactics Advance 2 PC.exe` (или в папку `rom/`, или в `D:\Games\Emu\NDS\`).
3. Запустите **`Final Fantasy Tactics Advance 2 PC.exe`** двойным кликом (дампы BIOS/прошивки Nintendo DS не требуются).
4. Нажмите **`F7`** для переключения языка (`English` / `Русский` / `Українська`). Выбор сохраняется в `ffta2_lang.cfg` (для применения нового языкового патча ROM перезапустите игру).

---

## Управление

| Действие | Клавиатура / Мышь |
| :--- | :--- |
| Крестовина / Курсор | `Стрелки` или `W / A / S / D` |
| **A** (Подтвердить) / **B** (Отмена) | `Z` / `Enter`  \|  `X` / `ПКМ` |
| **X** (Меню) / **Y** (Статус) | `C` / `I`  \|  `V` / `M` |
| **L** / **R** | `Q` / `E` |
| **Start** / **Select** | `Пробел` / `Tab` |
| **Сенсорный экран / Стилус** | **ЛКМ и перетаскивание** по нижнему экрану |
| **Перемотка времени (PS5 Кинолента 100с)** | **`F6`** (или **`Backspace`**) |
| **Менеджер читов (Action Replay DS)** | **`F5`** |
| **Переключить HD-графику** | **`F4`** |
| **Переключить язык (EN / RU / UK)** | **`F7`** |
| **Главное меню порта** | **`F10`** (или клик по `F10 MENU`) |
| **Быстрое сохранение / загрузка** | **`F1`** / **`F2`** |
| **Полный экран** | **`F11`** |

---

## Лицензия

- Пользовательские модули порта (`src/`, `tools_*.py`, `assets/`): MIT / GPL-3.0-or-later.
- Итоговый бинарный файл Windows 11 с компонентами `ndsrecomp` / `melonDS`: **GPL-3.0-or-later** (см. [LICENSE](LICENSE)).

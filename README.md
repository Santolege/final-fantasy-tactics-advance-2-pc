<p align="center">
  <img src="assets/logo.png" alt="Final Fantasy Tactics Advance 2 PC" width="680">
</p>

<h1 align="center">Final Fantasy Tactics Advance 2 PC</h1>

<p align="center">
  <b>Native Windows 11 (x64) Port of Final Fantasy Tactics A2: Grimoire of the Rift</b><br>
  PS5-Style 100s Filmstrip Rewind • Full Russian &amp; Ukrainian Translation • Action Replay DS Cheats • HD Upscaling • Mouse &amp; Keyboard
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Platform-Windows%2011%20x64-0078D6?style=for-the-badge&logo=windows11" alt="Windows 11">
  <img src="https://img.shields.io/badge/Engine-ndsrecomp%20%2B%20Dynarmic%20JIT%20%2B%20SDL3-F2C65C?style=for-the-badge" alt="Engine">
  <img src="https://img.shields.io/badge/Languages-RU%20%7C%20UK%20%7C%20EN-2EA043?style=for-the-badge" alt="Languages">
  <img src="https://img.shields.io/badge/License-GPL--3.0-blue?style=for-the-badge" alt="License">
</p>

---

## Описание / Опис / Overview

**Final Fantasy Tactics Advance 2 PC** — нативный порт игры *Final Fantasy Tactics A2: Grimoire of the Rift* для **Windows 11 (x64)** на базе [ndsrecomp](https://github.com/RetroPortingToolKit/ndsrecomp) (ARM9/ARM7 AOT + Dynarmic x64 JIT + SDL3 + OpenGL + FreeBIOS).

> **Legal Notice:** This repository and its releases contain **no copyrighted Nintendo DS ROMs, BIOS dumps, or Square Enix assets**. You must supply your own legally dumped US cartridge (`Final Fantasy Tactics A2 - Grimoire of the Rift (US).nds`, SHA-1: `7ec7646c527be6af87e3c7ab0ed454f952842001`).

---

## Ключевые возможности / Key Features

- **Перемотка времени в стиле PS5 (Кинолента 100 секунд) [`F6` / `Backspace`]**
  - Автоматический захват полных состояний консоли в ОЗУ со сжатием `zlib` каждые 0.5 секунды (до 200 кадров = последние 100 секунд игры).
  - Нижнее меню в виде киноленты с миниатюрами обоих экранов и таймкодами (`-0.5s` … `-100.0s`).
  - Покадровый выбор стрелками `← / →`, `A / D`, колесом мыши или кликом/перетаскиванием; мгновенное продолжение игры с любого кадра (`Enter` / двойной клик).
- **Полный перевод на русский и украинский языки [`F7`]**
  - Переведены **все 33 198 игровых строк** (`JD_message_0`, `ev_msg0`, `JH_questtext_0`, `JH_uwasatext_0`, `JH_freepapermes_0`: сюжетные диалоги, 300+ квестов, меню, предметы, профессии, умения, законы, слухи и объявления).
  - Переведена **внутриигровая графика меню** (`nc.pak`: все 56 табличек профессий, характеристики, экран клана, таланты, аукцион, баннеры законов и привилегий).
  - Внедрён собственный пиксельный кириллический шрифт (`UseMoji_image.bin` + `FontWidthTable.bin`) с полной поддержкой **русского** (`А–Я`, `Ё`) и **украинского** (`Є`, `І`, `Ї`, `Ґ`) алфавитов.
  - Компактные патчи `translations/ffta2_ru.ffpatch` и `translations/ffta2_uk.ffpatch` применяются прямо в оперативной памяти — оригинальный `.nds` файл на диске не изменяется.
  - Полностью локализованный интерфейс порта (меню, читы, кинолента перемотки, управление) на **Русском**, **Українською** и **English**.
- **Менеджер читов Action Replay DS [`F5`]**
  - Встроенный движок опкодов Action Replay DS с 10 проверенными читами для US-версии (`A6FE`): бесконечные гилы, 9999 CP, 999 HP/MP, таланты клана 99, освоение всех профессий, бесконечные предметы, всё оружие/броня/лут x99.
  - Поддержка пользовательских кодов Action Replay в `cheats/ffta2_cheats.toml`.
- **HD-графика и текстуры [`F4`]**
  - Режимы апскейлинга в реальном времени: `HD Sharp 2x`, `HD Smooth xBR 2x`, `Retro LCD Grid`, `Native DS 1x`.
  - Поддержка пользовательских HD-текстур в `hd_textures/` (включая перерисованный HD-логотип `title_logo_hd.png`).
- **Управление мышью и клавиатурой**
  - Полная поддержка кликов и перетаскивания мышью по нижнему сенсорному экрану + удобная раскладка клавиатуры.
- **Собственный HD-логотип и иконка приложения**
  - Перерисованный логотип `Final Fantasy Tactics Advance 2 PC` (`assets/logo.png`) и многоразмерная иконка (`assets/ffta2_pc.ico`), встроенная в `.exe` и окно Windows 11.

---

## Быстрый старт / Quick Start

1. Скачайте архив из раздела **[Releases](../../releases)** и распакуйте в любую папку.
2. Положите ваш дамп картриджа `Final Fantasy Tactics A2 - Grimoire of the Rift (US).nds` рядом с `Final Fantasy Tactics Advance 2 PC.exe` (или в папку `rom\`, или оставьте в `D:\Games\Emu\NDS\`).
3. Запустите **`Final Fantasy Tactics Advance 2 PC.exe`** двойным кликом.
4. Для смены языка интерфейса и игры нажмите **`F7`** (выбор сохраняется в `ffta2_lang.cfg`; для применения нового языкового патча ROM перезапустите игру).

---

## Управление / Controls

| Действие / Action | Клавиатура / Мышь |
| :--- | :--- |
| Крестовина / D-Pad | `Стрелки` или `W / A / S / D` |
| **A** (Подтвердить) / **B** (Отмена) | `Z` / `Enter`  \|  `X` / `ПКМ` |
| **X** (Меню) / **Y** (Статус) | `C` / `I`  \|  `V` / `M` |
| **L** / **R** | `Q` / `E` |
| **Start** / **Select** | `Пробел` / `Tab` |
| **Сенсорный экран / Стилус** | **ЛКМ и перетаскивание** по нижнему экрану |
| **Перемотка времени (PS5 Кинолента 100с)** | **`F6`** (или **`Backspace`**) |
| **Менеджер читов (Action Replay DS)** | **`F5`** |
| **Переключить HD-графику** | **`F4`** |
| **Переключить язык (RU / UK / EN)** | **`F7`** |
| **Главное меню порта** | **`F10`** (или клик по `F10 MENU`) |
| **Быстрое сохранение / загрузка** | **`F1`** / **`F2`** |
| **Полный экран** | **`F11`** |

---

## Структура проекта / Repository Layout

```text
├── assets/                     # HD logo (logo.png), icon (icon.png, ffta2_pc.ico), Windows RC
├── cheats/                     # Custom Action Replay DS codes (ffta2_cheats.toml)
├── hd_textures/                # HD logo & custom texture replacement folder
├── src/                        # Custom PC port C++20 modules
│   ├── ffta2_pc.cpp            # Master overlay menu, hotkeys, toasts
│   ├── ffta2_rewind.cpp        # PS5-style 100s filmstrip rewind system
│   ├── ffta2_cheats.cpp        # Action Replay DS cheat engine + built-in US cheats
│   ├── ffta2_hd.cpp            # 2x HD upscaling + PNG loader + HD logo
│   ├── ffta2_i18n.cpp          # Multilingual EN/RU/UK UI + embedded Cyrillic font atlas
│   └── ffta2_rom_patch.cpp     # In-memory .ffpatch cartridge translation loader
├── translations/               # ROM-free RU & UK patches (.ffpatch) and glossary
├── tools_*.py                  # Font generator, string translator, graphics localizer, patch builder
└── game.toml                   # ndsrecomp title manifest
```

---

## Лицензия / License

- Custom FFTA2 PC modules (`src/`, `tools_*.py`, `assets/`): MIT / GPL-3.0-or-later.
- Combined Windows runner binary linking `ndsrecomp` / vendored `melonDS` components: **GPL-3.0-or-later**.

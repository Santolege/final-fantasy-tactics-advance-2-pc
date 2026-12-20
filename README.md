<p align="center">
  <img src="assets/logo.png" alt="Final Fantasy Tactics Advance 2 PC" width="680">
</p>

<h1 align="center">Final Fantasy Tactics Advance 2 PC</h1>

<p align="center">
  <b>Native Windows 11 (x64) Port of Final Fantasy Tactics A2: Grimoire of the Rift</b><br>
  PS5-Style 100s Filmstrip Rewind • Full Russian &amp; Ukrainian Translation • Action Replay DS Cheats • HD Upscaling • Mouse &amp; Keyboard
</p>

<p align="center">
  <b>English</b> &nbsp;|&nbsp; <a href="README.ru.md">Русский</a> &nbsp;|&nbsp; <a href="README.uk.md">Українська</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Platform-Windows%2011%20x64-0078D6?style=for-the-badge&logo=windows11" alt="Windows 11">
  <img src="https://img.shields.io/badge/Engine-ndsrecomp%20%2B%20Dynarmic%20JIT%20%2B%20SDL3-F2C65C?style=for-the-badge" alt="Engine">
  <img src="https://img.shields.io/badge/Languages-EN%20%7C%20RU%20%7C%20UK-2EA043?style=for-the-badge" alt="Languages">
  <img src="https://img.shields.io/badge/License-GPL--3.0-blue?style=for-the-badge" alt="License">
</p>

---

## Overview

**Final Fantasy Tactics Advance 2 PC** is a native **Windows 11 (x64)** port of *Final Fantasy Tactics A2: Grimoire of the Rift*, powered by [ndsrecomp](https://github.com/RetroPortingToolKit/ndsrecomp) (ARM9/ARM7 AOT + Dynarmic x64 JIT + SDL3 + OpenGL + FreeBIOS).

> **Legal Notice:** This repository and its releases contain **no copyrighted Nintendo DS ROMs, BIOS dumps, or Square Enix assets**. You must supply your own legally dumped US cartridge (`Final Fantasy Tactics A2 - Grimoire of the Rift (US).nds`, SHA-1: `7ec7646c527be6af87e3c7ab0ed454f952842001`).

---

## Key Features

- **PS5-Style Time Rewind — Last 100 Seconds Filmstrip [`F6` / `Backspace`]**
  - Automatically captures compressed (`zlib`) whole-machine savestates in RAM every 0.5 seconds (up to 200 snapshots = 100 full seconds of gameplay) along with dual-screen thumbnails.
  - Opens a sleek cinema filmstrip along the bottom of the screen with timestamps (`-0.5s` … `-100.0s`).
  - Scrub frame-by-frame using `Left / Right`, `A / D`, Mouse Wheel, or clicking/dragging on the filmstrip, then press `Enter` or double-click to resume instantly from any moment.
- **Full Russian & Ukrainian Localization [`F7`]**
  - Translates **all 33,198 in-game strings** (`JD_message_0`, `ev_msg0`, `JH_questtext_0`, `JH_uwasatext_0`, `JH_freepapermes_0`: story dialogues, 300+ quests, menus, items, jobs, abilities, laws, rumors, and notices) into both Russian and Ukrainian.
  - Localizes **all in-game menu & UI graphics** (`nc.pak` + all 17 US `dst_bin` sprite sheets: title & difficulty screen, name entry & Summer Vacation quiz notebook, all 10 window headers, all 56 job badges, save/load cards, shop & bazaar, pub/quests/rumors/notices & status pills, unit setup, quest results, chronicles/reports, auction UI, and battle status/clear banners).
  - Injects a hand-crafted 1px-stroke 2bpp pixel-art Cyrillic font (`UseMoji_image.bin` + `FontWidthTable.bin`) supporting all 74 Russian and Ukrainian letters (`А–Я`, `Ё`, `Є`, `І`, `Ї`, `Ґ`) with uniform metrics matching FFTA2's native Latin glyphs.
  - Compact in-memory `.ffpatch` files (`translations/ffta2_en.ffpatch`, `ffta2_ru.ffpatch`, `ffta2_uk.ffpatch`) patch the cartridge in RAM and support **instant on-the-fly language switching (`F7`)** without modifying your original `.nds` ROM on disk.
  - Full PC overlay UI localization (Menu, Rewind Filmstrip, Cheats, Controls, HD Settings) in **English**, **Русский**, and **Українська**.
- **Built-in Action Replay DS Cheat Manager [`F5`]**
  - Full Action Replay DS opcode interpreter with 10 verified presets for the US version (`A6FE`): Infinite Gil, 9,999 CP, Max HP/MP (999) for all clan members, Max Clan Talents, Master All Jobs & Abilities, Infinite Item Usage, Max Item Quantity x99, and All Equipment/Loot x99.
  - Supports custom user Action Replay codes via `cheats/ffta2_cheats.toml`.
- **HD Upscaling & Custom Textures [`F4`]**
  - Real-time graphics modes: `HD Sharp 2x`, `HD Smooth xBR 2x`, `Retro LCD Grid`, and `Native DS 1x`.
  - Supports custom HD PNG assets in `hd_textures/` (including the redesigned HD logo `title_logo_hd.png`).
- **Native Mouse & Keyboard Controls**
  - Full left-click & drag stylus/touchscreen support on the bottom screen, right-click cancel, and comfortable PC keyboard bindings.
- **Custom HD Logo & Windows 11 Icon**
  - Redesigned `Final Fantasy Tactics Advance 2 PC` logo (`assets/logo.png`) and multi-resolution Windows icon (`assets/ffta2_pc.ico`) embedded directly into the executable and window.

---

## Quick Start

1. Download the latest archive from **[Releases](../../releases)** and extract it anywhere.
2. Place your legal cartridge dump `Final Fantasy Tactics A2 - Grimoire of the Rift (US).nds` next to `Final Fantasy Tactics Advance 2 PC.exe` (or inside a `rom/` subfolder, or in `D:\Games\Emu\NDS\`).
3. Double-click **`Final Fantasy Tactics Advance 2 PC.exe`** to launch directly into the game (no Nintendo DS BIOS/firmware dumps required).
4. Press **`F7`** (or open the **`Esc` / `F10`** menu) at any time to switch language on the fly (`English` / `Русский` / `Українська`). Your choice is saved to `ffta2_lang.cfg`.

---

## Controls

| Action | Keyboard / Mouse |
| :--- | :--- |
| D-Pad / Move Cursor | `Arrow Keys` or `W / A / S / D` |
| **A** (Confirm) / **B** (Cancel) | `Z` / `Enter`  \|  `X` / `Right-Click` |
| **X** (Menu) / **Y** (Status) | `C` / `I`  \|  `V` / `M` |
| **L** / **R** | `Q` / `E` |
| **Start** / **Select** | `Space` / `Tab` |
| **Touchscreen / Stylus** | **Left-Click & Drag** on the bottom screen |
| **Time Rewind (PS5 100s Filmstrip)** | **`F6`** (or **`Backspace`**) |
| **Cheat Manager (Action Replay DS)** | **`F5`** |
| **Cycle HD Graphics Mode** | **`F4`** |
| **Switch Language Live (EN / RU / UK)** | **`F7`** |
| **PC Port Menu** | **`Esc`** or **`F10`** (or click `MENU` in top-right) |
| **Quick Save / Quick Load / Switch Slot (1–9)** | **`F1`** / **`F2`** / **`F3`** |
| **Toggle Fullscreen** | **`F11`** |

---

## Repository Layout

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

## License

- Custom FFTA2 PC modules (`src/`, `tools_*.py`, `assets/`): MIT / GPL-3.0-or-later.
- Combined Windows runner binary linking `ndsrecomp` / vendored `melonDS` components: **GPL-3.0-or-later** (see [LICENSE](LICENSE)).

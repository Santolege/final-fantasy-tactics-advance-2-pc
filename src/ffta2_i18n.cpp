#include "ffta2_i18n.h"
#include "ffta2_font_data.h"

#include <SDL3/SDL.h>
#include <algorithm>
#include <cstring>
#include <unordered_map>
#include <vector>

namespace ffta2 {

namespace {

Language g_language = Language::Russian; // Default to Russian; switchable EN/RU/UK anytime via F7

const UiStrings kStrings[3] = {
    // English
    {
        "English",
        "Final Fantasy Tactics Advance 2 PC",
        "FINAL FANTASY TACTICS ADVANCE 2 PC v1.6.3 — MENU",
        "Resume Game",
        "Time Rewind (Last 100s Filmstrip)  [F6]",
        "Cheats (Action Replay DS)  [F5]",
        "HD Graphics Mode  [F4]",
        "Language: English  [F7]",
        "Mouse & Keyboard Controls",
        "Toggle Fullscreen  [F11]",
        "Exit Game",
        "Arrows/Mouse: Select   Enter/Click: Confirm   F10/Esc: Close",

        "TIME REWIND  —  LAST 100 SECONDS",
        "Left/Right / Mouse Wheel / Click Frame: Scrub   |   Enter / Double-Click: Resume Here   |   Esc: Cancel",
        "Recording rewind history... Play for 1 second to capture frames.",
        "Resume Here",
        "Cancel",
        "Rewound to selected frame!",

        "CHEAT MANAGER  (ACTION REPLAY DS)",
        "Click or Press Enter to Toggle   |   Edit cheats/ffta2_cheats.toml to add custom AR codes",
        "ON",
        "OFF",
        "Custom codes loaded from cheats/ffta2_cheats.toml",

        "HD Sharp 2x",
        "HD Smooth xBR 2x",
        "Retro LCD Grid",
        "Native DS 1x",

        "MOUSE & KEYBOARD CONTROLS",
        {
            "D-Pad / Move Cursor :  Arrow Keys or W / A / S / D",
            "A (Confirm) / B (Cancel) :  Z / Enter   |   X / Right-Click",
            "X (Menu) / Y (Status) :  C / I   |   V / M",
            "L / R (Rotate / Page) :  Q / E",
            "Start / Select :  Space / Tab",
            "Touch / Stylus :  Left-Click & Drag on Bottom Screen",
            "Time Rewind Filmstrip (100s) :  F6  (or Backspace)",
            "Cheat Manager :  F5   |   HD Graphics Mode :  F4",
            "Switch Language (EN / RU / UK) :  F7",
            "PC Port Menu :  Esc / F10   |   Quick Save / Load / Slot :  F1 / F2 / F3   |   Fullscreen :  F11",
        },

        "Esc/F10: Menu  |  F1/F2/F3: Save/Load/Slot  |  F6: Rewind  |  F5: Cheats  |  F7: EN/RU/UK",
        "Language: English",
        "HD Mode: ",
        "Game text & UI language updated!",
    },
    // Russian
    {
        "Русский",
        "Final Fantasy Tactics Advance 2 PC",
        "FINAL FANTASY TACTICS ADVANCE 2 PC v1.6.3 — МЕНЮ",
        "Продолжить игру",
        "Перемотка времени (Кинолента 100 сек)  [F6]",
        "Читы (Action Replay DS)  [F5]",
        "Режим HD графики  [F4]",
        "Язык: Русский  [F7]",
        "Управление мышью и клавиатурой",
        "Полный экран  [F11]",
        "Выйти из игры",
        "Стрелки/Мышь: Выбор   Enter/Клик: ОК   F10/Esc: Закрыть",

        "ПЕРЕМОТКА ВРЕМЕНИ  —  ПОСЛЕДНИЕ 100 СЕКУНД",
        "Влево/Вправо / Колесо мыши / Клик по кадру: Выбор   |   Enter / Двойной клик: Продолжить   |   Esc: Отмена",
        "Запись истории перемотки... Поиграйте 1 секунду для захвата кадров.",
        "Продолжить отсюда",
        "Отмена",
        "Время перемотано на выбранный кадр!",

        "МЕНЕДЖЕР ЧИТОВ  (ACTION REPLAY DS)",
        "Кликните или нажмите Enter для включения   |   Свои коды: cheats/ffta2_cheats.toml",
        "ВКЛ",
        "ВЫКЛ",
        "Дополнительные коды загружаются из cheats/ffta2_cheats.toml",

        "HD Чёткий 2x",
        "HD Сглаженный xBR 2x",
        "Ретро LCD сетка",
        "Оригинал DS 1x",

        "УПРАВЛЕНИЕ МЫШЬЮ И КЛАВИАТУРОЙ",
        {
            "Крестовина / Курсор :  Стрелки или W / A / S / D",
            "A (Подтвердить) / B (Отмена) :  Z / Enter   |   X / ПКМ",
            "X (Меню) / Y (Статус) :  C / I   |   V / M",
            "L / R (Поворот / Страница) :  Q / E",
            "Start / Select :  Пробел / Tab",
            "Сенсорный экран / Стилус :  ЛКМ и перетаскивание на нижнем экране",
            "Перемотка времени (Кинолента 100с) :  F6  (или Backspace)",
            "Читы :  F5   |   HD текстуры / сглаживание :  F4",
            "Сменить язык (EN / RU / UK) :  F7",
            "Меню порта :  Esc / F10   |   Сохр. / Загр. / Слот :  F1 / F2 / F3   |   Полный экран :  F11",
        },

        "Esc/F10: Меню  |  F1/F2/F3: Сохр/Загр/Слот  |  F6: Перемотка  |  F5: Читы  |  F7: Язык",
        "Язык: Русский",
        "Режим HD: ",
        "Язык игры и интерфейса обновлён!",
    },
    // Ukrainian
    {
        "Українська",
        "Final Fantasy Tactics Advance 2 PC",
        "FINAL FANTASY TACTICS ADVANCE 2 PC v1.6.3 — МЕНЮ",
        "Продовжити гру",
        "Перемотування часу (Кінострічка 100 сек)  [F6]",
        "Чіти (Action Replay DS)  [F5]",
        "Режим HD графіки  [F4]",
        "Мова: Українська  [F7]",
        "Керування мишею та клавіатурою",
        "Повний екран  [F11]",
        "Вийти з гри",
        "Стрілки/Миша: Вибір   Enter/Клік: ОК   F10/Esc: Закрити",

        "ПЕРЕМОТУВАННЯ ЧАСУ  —  ОСТАННІ 100 СЕКУНД",
        "Вліво/Вправо / Колесо миші / Клік по кадру: Вибір   |   Enter / Подвійний клік: Продовжити   |   Esc: Скасувати",
        "Запис історії перемотування... Пограйте 1 секунду для захоплення кадрів.",
        "Продовжити звідси",
        "Скасувати",
        "Час перемотано на обраний кадр!",

        "МЕНЕДЖЕР ЧІТІВ  (ACTION REPLAY DS)",
        "Клікніть або натисніть Enter для увімкнення   |   Свої коди: cheats/ffta2_cheats.toml",
        "УВІМК",
        "ВИМК",
        "Додаткові коди завантажуються з cheats/ffta2_cheats.toml",

        "HD Чіткий 2x",
        "HD Згладжений xBR 2x",
        "Ретро LCD сітка",
        "Оригінал DS 1x",

        "КЕРУВАННЯ МИШЕЮ ТА КЛАВІАТУРОЮ",
        {
            "Хрестовина / Курсор :  Стрілки або W / A / S / D",
            "A (Підтвердити) / B (Скасувати) :  Z / Enter   |   X / ПКМ",
            "X (Меню) / Y (Статус) :  C / I   |   V / M",
            "L / R (Поворот / Сторінка) :  Q / E",
            "Start / Select :  Пробіл / Tab",
            "Сенсорний екран / Стилус :  ЛКМ та перетягування на нижньому екрані",
            "Перемотування часу (Кінострічка 100с) :  F6  (або Backspace)",
            "Чіти :  F5   |   HD текстури / згладжування :  F4",
            "Змінити мову (EN / RU / UK) :  F7",
            "Меню порту :  Esc / F10   |   Збер. / Завант. / Слот :  F1 / F2 / F3   |   Повний екран :  F11",
        },

        "Esc/F10: Меню  |  F1/F2/F3: Збер/Завант/Слот  |  F6: Відкат  |  F5: Чіти  |  F7: Мова",
        "Мова: Українська",
        "Режим HD: ",
        "Мову гри та інтерфейсу оновлено!",
    },
};

struct AtlasGlyph {
    int u, v, w, h;
    int xoff, yoff, adv;
};

SDL_Texture* g_atlas_tex = nullptr;
SDL_Renderer* g_atlas_renderer = nullptr;
std::unordered_map<uint32_t, AtlasGlyph> g_glyph_map;

uint32_t next_utf8(const char*& p) {
    const unsigned char c = static_cast<unsigned char>(*p);
    if (c == 0) return 0;
    if (c < 0x80) { ++p; return c; }
    if ((c & 0xE0) == 0xC0 && p[1]) {
        uint32_t cp = ((c & 0x1Fu) << 6) | (static_cast<unsigned char>(p[1]) & 0x3Fu);
        p += 2;
        return cp;
    }
    if ((c & 0xF0) == 0xE0 && p[1] && p[2]) {
        uint32_t cp = ((c & 0x0Fu) << 12) |
                      ((static_cast<unsigned char>(p[1]) & 0x3Fu) << 6) |
                      (static_cast<unsigned char>(p[2]) & 0x3Fu);
        p += 3;
        return cp;
    }
    if ((c & 0xF8) == 0xF0 && p[1] && p[2] && p[3]) {
        uint32_t cp = ((c & 0x07u) << 18) |
                      ((static_cast<unsigned char>(p[1]) & 0x3Fu) << 12) |
                      ((static_cast<unsigned char>(p[2]) & 0x3Fu) << 6) |
                      (static_cast<unsigned char>(p[3]) & 0x3Fu);
        p += 4;
        return cp;
    }
    ++p;
    return '?';
}

} // namespace

Language get_language() { return g_language; }

void set_language(Language lang) {
    if (static_cast<uint8_t>(lang) < static_cast<uint8_t>(Language::Count)) {
        g_language = lang;
    }
}

Language cycle_language() {
    g_language = static_cast<Language>((static_cast<uint8_t>(g_language) + 1) %
                                       static_cast<uint8_t>(Language::Count));
    return g_language;
}

const UiStrings& tr() { return kStrings[static_cast<uint8_t>(g_language)]; }
const UiStrings& tr(Language lang) { return kStrings[static_cast<uint8_t>(lang)]; }

const char* lang_code(Language lang) {
    switch (lang) {
        case Language::English: return "en";
        case Language::Russian: return "ru";
        case Language::Ukrainian: return "uk";
        default: return "en";
    }
}

void init_font_atlas(SDL_Renderer* renderer) {
    if (!renderer) return;
    if (g_atlas_tex && g_atlas_renderer == renderer) return;
    destroy_font_atlas();

    constexpr int kAtlasW = 512;
    constexpr int kAtlasH = 256;
    std::vector<uint32_t> pixels(kAtlasW * kAtlasH, 0);
    g_glyph_map.clear();

    int cx = 2, cy = 2, row_h = 0;
    for (int i = 0; i < ffta2_font::kGlyphCount; ++i) {
        const auto& g = ffta2_font::kGlyphs[i];
        if (cx + g.w + 2 >= kAtlasW) {
            cx = 2;
            cy += row_h + 2;
            row_h = 0;
        }
        if (cy + g.h + 2 >= kAtlasH) break;
        for (int y = 0; y < g.h; ++y) {
            for (int x = 0; x < g.w; ++x) {
                const uint8_t alpha = ffta2_font::kBitmap[g.offset + y * g.w + x];
                // RGBA8888 / ABGR8888 white with alpha
                pixels[(cy + y) * kAtlasW + (cx + x)] =
                    (static_cast<uint32_t>(alpha) << 24) | 0x00FFFFFFu;
            }
        }
        g_glyph_map[g.cp] = AtlasGlyph{cx, cy, g.w, g.h, g.xoff, g.yoff, g.adv};
        cx += g.w + 2;
        row_h = std::max(row_h, static_cast<int>(g.h));
    }

    g_atlas_tex = SDL_CreateTexture(renderer, SDL_PIXELFORMAT_ABGR8888,
                                    SDL_TEXTUREACCESS_STATIC, kAtlasW, kAtlasH);
    if (g_atlas_tex) {
        SDL_UpdateTexture(g_atlas_tex, nullptr, pixels.data(), kAtlasW * 4);
        SDL_SetTextureBlendMode(g_atlas_tex, SDL_BLENDMODE_BLEND);
        SDL_SetTextureScaleMode(g_atlas_tex, SDL_SCALEMODE_LINEAR);
    }
    g_atlas_renderer = renderer;
}

void destroy_font_atlas() {
    if (g_atlas_tex) {
        SDL_DestroyTexture(g_atlas_tex);
        g_atlas_tex = nullptr;
    }
    g_atlas_renderer = nullptr;
}

int measure_text_px(const char* utf8, float scale) {
    if (!utf8) return 0;
    float w = 0.0f;
    const char* p = utf8;
    while (*p) {
        const uint32_t cp = next_utf8(p);
        auto it = g_glyph_map.find(cp);
        if (it != g_glyph_map.end()) {
            w += it->second.adv * scale;
        } else {
            w += 8.0f * scale;
        }
    }
    return static_cast<int>(w + 0.5f);
}

static void draw_text_pass(SDL_Renderer* renderer, const char* utf8, float x, float y,
                           uint8_t r, uint8_t g, uint8_t b, uint8_t a, float scale) {
    if (!g_atlas_tex || !utf8) return;
    SDL_SetTextureColorMod(g_atlas_tex, r, g, b);
    SDL_SetTextureAlphaMod(g_atlas_tex, a);
    float pen_x = x;
    const char* p = utf8;
    while (*p) {
        const uint32_t cp = next_utf8(p);
        auto it = g_glyph_map.find(cp);
        if (it == g_glyph_map.end()) {
            pen_x += 8.0f * scale;
            continue;
        }
        const AtlasGlyph& gl = it->second;
        if (gl.w > 0 && gl.h > 0) {
            SDL_FRect src{static_cast<float>(gl.u), static_cast<float>(gl.v),
                          static_cast<float>(gl.w), static_cast<float>(gl.h)};
            SDL_FRect dst{pen_x + gl.xoff * scale, y + gl.yoff * scale,
                          gl.w * scale, gl.h * scale};
            SDL_RenderTexture(renderer, g_atlas_tex, &src, &dst);
        }
        pen_x += gl.adv * scale;
    }
}

void draw_text(SDL_Renderer* renderer, const char* utf8, float x, float y,
               uint8_t r, uint8_t g, uint8_t b, uint8_t a, float scale, bool shadow) {
    if (!renderer || !utf8) return;
    init_font_atlas(renderer);
    if (shadow) {
        draw_text_pass(renderer, utf8, x + 1.0f * scale, y + 1.5f * scale,
                       0, 0, 0, static_cast<uint8_t>(a * 0.75f), scale);
    }
    draw_text_pass(renderer, utf8, x, y, r, g, b, a, scale);
}

void draw_text_centered(SDL_Renderer* renderer, const char* utf8, float cx, float y,
                        uint8_t r, uint8_t g, uint8_t b, uint8_t a,
                        float scale, bool shadow) {
    const int w = measure_text_px(utf8, scale);
    draw_text(renderer, utf8, cx - w * 0.5f, y, r, g, b, a, scale, shadow);
}

} // namespace ffta2

#pragma once

#include <cstdint>
#include <string>

struct SDL_Renderer;
struct SDL_Texture;

namespace ffta2 {

enum class Language : uint8_t {
    English = 0,
    Russian = 1,
    Ukrainian = 2,
    Count = 3,
};

struct UiStrings {
    const char* lang_name;
    const char* window_title;
    const char* menu_title;
    const char* menu_resume;
    const char* menu_rewind;
    const char* menu_cheats;
    const char* menu_hd_mode;
    const char* menu_language;
    const char* menu_controls;
    const char* menu_fullscreen;
    const char* menu_quit;
    const char* menu_hint;

    const char* rewind_title;
    const char* rewind_hint;
    const char* rewind_empty;
    const char* rewind_resume_btn;
    const char* rewind_cancel_btn;
    const char* rewind_restored;

    const char* cheats_title;
    const char* cheats_hint;
    const char* cheats_enabled;
    const char* cheats_disabled;
    const char* cheats_custom_hint;

    const char* hd_sharp;
    const char* hd_smooth;
    const char* hd_lcd;
    const char* hd_native;

    const char* controls_title;
    const char* controls_lines[10];

    const char* hud_bar_hint;
    const char* toast_lang_switched;
    const char* toast_hd_switched;
    const char* toast_rom_lang_note;
};

Language get_language();
void set_language(Language lang);
Language cycle_language();
const UiStrings& tr();
const UiStrings& tr(Language lang);
const char* lang_code(Language lang);

// Measure UTF-8 string width in pixels at given scale.
int measure_text_px(const char* utf8, float scale = 1.0f);

// Render UTF-8 text onto an SDL_Renderer using our embedded Cyrillic+Latin font atlas.
void init_font_atlas(SDL_Renderer* renderer);
void destroy_font_atlas();
void draw_text(SDL_Renderer* renderer, const char* utf8, float x, float y,
               uint8_t r, uint8_t g, uint8_t b, uint8_t a = 255,
               float scale = 1.0f, bool shadow = true);
void draw_text_centered(SDL_Renderer* renderer, const char* utf8, float cx, float y,
                        uint8_t r, uint8_t g, uint8_t b, uint8_t a = 255,
                        float scale = 1.0f, bool shadow = true);

} // namespace ffta2

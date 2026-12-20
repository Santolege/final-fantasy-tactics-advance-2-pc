#include "ffta2_pc.h"
#include "ffta2_cheats.h"
#include "ffta2_hd.h"
#include "ffta2_i18n.h"
#include "ffta2_rewind.h"
#include "ffta2_rom_patch.h"

#include <algorithm>
#include <cstdio>

namespace ffta2 {

namespace {

std::string g_base_dir = ".";
OverlayMode g_mode = OverlayMode::None;
int g_menu_sel = 0;
int g_cheat_sel = 0;
int g_cheat_scroll = 0;
std::string g_toast_text;
uint64_t g_toast_until_ms = 0;

constexpr int kMainMenuCount = 8;

void fill_rect(SDL_Renderer* r, float x, float y, float w, float h,
               uint8_t cr, uint8_t cg, uint8_t cb, uint8_t ca) {
    SDL_SetRenderDrawBlendMode(r, SDL_BLENDMODE_BLEND);
    SDL_SetRenderDrawColor(r, cr, cg, cb, ca);
    SDL_FRect rc{x, y, w, h};
    SDL_RenderFillRect(r, &rc);
}

void stroke_rect(SDL_Renderer* r, float x, float y, float w, float h,
                 uint8_t cr, uint8_t cg, uint8_t cb, uint8_t ca, int thick = 1) {
    SDL_SetRenderDrawBlendMode(r, SDL_BLENDMODE_BLEND);
    SDL_SetRenderDrawColor(r, cr, cg, cb, ca);
    for (int i = 0; i < thick; ++i) {
        SDL_FRect rc{x + i, y + i, w - i * 2.0f, h - i * 2.0f};
        SDL_RenderRect(r, &rc);
    }
}

void get_main_menu_rect(int win_w, int win_h, float* px, float* py, float* pw, float* ph) {
    *pw = std::min(560.0f, win_w - 40.0f);
    *ph = std::min(520.0f, win_h - 40.0f);
    *px = (win_w - *pw) * 0.5f;
    *py = (win_h - *ph) * 0.5f;
}

void execute_main_menu_item(int idx, SDL_Renderer* renderer, PcActionResult* res) {
    switch (idx) {
        case 0: // Resume
            g_mode = OverlayMode::None;
            break;
        case 1: // Rewind
            g_mode = OverlayMode::Rewind;
            rewind_manager().open(renderer);
            break;
        case 2: // Cheats
            g_mode = OverlayMode::Cheats;
            g_cheat_sel = 0;
            g_cheat_scroll = 0;
            break;
        case 3: { // HD Mode
            HdMode m = cycle_hd_mode();
            pc_show_toast(std::string(tr().toast_hd_switched) + hd_mode_name(m));
            break;
        }
        case 4: { // Language
            cycle_language();
            const std::string code = lang_code(get_language());
            save_language_code(g_base_dir, code);
            hot_swap_rom_language(g_base_dir, code);
            rewind_manager().reset();
            pc_show_toast(tr().toast_lang_switched);
            if (res) res->request_lang_reload = true;
            break;
        }
        case 5: // Controls
            g_mode = OverlayMode::Controls;
            break;
        case 6: // Fullscreen
            if (res) res->request_toggle_fullscreen = true;
            break;
        case 7: // Quit
            if (res) res->request_quit = true;
            break;
        default:
            break;
    }
}

} // namespace

void pc_init(const std::string& base_dir) {
    g_base_dir = base_dir.empty() ? "." : base_dir;
    cheats_init(g_base_dir + "/cheats/ffta2_cheats.toml");
    rewind_manager().reset();
    g_mode = OverlayMode::None;
    pc_show_toast(tr().hud_bar_hint, 5.0);
}

void pc_shutdown() {
    rewind_manager().reset();
    hd_destroy_textures();
    destroy_font_atlas();
}

void pc_on_window_created(SDL_Window* window, SDL_Renderer* renderer) {
    if (window) {
        SDL_SetWindowTitle(window, tr().window_title);
        apply_window_icon(window, g_base_dir + "/assets/icon.png");
    }
    if (renderer) {
        init_font_atlas(renderer);
        hd_init_textures(renderer, g_base_dir + "/hd_textures");
    }
}

bool pc_overlay_active() { return g_mode != OverlayMode::None; }
bool pc_should_pause_emulation() { return g_mode != OverlayMode::None; }

void pc_show_toast(const std::string& utf8_text, double duration_sec) {
    g_toast_text = utf8_text;
    g_toast_until_ms = SDL_GetTicks() + static_cast<uint64_t>(duration_sec * 1000.0);
}

void pc_on_frame_complete(const uint32_t* top_px, int top_w,
                          const uint32_t* bot_px, int bot_w,
                          double now_sec, uint64_t frame_num) {
    if (g_mode != OverlayMode::None) return;
    cheats_apply_frame();
    rewind_manager().on_gameplay_frame(top_px, top_w, bot_px, bot_w, now_sec, frame_num);
}

PcActionResult pc_handle_event(const SDL_Event& ev, SDL_Renderer* renderer, int win_w, int win_h) {
    PcActionResult res{};

    // Global function hotkeys (work anytime!)
    if (ev.type == SDL_EVENT_KEY_DOWN && !ev.key.repeat) {
        const SDL_Scancode sc = ev.key.scancode;
        if (sc == SDL_SCANCODE_F10 || (sc == SDL_SCANCODE_ESCAPE && g_mode == OverlayMode::None)) {
            if (g_mode == OverlayMode::Rewind) rewind_manager().close();
            g_mode = (g_mode == OverlayMode::None) ? OverlayMode::MainMenu : OverlayMode::None;
            g_menu_sel = 0;
            res.consumed = true;
            return res;
        }
        if (sc == SDL_SCANCODE_F6 || (sc == SDL_SCANCODE_BACKSPACE && g_mode == OverlayMode::None)) {
            if (g_mode == OverlayMode::Rewind) {
                rewind_manager().close();
                g_mode = OverlayMode::None;
            } else {
                g_mode = OverlayMode::Rewind;
                rewind_manager().open(renderer);
            }
            res.consumed = true;
            return res;
        }
        if (sc == SDL_SCANCODE_F5) {
            if (g_mode == OverlayMode::Rewind) rewind_manager().close();
            g_mode = (g_mode == OverlayMode::Cheats) ? OverlayMode::None : OverlayMode::Cheats;
            res.consumed = true;
            return res;
        }
        if (sc == SDL_SCANCODE_F4) {
            HdMode m = cycle_hd_mode();
            pc_show_toast(std::string(tr().toast_hd_switched) + hd_mode_name(m));
            res.consumed = true;
            return res;
        }
        if (sc == SDL_SCANCODE_F7) {
            cycle_language();
            const std::string code = lang_code(get_language());
            save_language_code(g_base_dir, code);
            hot_swap_rom_language(g_base_dir, code);
            rewind_manager().reset();
            pc_show_toast(tr().toast_lang_switched);
            res.consumed = true;
            res.request_lang_reload = true;
            return res;
        }
    }

    if (g_mode == OverlayMode::None) {
        // Check click on subtle top-right [MENU] pill (win_w - 88 .. win_w - 8, 8 .. 30)
        if (ev.type == SDL_EVENT_MOUSE_BUTTON_DOWN && ev.button.button == SDL_BUTTON_LEFT) {
            if (ev.button.x >= win_w - 92.0f && ev.button.x <= win_w - 6.0f &&
                ev.button.y >= 6.0f && ev.button.y <= 30.0f) {
                g_mode = OverlayMode::MainMenu;
                g_menu_sel = 0;
                res.consumed = true;
                return res;
            }
        }
        return res;
    }

    // Rewind filmstrip mode
    if (g_mode == OverlayMode::Rewind) {
        bool restored = false;
        rewind_manager().handle_event(ev, win_w, win_h, &restored);
        if (!rewind_manager().is_open()) {
            g_mode = OverlayMode::None;
        }
        if (restored) {
            res.state_restored = true;
            pc_show_toast(tr().rewind_restored);
        }
        res.consumed = true;
        return res;
    }

    // Main Menu mode
    if (g_mode == OverlayMode::MainMenu) {
        float px, py, pw, ph;
        get_main_menu_rect(win_w, win_h, &px, &py, &pw, &ph);
        const float list_y = py + 150.0f;
        const float row_h = 38.0f;

        if (ev.type == SDL_EVENT_KEY_DOWN) {
            const SDL_Scancode sc = ev.key.scancode;
            if (sc == SDL_SCANCODE_ESCAPE) {
                g_mode = OverlayMode::None;
            } else if (sc == SDL_SCANCODE_UP || sc == SDL_SCANCODE_W) {
                g_menu_sel = (g_menu_sel + kMainMenuCount - 1) % kMainMenuCount;
            } else if (sc == SDL_SCANCODE_DOWN || sc == SDL_SCANCODE_S) {
                g_menu_sel = (g_menu_sel + 1) % kMainMenuCount;
            } else if (sc == SDL_SCANCODE_RETURN || sc == SDL_SCANCODE_KP_ENTER ||
                       sc == SDL_SCANCODE_SPACE || sc == SDL_SCANCODE_Z) {
                execute_main_menu_item(g_menu_sel, renderer, &res);
            }
        } else if (ev.type == SDL_EVENT_MOUSE_MOTION) {
            const float mx = ev.motion.x, my = ev.motion.y;
            if (mx >= px + 24.0f && mx <= px + pw - 24.0f &&
                my >= list_y && my < list_y + kMainMenuCount * row_h) {
                g_menu_sel = std::clamp(static_cast<int>((my - list_y) / row_h), 0, kMainMenuCount - 1);
            }
        } else if (ev.type == SDL_EVENT_MOUSE_BUTTON_DOWN && ev.button.button == SDL_BUTTON_LEFT) {
            const float mx = ev.button.x, my = ev.button.y;
            if (mx >= px + 24.0f && mx <= px + pw - 24.0f &&
                my >= list_y && my < list_y + kMainMenuCount * row_h) {
                const int idx = std::clamp(static_cast<int>((my - list_y) / row_h), 0, kMainMenuCount - 1);
                g_menu_sel = idx;
                execute_main_menu_item(idx, renderer, &res);
            } else if (mx < px || mx > px + pw || my < py || my > py + ph) {
                g_mode = OverlayMode::None;
            }
        } else if (ev.type == SDL_EVENT_MOUSE_BUTTON_DOWN && ev.button.button == SDL_BUTTON_RIGHT) {
            g_mode = OverlayMode::None;
        }
        res.consumed = true;
        return res;
    }

    // Cheats Menu mode
    if (g_mode == OverlayMode::Cheats) {
        auto& list = cheats_list();
        const int count = static_cast<int>(list.size());
        const float pw = std::min(680.0f, win_w - 32.0f);
        const float ph = std::min(540.0f, win_h - 32.0f);
        const float px = (win_w - pw) * 0.5f;
        const float py = (win_h - ph) * 0.5f;
        const float list_y = py + 58.0f;
        const float row_h = 40.0f;
        const int visible = std::max(1, static_cast<int>((ph - 108.0f) / row_h));

        if (ev.type == SDL_EVENT_KEY_DOWN) {
            const SDL_Scancode sc = ev.key.scancode;
            if (sc == SDL_SCANCODE_ESCAPE) {
                g_mode = OverlayMode::MainMenu;
            } else if (count > 0) {
                if (sc == SDL_SCANCODE_UP || sc == SDL_SCANCODE_W) {
                    g_cheat_sel = (g_cheat_sel + count - 1) % count;
                } else if (sc == SDL_SCANCODE_DOWN || sc == SDL_SCANCODE_S) {
                    g_cheat_sel = (g_cheat_sel + 1) % count;
                } else if (sc == SDL_SCANCODE_RETURN || sc == SDL_SCANCODE_SPACE || sc == SDL_SCANCODE_Z) {
                    cheats_toggle(static_cast<size_t>(g_cheat_sel));
                }
                if (g_cheat_sel < g_cheat_scroll) g_cheat_scroll = g_cheat_sel;
                if (g_cheat_sel >= g_cheat_scroll + visible) g_cheat_scroll = g_cheat_sel - visible + 1;
            }
        } else if (ev.type == SDL_EVENT_MOUSE_WHEEL && count > visible) {
            g_cheat_scroll = std::clamp(g_cheat_scroll - static_cast<int>(ev.wheel.y), 0, count - visible);
        } else if (ev.type == SDL_EVENT_MOUSE_BUTTON_DOWN && ev.button.button == SDL_BUTTON_LEFT) {
            const float mx = ev.button.x, my = ev.button.y;
            if (mx >= px + 18.0f && mx <= px + pw - 18.0f &&
                my >= list_y && my < list_y + visible * row_h) {
                const int idx = g_cheat_scroll + static_cast<int>((my - list_y) / row_h);
                if (idx >= 0 && idx < count) {
                    g_cheat_sel = idx;
                    cheats_toggle(static_cast<size_t>(idx));
                }
            } else if (mx < px || mx > px + pw || my < py || my > py + ph) {
                g_mode = OverlayMode::None;
            }
        } else if (ev.type == SDL_EVENT_MOUSE_BUTTON_DOWN && ev.button.button == SDL_BUTTON_RIGHT) {
            g_mode = OverlayMode::MainMenu;
        }
        res.consumed = true;
        return res;
    }

    // Controls Help mode
    if (g_mode == OverlayMode::Controls) {
        if ((ev.type == SDL_EVENT_KEY_DOWN &&
             (ev.key.scancode == SDL_SCANCODE_ESCAPE || ev.key.scancode == SDL_SCANCODE_RETURN ||
              ev.key.scancode == SDL_SCANCODE_SPACE)) ||
            ev.type == SDL_EVENT_MOUSE_BUTTON_DOWN) {
            g_mode = OverlayMode::MainMenu;
        }
        res.consumed = true;
        return res;
    }

    res.consumed = true;
    return res;
}

void pc_render_overlay(SDL_Renderer* renderer, int win_w, int win_h) {
    if (!renderer) return;
    init_font_atlas(renderer);
    hd_init_textures(renderer, g_base_dir + "/hd_textures");

    // Subtle clickable [MENU] pill in top-right during gameplay
    if (g_mode == OverlayMode::None) {
        fill_rect(renderer, win_w - 92.0f, 6.0f, 86.0f, 24.0f, 12, 20, 40, 165);
        stroke_rect(renderer, win_w - 92.0f, 6.0f, 86.0f, 24.0f, 238, 196, 92, 180, 1);
        draw_text_centered(renderer, "F10 MENU", win_w - 49.0f, 10.0f, 245, 220, 140, 225, 0.80f, false);
    }

    if (g_mode == OverlayMode::Rewind) {
        rewind_manager().render(renderer, win_w, win_h);
    } else if (g_mode == OverlayMode::MainMenu) {
        fill_rect(renderer, 0, 0, static_cast<float>(win_w), static_cast<float>(win_h), 4, 8, 18, 190);
        float px, py, pw, ph;
        get_main_menu_rect(win_w, win_h, &px, &py, &pw, &ph);

        fill_rect(renderer, px, py, pw, ph, 14, 22, 44, 246);
        stroke_rect(renderer, px, py, pw, ph, 242, 198, 92, 245, 2);

        // Render our custom HD Logo at the top of the Menu!
        int lw = 0, lh = 0;
        if (SDL_Texture* logo = hd_logo_texture(&lw, &lh)) {
            const float target_h = 122.0f;
            const float target_w = target_h * (static_cast<float>(lw) / std::max(1, lh));
            SDL_FRect dst{px + (pw - target_w) * 0.5f, py + 12.0f, target_w, target_h};
            SDL_RenderTexture(renderer, logo, nullptr, &dst);
        } else {
            draw_text_centered(renderer, tr().menu_title, px + pw * 0.5f, py + 28.0f, 248, 212, 105, 255, 1.15f);
        }

        const std::string hd_label = std::string(tr().menu_hd_mode) + " :  " + hd_mode_name(get_hd_mode());
        const char* items[kMainMenuCount] = {
            tr().menu_resume,
            tr().menu_rewind,
            tr().menu_cheats,
            hd_label.c_str(),
            tr().menu_language,
            tr().menu_controls,
            tr().menu_fullscreen,
            tr().menu_quit,
        };

        const float list_y = py + 150.0f;
        const float row_h = 38.0f;
        for (int i = 0; i < kMainMenuCount; ++i) {
            const float ry = list_y + i * row_h;
            const bool sel = (i == g_menu_sel);
            if (sel) {
                fill_rect(renderer, px + 24.0f, ry, pw - 48.0f, row_h - 4.0f, 34, 68, 128, 235);
                stroke_rect(renderer, px + 24.0f, ry, pw - 48.0f, row_h - 4.0f, 245, 205, 98, 240, 1);
            } else {
                fill_rect(renderer, px + 24.0f, ry, pw - 48.0f, row_h - 4.0f, 20, 30, 56, 170);
            }
            draw_text(renderer, items[i], px + 40.0f, ry + 8.0f,
                      sel ? 255 : 218, sel ? 242 : 228, sel ? 185 : 242, 255, 0.96f);
        }

        draw_text_centered(renderer, tr().menu_hint, px + pw * 0.5f, py + ph - 26.0f, 168, 192, 222, 235, 0.80f, false);
    } else if (g_mode == OverlayMode::Cheats) {
        fill_rect(renderer, 0, 0, static_cast<float>(win_w), static_cast<float>(win_h), 4, 8, 18, 195);
        const float pw = std::min(680.0f, win_w - 32.0f);
        const float ph = std::min(540.0f, win_h - 32.0f);
        const float px = (win_w - pw) * 0.5f;
        const float py = (win_h - ph) * 0.5f;

        fill_rect(renderer, px, py, pw, ph, 14, 22, 44, 248);
        stroke_rect(renderer, px, py, pw, ph, 242, 198, 92, 245, 2);
        draw_text_centered(renderer, tr().cheats_title, px + pw * 0.5f, py + 16.0f, 248, 212, 105, 255, 1.1f);

        auto& list = cheats_list();
        const int count = static_cast<int>(list.size());
        const float list_y = py + 58.0f;
        const float row_h = 40.0f;
        const int visible = std::max(1, static_cast<int>((ph - 108.0f) / row_h));

        for (int row = 0; row < visible && (g_cheat_scroll + row) < count; ++row) {
            const int idx = g_cheat_scroll + row;
            const auto& c = list[idx];
            const float ry = list_y + row * row_h;
            const bool sel = (idx == g_cheat_sel);

            fill_rect(renderer, px + 18.0f, ry, pw - 36.0f, row_h - 4.0f,
                      sel ? 32 : 20, sel ? 62 : 30, sel ? 114 : 56, sel ? 235 : 180);
            if (sel) stroke_rect(renderer, px + 18.0f, ry, pw - 36.0f, row_h - 4.0f, 245, 205, 98, 235, 1);

            draw_text(renderer, cheat_display_name(c).c_str(), px + 30.0f, ry + 4.0f, 240, 245, 255, 255, 0.90f);
            draw_text(renderer, cheat_display_note(c).c_str(), px + 30.0f, ry + 20.0f, 160, 185, 215, 220, 0.72f, false);

            // ON / OFF badge
            const float bx = px + pw - 92.0f;
            fill_rect(renderer, bx, ry + 6.0f, 64.0f, 24.0f,
                      c.enabled ? 36 : 70, c.enabled ? 148 : 42, c.enabled ? 84 : 52, 240);
            draw_text_centered(renderer, c.enabled ? tr().cheats_enabled : tr().cheats_disabled,
                               bx + 32.0f, ry + 10.0f, 255, 255, 255, 255, 0.82f, false);
        }

        draw_text_centered(renderer, tr().cheats_hint, px + pw * 0.5f, py + ph - 28.0f, 175, 198, 228, 235, 0.78f, false);
    } else if (g_mode == OverlayMode::Controls) {
        fill_rect(renderer, 0, 0, static_cast<float>(win_w), static_cast<float>(win_h), 4, 8, 18, 195);
        const float pw = std::min(640.0f, win_w - 32.0f);
        const float ph = std::min(420.0f, win_h - 32.0f);
        const float px = (win_w - pw) * 0.5f;
        const float py = (win_h - ph) * 0.5f;

        fill_rect(renderer, px, py, pw, ph, 14, 22, 44, 248);
        stroke_rect(renderer, px, py, pw, ph, 242, 198, 92, 245, 2);
        draw_text_centered(renderer, tr().controls_title, px + pw * 0.5f, py + 18.0f, 248, 212, 105, 255, 1.12f);

        for (int i = 0; i < 10; ++i) {
            draw_text(renderer, tr().controls_lines[i], px + 28.0f, py + 64.0f + i * 31.0f,
                      232, 240, 252, 255, 0.90f);
        }
    }

    // Toast notification banner (top center)
    if (!g_toast_text.empty() && SDL_GetTicks() < g_toast_until_ms) {
        const int tw = measure_text_px(g_toast_text.c_str(), 0.90f) + 32;
        const float bx = (win_w - tw) * 0.5f;
        fill_rect(renderer, bx, 10.0f, static_cast<float>(tw), 30.0f, 12, 22, 46, 232);
        stroke_rect(renderer, bx, 10.0f, static_cast<float>(tw), 30.0f, 245, 205, 98, 235, 1);
        draw_text_centered(renderer, g_toast_text.c_str(), win_w * 0.5f, 16.0f, 255, 244, 200, 255, 0.90f);
    }
}

} // namespace ffta2

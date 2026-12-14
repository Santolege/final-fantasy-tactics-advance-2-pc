#pragma once

#include <SDL3/SDL.h>
#include <cstdint>
#include <string>

namespace ffta2 {

enum class OverlayMode : uint8_t {
    None = 0,
    MainMenu = 1,
    Rewind = 2,
    Cheats = 3,
    Controls = 4,
};

struct PcActionResult {
    bool consumed = false;
    bool state_restored = false;
    bool request_quit = false;
    bool request_toggle_fullscreen = false;
    bool request_lang_reload = false;
};

void pc_init(const std::string& base_dir);
void pc_shutdown();
void pc_on_window_created(SDL_Window* window, SDL_Renderer* renderer);

bool pc_overlay_active();
bool pc_should_pause_emulation();

// Called once per emulated DS frame (applies cheats & captures rewind snapshots every 0.5s).
void pc_on_frame_complete(const uint32_t* top_px, int top_w,
                          const uint32_t* bot_px, int bot_w,
                          double now_sec, uint64_t frame_num);

// Handle SDL events before passing them to the DS input layer.
PcActionResult pc_handle_event(const SDL_Event& ev, SDL_Renderer* renderer, int win_w, int win_h);

// Render active overlay (Main Menu, PS5 Rewind Filmstrip, Cheats, Controls) and toast banners.
void pc_render_overlay(SDL_Renderer* renderer, int win_w, int win_h);

void pc_show_toast(const std::string& utf8_text, double duration_sec = 2.6);

} // namespace ffta2

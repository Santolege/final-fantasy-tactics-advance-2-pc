#pragma once

#include <SDL3/SDL.h>
#include <cstdint>
#include <string>
#include <vector>

namespace ffta2 {

enum class HdMode : uint8_t {
    Sharp2x = 0,
    SmoothXbr2x = 1,
    LcdGrid = 2,
    Native = 3,
    Count = 4,
};

struct RgbaImage {
    int width = 0;
    int height = 0;
    std::vector<uint8_t> pixels; // RGBA8888
};

// Minimal PNG decoder using zlib (supports 8-bit RGB and RGBA PNGs).
bool load_png_rgba(const std::string& path, RgbaImage* out);

// Load assets/icon.png and apply it to an SDL_Window.
void apply_window_icon(SDL_Window* window, const std::string& icon_png_path);

HdMode get_hd_mode();
void set_hd_mode(HdMode mode);
HdMode cycle_hd_mode();
const char* hd_mode_name(HdMode mode);

// Upscale a 256x192 (or wide) XRGB8888 DS framebuffer into an HD 2x RGBA buffer.
// Returns the upscaled width & height via out_w/out_h.
void upscale_frame(const uint32_t* src, int src_w, int src_h,
                   std::vector<uint32_t>& dst, int* out_w, int* out_h);

// Load custom HD logo texture (hd_textures/title_logo_hd.png) for title screen & menu header.
void hd_init_textures(SDL_Renderer* renderer, const std::string& hd_dir);
void hd_destroy_textures();
SDL_Texture* hd_logo_texture(int* w_out = nullptr, int* h_out = nullptr);

// Detect if the current top screen is likely the FFTA2 Title Screen (bright/parchment sky + logo)
// and optionally composite our redesigned HD PC logo cleanly!
void hd_maybe_render_title_logo(SDL_Renderer* renderer, const SDL_FRect& top_rect,
                                const uint32_t* top_pixels, int top_w);

} // namespace ffta2

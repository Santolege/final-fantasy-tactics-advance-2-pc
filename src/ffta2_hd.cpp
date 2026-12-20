#include "ffta2_hd.h"
#include "ffta2_i18n.h"

#include <zlib.h>
#include <algorithm>
#include <cmath>
#include <cstring>
#include <fstream>

namespace ffta2 {

namespace {

HdMode g_hd_mode = HdMode::Sharp2x;
SDL_Texture* g_logo_tex = nullptr;
SDL_Renderer* g_logo_renderer = nullptr;
int g_logo_w = 0;
int g_logo_h = 0;

uint32_t read_be32(const uint8_t* p) {
    return (static_cast<uint32_t>(p[0]) << 24) |
           (static_cast<uint32_t>(p[1]) << 16) |
           (static_cast<uint32_t>(p[2]) << 8) |
           static_cast<uint32_t>(p[3]);
}

uint8_t paeth(uint8_t a, uint8_t b, uint8_t c) {
    int p = static_cast<int>(a) + static_cast<int>(b) - static_cast<int>(c);
    int pa = std::abs(p - static_cast<int>(a));
    int pb = std::abs(p - static_cast<int>(b));
    int pc = std::abs(p - static_cast<int>(c));
    if (pa <= pb && pa <= pc) return a;
    if (pb <= pc) return b;
    return c;
}

inline uint32_t blend_rgb(uint32_t a, uint32_t b) {
    return (((a & 0xFEFEFEu) + (b & 0xFEFEFEu)) >> 1) | 0xFF000000u;
}

inline uint32_t blend3_1(uint32_t a, uint32_t b) {
    const uint32_t rb = (((a & 0xFF00FFu) * 3u + (b & 0xFF00FFu)) >> 2) & 0xFF00FFu;
    const uint32_t g = (((a & 0x00FF00u) * 3u + (b & 0x00FF00u)) >> 2) & 0x00FF00u;
    return rb | g | 0xFF000000u;
}

inline int color_diff(uint32_t a, uint32_t b) {
    const int dr = std::abs(static_cast<int>((a >> 16) & 0xFF) - static_cast<int>((b >> 16) & 0xFF));
    const int dg = std::abs(static_cast<int>((a >> 8) & 0xFF) - static_cast<int>((b >> 8) & 0xFF));
    const int db = std::abs(static_cast<int>(a & 0xFF) - static_cast<int>(b & 0xFF));
    return dr + dg + db;
}

} // namespace

bool load_png_rgba(const std::string& path, RgbaImage* out) {
    if (!out) return false;
    std::ifstream f(path, std::ios::binary | std::ios::ate);
    if (!f.is_open()) return false;
    const auto sz = f.tellg();
    if (sz < 33) return false;
    std::vector<uint8_t> data(static_cast<size_t>(sz));
    f.seekg(0);
    f.read(reinterpret_cast<char*>(data.data()), sz);

    static const uint8_t kSig[8] = {137, 80, 78, 71, 13, 10, 26, 10};
    if (std::memcmp(data.data(), kSig, 8) != 0) return false;

    int width = 0, height = 0;
    uint8_t bit_depth = 0, color_type = 0;
    std::vector<uint8_t> idat;

    size_t pos = 8;
    while (pos + 12 <= data.size()) {
        const uint32_t len = read_be32(data.data() + pos);
        const uint8_t* type = data.data() + pos + 4;
        const uint8_t* chunk = data.data() + pos + 8;
        if (pos + 12 + len > data.size()) break;

        if (std::memcmp(type, "IHDR", 4) == 0 && len >= 13) {
            width = static_cast<int>(read_be32(chunk));
            height = static_cast<int>(read_be32(chunk + 4));
            bit_depth = chunk[8];
            color_type = chunk[9];
        } else if (std::memcmp(type, "IDAT", 4) == 0) {
            idat.insert(idat.end(), chunk, chunk + len);
        } else if (std::memcmp(type, "IEND", 4) == 0) {
            break;
        }
        pos += 12 + len;
    }

    if (width <= 0 || height <= 0 || bit_depth != 8 || (color_type != 2 && color_type != 6)) {
        return false;
    }
    const int bpp = (color_type == 6) ? 4 : 3;
    const size_t stride = static_cast<size_t>(width) * static_cast<size_t>(bpp);
    const size_t raw_size = static_cast<size_t>(height) * (stride + 1);

    std::vector<uint8_t> raw(raw_size);
    uLongf dest_len = static_cast<uLongf>(raw_size);
    if (uncompress(raw.data(), &dest_len, idat.data(), static_cast<uLong>(idat.size())) != Z_OK) {
        return false;
    }

    std::vector<uint8_t> recon(static_cast<size_t>(height) * stride);
    for (int y = 0; y < height; ++y) {
        const uint8_t* src_row = raw.data() + static_cast<size_t>(y) * (stride + 1);
        const uint8_t filter = src_row[0];
        const uint8_t* in = src_row + 1;
        uint8_t* dst_row = recon.data() + static_cast<size_t>(y) * stride;
        const uint8_t* prev_row = (y > 0) ? (recon.data() + static_cast<size_t>(y - 1) * stride) : nullptr;

        for (size_t i = 0; i < stride; ++i) {
            const uint8_t a = (i >= static_cast<size_t>(bpp)) ? dst_row[i - bpp] : 0;
            const uint8_t b = prev_row ? prev_row[i] : 0;
            const uint8_t c = (prev_row && i >= static_cast<size_t>(bpp)) ? prev_row[i - bpp] : 0;
            uint8_t v = in[i];
            switch (filter) {
                case 0: break;
                case 1: v = static_cast<uint8_t>(v + a); break;
                case 2: v = static_cast<uint8_t>(v + b); break;
                case 3: v = static_cast<uint8_t>(v + ((static_cast<int>(a) + static_cast<int>(b)) >> 1)); break;
                case 4: v = static_cast<uint8_t>(v + paeth(a, b, c)); break;
                default: return false;
            }
            dst_row[i] = v;
        }
    }

    out->width = width;
    out->height = height;
    out->pixels.resize(static_cast<size_t>(width) * static_cast<size_t>(height) * 4);
    for (int y = 0; y < height; ++y) {
        for (int x = 0; x < width; ++x) {
            const size_t si = static_cast<size_t>(y) * stride + static_cast<size_t>(x) * bpp;
            const size_t di = (static_cast<size_t>(y) * width + x) * 4;
            out->pixels[di + 0] = recon[si + 0];
            out->pixels[di + 1] = recon[si + 1];
            out->pixels[di + 2] = recon[si + 2];
            out->pixels[di + 3] = (bpp == 4) ? recon[si + 3] : 255;
        }
    }
    return true;
}

void apply_window_icon(SDL_Window* window, const std::string& icon_png_path) {
    if (!window) return;
    RgbaImage img;
    if (!load_png_rgba(icon_png_path, &img)) return;
    SDL_Surface* surf = SDL_CreateSurfaceFrom(
        img.width, img.height, SDL_PIXELFORMAT_ABGR8888,
        img.pixels.data(), img.width * 4);
    if (surf) {
        SDL_SetWindowIcon(window, surf);
        SDL_DestroySurface(surf);
    }
}

HdMode get_hd_mode() { return g_hd_mode; }
void set_hd_mode(HdMode mode) {
    if (static_cast<uint8_t>(mode) < static_cast<uint8_t>(HdMode::Count)) {
        g_hd_mode = mode;
    }
}
HdMode cycle_hd_mode() {
    g_hd_mode = static_cast<HdMode>((static_cast<uint8_t>(g_hd_mode) + 1) %
                                    static_cast<uint8_t>(HdMode::Count));
    return g_hd_mode;
}

const char* hd_mode_name(HdMode mode) {
    switch (mode) {
        case HdMode::Sharp2x: return tr().hd_sharp;
        case HdMode::SmoothXbr2x: return tr().hd_smooth;
        case HdMode::LcdGrid: return tr().hd_lcd;
        case HdMode::Native: return tr().hd_native;
        default: return tr().hd_sharp;
    }
}

void upscale_frame(const uint32_t* src, int src_w, int src_h,
                   std::vector<uint32_t>& dst, int* out_w, int* out_h) {
    if (!src || src_w <= 0 || src_h <= 0) {
        if (out_w) *out_w = 0;
        if (out_h) *out_h = 0;
        return;
    }
    if (g_hd_mode == HdMode::Native) {
        const size_t n = static_cast<size_t>(src_w) * static_cast<size_t>(src_h);
        dst.resize(n);
        std::memcpy(dst.data(), src, n * sizeof(uint32_t));
        if (out_w) *out_w = src_w;
        if (out_h) *out_h = src_h;
        return;
    }

    const int dw = src_w * 2;
    const int dh = src_h * 2;
    dst.resize(static_cast<size_t>(dw) * static_cast<size_t>(dh));
    if (out_w) *out_w = dw;
    if (out_h) *out_h = dh;

    if (g_hd_mode == HdMode::LcdGrid) {
        for (int y = 0; y < src_h; ++y) {
            const uint32_t* srow = src + y * src_w;
            uint32_t* d0 = dst.data() + (y * 2) * dw;
            uint32_t* d1 = dst.data() + (y * 2 + 1) * dw;
            for (int x = 0; x < src_w; ++x) {
                const uint32_t c = srow[x] | 0xFF000000u;
                const uint32_t dim = (((c >> 1) & 0x7F7F7Fu) + ((c >> 2) & 0x3F3F3Fu)) | 0xFF000000u;
                d0[x * 2] = c;
                d0[x * 2 + 1] = blend3_1(c, dim);
                d1[x * 2] = blend3_1(c, dim);
                d1[x * 2 + 1] = dim;
            }
        }
        return;
    }

    const bool smooth = (g_hd_mode == HdMode::SmoothXbr2x);
    const int thresh = smooth ? 48 : 28;

    for (int y = 0; y < src_h; ++y) {
        const int ym = std::max(0, y - 1);
        const int yp = std::min(src_h - 1, y + 1);
        const uint32_t* row_m = src + ym * src_w;
        const uint32_t* row_c = src + y * src_w;
        const uint32_t* row_p = src + yp * src_w;
        uint32_t* d0 = dst.data() + (y * 2) * dw;
        uint32_t* d1 = dst.data() + (y * 2 + 1) * dw;

        for (int x = 0; x < src_w; ++x) {
            const int xm = std::max(0, x - 1);
            const int xp = std::min(src_w - 1, x + 1);

            const uint32_t E = row_c[x] | 0xFF000000u;
            const uint32_t B = row_m[x] | 0xFF000000u;
            const uint32_t H = row_p[x] | 0xFF000000u;
            const uint32_t D = row_c[xm] | 0xFF000000u;
            const uint32_t F = row_c[xp] | 0xFF000000u;

            uint32_t e0 = E, e1 = E, e2 = E, e3 = E;
            if (color_diff(B, H) > thresh && color_diff(D, F) > thresh) {
                if (color_diff(D, B) <= thresh) e0 = smooth ? blend_rgb(D, B) : blend3_1(D, E);
                if (color_diff(B, F) <= thresh) e1 = smooth ? blend_rgb(B, F) : blend3_1(F, E);
                if (color_diff(D, H) <= thresh) e2 = smooth ? blend_rgb(D, H) : blend3_1(D, E);
                if (color_diff(H, F) <= thresh) e3 = smooth ? blend_rgb(H, F) : blend3_1(F, E);
            }
            d0[x * 2] = e0;
            d0[x * 2 + 1] = e1;
            d1[x * 2] = e2;
            d1[x * 2 + 1] = e3;
        }
    }
}

void hd_init_textures(SDL_Renderer* renderer, const std::string& hd_dir) {
    if (!renderer) return;
    if (g_logo_tex && g_logo_renderer == renderer) return;
    hd_destroy_textures();

    std::string path = hd_dir + "/title_logo_hd.png";
    RgbaImage img;
    if (!load_png_rgba(path, &img)) {
        // Fallback to assets/logo.png
        if (!load_png_rgba("assets/logo.png", &img)) return;
    }

    g_logo_tex = SDL_CreateTexture(renderer, SDL_PIXELFORMAT_ABGR8888,
                                   SDL_TEXTUREACCESS_STATIC, img.width, img.height);
    if (g_logo_tex) {
        SDL_UpdateTexture(g_logo_tex, nullptr, img.pixels.data(), img.width * 4);
        SDL_SetTextureBlendMode(g_logo_tex, SDL_BLENDMODE_BLEND);
        SDL_SetTextureScaleMode(g_logo_tex, SDL_SCALEMODE_LINEAR);
        g_logo_w = img.width;
        g_logo_h = img.height;
        g_logo_renderer = renderer;
    }
}

void hd_destroy_textures() {
    if (g_logo_tex) {
        SDL_DestroyTexture(g_logo_tex);
        g_logo_tex = nullptr;
    }
    g_logo_renderer = nullptr;
    g_logo_w = 0;
    g_logo_h = 0;
}

SDL_Texture* hd_logo_texture(int* w_out, int* h_out) {
    if (w_out) *w_out = g_logo_w;
    if (h_out) *h_out = g_logo_h;
    return g_logo_tex;
}

void hd_maybe_render_title_logo(SDL_Renderer* renderer,
                                const SDL_FRect& top_rect,
                                const SDL_FRect& bot_rect,
                                const uint32_t* top_pixels, int top_w,
                                const uint32_t* bot_pixels, int bot_w) {
    if (!renderer || !g_logo_tex || !top_pixels || !bot_pixels) return;
    if (top_w < 256 || bot_w < 256) return;

    auto px_rgb = [](const uint32_t* buf, int stride, int x256, int y192, int& r, int& g, int& b) {
        const int x = std::clamp((x256 * stride) / 256, 0, stride - 1);
        const int y = std::clamp(y192, 0, 191);
        const uint32_t c = buf[y * stride + x];
        r = static_cast<int>((c >> 16) & 0xFF);
        g = static_cast<int>((c >> 8) & 0xFF);
        b = static_cast<int>(c & 0xFF);
    };

    // 1. Detect the Title / Difficulty Screen Judge+Grimoire background immediately
    //    (even before the old red "A2" finishes fading in, so the old logo never flashes!).
    int r, g, b;
    px_rgb(top_pixels, top_w, 4, 4, r, g, b);
    if (r > 45 || g < 55 || g > 130 || b < 70 || b > 145) return;
    px_rgb(bot_pixels, bot_w, 4, 185, r, g, b);
    if (r > 50 || g < 60 || g > 135 || b < 75 || b > 150) return;
    px_rgb(bot_pixels, bot_w, 250, 185, r, g, b);
    if (r > 50 || g < 60 || g > 135 || b < 75 || b > 150) return;
    // Also confirm emerald/mint Grimoire glow near bottom-center of top screen
    px_rgb(top_pixels, top_w, 128, 125, r, g, b);
    if (g < 110 || g < r + 20) return;

    // 2. Opaque core band (alpha=255) over the exact original logo area so ZERO old logo pixels
    //    can ever show through, with smooth feathered edges above and below.
    const float fade_top = top_rect.y + top_rect.h * 0.72f;
    const float core_top = top_rect.y + top_rect.h * 0.85f;
    const float core_bot = bot_rect.y + bot_rect.h * 0.43f;
    const float fade_bot = bot_rect.y + bot_rect.h * 0.49f;
    const float band_h = core_bot - core_top;
    if (band_h <= 10.0f) return;

    SDL_SetRenderDrawBlendMode(renderer, SDL_BLENDMODE_BLEND);
    // Top feather (fade_top -> core_top)
    const int fsteps = 12;
    const float tf_h = (core_top - fade_top) / static_cast<float>(fsteps);
    for (int i = 0; i < fsteps; ++i) {
        const float u = static_cast<float>(i + 1) / static_cast<float>(fsteps);
        const uint8_t a = static_cast<uint8_t>(u * u * 255.0f);
        SDL_SetRenderDrawColor(renderer, 14, 62, 74, a);
        SDL_FRect sr{bot_rect.x, fade_top + i * tf_h, bot_rect.w, tf_h + 1.0f};
        SDL_RenderFillRect(renderer, &sr);
    }
    // 100% OPAQUE core masking old "FINAL FANTASY TACTICS A2 / Grimoire of the Rift" completely!
    SDL_SetRenderDrawColor(renderer, 14, 62, 74, 255);
    SDL_FRect core_r{bot_rect.x, core_top, bot_rect.w, core_bot - core_top};
    SDL_RenderFillRect(renderer, &core_r);
    // Bottom feather (core_bot -> fade_bot)
    const float bf_h = (fade_bot - core_bot) / static_cast<float>(fsteps);
    for (int i = 0; i < fsteps; ++i) {
        const float u = 1.0f - static_cast<float>(i + 1) / static_cast<float>(fsteps);
        const uint8_t a = static_cast<uint8_t>(u * u * 255.0f);
        SDL_SetRenderDrawColor(renderer, 14, 62, 74, a);
        SDL_FRect sr{bot_rect.x, core_bot + i * bf_h, bot_rect.w, bf_h + 1.0f};
        SDL_RenderFillRect(renderer, &sr);
    }

    // 3. Render our high-res custom "Final Fantasy Tactics Advance 2 PC" logo centered cleanly!
    const float aspect = (g_logo_w > 0 && g_logo_h > 0)
                             ? (static_cast<float>(g_logo_h) / static_cast<float>(g_logo_w))
                             : 0.5f;
    float draw_w = bot_rect.w * 0.94f;
    float draw_h = draw_w * aspect;
    const float full_h = fade_bot - fade_top;
    if (draw_h > full_h * 0.96f) {
        draw_h = full_h * 0.96f;
        draw_w = draw_h / aspect;
    }
    SDL_FRect dst{
        bot_rect.x + (bot_rect.w - draw_w) * 0.5f,
        (core_top + core_bot - draw_h) * 0.5f - bot_rect.h * 0.03f,
        draw_w,
        draw_h
    };
    SDL_RenderTexture(renderer, g_logo_tex, nullptr, &dst);
}

} // namespace ffta2

#include "ffta2_rewind.h"
#include "ffta2_i18n.h"
#include "savestate.h"

#include <algorithm>
#include <cmath>
#include <cstdio>

namespace ffta2 {

namespace {

RewindManager g_rewind;

void downsample_2x(const uint32_t* src, int src_w, int src_h,
                   std::vector<uint32_t>& dst, int dst_w, int dst_h) {
    dst.resize(static_cast<size_t>(dst_w) * static_cast<size_t>(dst_h));
    if (!src || src_w <= 0 || src_h <= 0) {
        std::fill(dst.begin(), dst.end(), 0xFF000000u);
        return;
    }
    for (int y = 0; y < dst_h; ++y) {
        const int sy = std::min(src_h - 1, (y * src_h) / dst_h);
        const uint32_t* row = src + sy * src_w;
        uint32_t* out = dst.data() + y * dst_w;
        for (int x = 0; x < dst_w; ++x) {
            const int sx = std::min(src_w - 1, (x * src_w) / dst_w);
            out[x] = row[sx] | 0xFF000000u;
        }
    }
}

void draw_filled_rect(SDL_Renderer* r, float x, float y, float w, float h,
                      uint8_t cr, uint8_t cg, uint8_t cb, uint8_t ca) {
    SDL_SetRenderDrawBlendMode(r, SDL_BLENDMODE_BLEND);
    SDL_SetRenderDrawColor(r, cr, cg, cb, ca);
    SDL_FRect rc{x, y, w, h};
    SDL_RenderFillRect(r, &rc);
}

void draw_outline_rect(SDL_Renderer* r, float x, float y, float w, float h,
                       uint8_t cr, uint8_t cg, uint8_t cb, uint8_t ca, float thick = 1.0f) {
    SDL_SetRenderDrawBlendMode(r, SDL_BLENDMODE_BLEND);
    SDL_SetRenderDrawColor(r, cr, cg, cb, ca);
    for (int i = 0; i < static_cast<int>(thick); ++i) {
        SDL_FRect rc{x + i, y + i, w - i * 2.0f, h - i * 2.0f};
        SDL_RenderRect(r, &rc);
    }
}

} // namespace

RewindManager& rewind_manager() { return g_rewind; }

RewindManager::~RewindManager() {
    flush_async_compress(true);
}

void RewindManager::flush_async_compress(bool wait) {
    if (!compress_thread_.joinable()) return;
    if (!wait && compress_busy_.load(std::memory_order_acquire)) return;
    compress_thread_.join();
    if (pending_ready_ && !pending_frame_.compressed_state.empty()) {
        if (frames_.size() >= kMaxSnapshots) {
            frames_.erase(frames_.begin());
        }
        frames_.push_back(std::move(pending_frame_));
        textures_dirty_ = true;
    }
    pending_ready_ = false;
    pending_frame_ = RewindFrame{};
}

void RewindManager::reset() {
    flush_async_compress(true);
    destroy_textures();
    frames_.clear();
    last_capture_sec_ = -1.0;
    open_ = false;
    selected_ = 0;
    scroll_center_ = 0.0f;
}

void RewindManager::destroy_textures() {
    for (SDL_Texture* t : cell_top_tex_) {
        if (t) SDL_DestroyTexture(t);
    }
    for (SDL_Texture* t : cell_bot_tex_) {
        if (t) SDL_DestroyTexture(t);
    }
    cell_top_tex_.clear();
    cell_bot_tex_.clear();
    tex_renderer_ = nullptr;
    textures_dirty_ = true;
}

void RewindManager::on_gameplay_frame(const uint32_t* top_px, int top_w,
                                      const uint32_t* bot_px, int bot_w,
                                      double now_sec, uint64_t frame_num) {
    // Harvest any finished background compression without blocking.
    flush_async_compress(false);

    if (open_) return;
    if (now_sec < 2.0) return;
    if (compress_busy_.load(std::memory_order_acquire)) return;
    if (last_capture_sec_ >= 0.0 && (now_sec - last_capture_sec_) < kCaptureIntervalSec) {
        return;
    }

    std::string err;
    NdsRewindSnapshot* snap = nds_savestate_capture_snapshot(&err);
    if (!snap) {
        return;
    }

    pending_frame_ = RewindFrame{};
    downsample_2x(top_px, top_w, 192, pending_frame_.thumb_top, kThumbW, kThumbH);
    downsample_2x(bot_px, bot_w, 192, pending_frame_.thumb_bot, kThumbW, kThumbH);
    pending_frame_.timestamp_sec = now_sec;
    pending_frame_.frame_index = frame_num;
    pending_ready_ = false;

    last_capture_sec_ = now_sec;
    compress_busy_.store(true, std::memory_order_release);
    compress_thread_ = std::thread([this, snap]() {
        std::string zerr;
        std::vector<uint8_t> zbuf;
        if (nds_savestate_compress_snapshot(snap, &zbuf, &zerr)) {
            pending_frame_.compressed_state = std::move(zbuf);
            pending_ready_ = true;
        }
        nds_savestate_free_snapshot(snap);
        compress_busy_.store(false, std::memory_order_release);
    });
}

void RewindManager::open(SDL_Renderer* renderer) {
    flush_async_compress(true);
    open_ = true;
    dragging_strip_ = false;
    if (!frames_.empty()) {
        selected_ = static_cast<int>(frames_.size()) - 1;
        scroll_center_ = static_cast<float>(selected_);
    } else {
        selected_ = 0;
        scroll_center_ = 0.0f;
    }
    textures_dirty_ = true;
    if (renderer) {
        rebuild_preview_textures(renderer);
    }
}

void RewindManager::close() {
    open_ = false;
    dragging_strip_ = false;
}

void RewindManager::rebuild_preview_textures(SDL_Renderer* renderer) {
    if (!renderer) return;
    if (!textures_dirty_ && tex_renderer_ == renderer &&
        cell_top_tex_.size() == frames_.size()) {
        return;
    }
    destroy_textures();
    tex_renderer_ = renderer;
    cell_top_tex_.reserve(frames_.size());
    cell_bot_tex_.reserve(frames_.size());

    for (const auto& f : frames_) {
        SDL_Texture* tt = SDL_CreateTexture(renderer, SDL_PIXELFORMAT_XRGB8888,
                                            SDL_TEXTUREACCESS_STATIC, kThumbW, kThumbH);
        SDL_Texture* tb = SDL_CreateTexture(renderer, SDL_PIXELFORMAT_XRGB8888,
                                            SDL_TEXTUREACCESS_STATIC, kThumbW, kThumbH);
        if (tt) {
            SDL_UpdateTexture(tt, nullptr, f.thumb_top.data(), kThumbW * 4);
            SDL_SetTextureScaleMode(tt, SDL_SCALEMODE_LINEAR);
        }
        if (tb) {
            SDL_UpdateTexture(tb, nullptr, f.thumb_bot.data(), kThumbW * 4);
            SDL_SetTextureScaleMode(tb, SDL_SCALEMODE_LINEAR);
        }
        cell_top_tex_.push_back(tt);
        cell_bot_tex_.push_back(tb);
    }
    textures_dirty_ = false;
}

bool RewindManager::restore_selected(std::string* error) {
    if (frames_.empty()) return false;
    const int idx = std::clamp(selected_, 0, static_cast<int>(frames_.size()) - 1);
    if (!nds_savestate_restore_compressed(frames_[idx].compressed_state, error)) {
        return false;
    }
    // Truncate future frames after the chosen point so timeline stays consistent
    frames_.resize(static_cast<size_t>(idx) + 1);
    last_capture_sec_ = frames_.back().timestamp_sec;
    textures_dirty_ = true;
    open_ = false;
    return true;
}

bool RewindManager::handle_event(const SDL_Event& ev, int win_w, int win_h, bool* restored_out) {
    if (restored_out) *restored_out = false;
    if (!open_) return false;

    const int count = static_cast<int>(frames_.size());

    if (ev.type == SDL_EVENT_KEY_DOWN) {
        const SDL_Scancode sc = ev.key.scancode;
        if (sc == SDL_SCANCODE_ESCAPE || sc == SDL_SCANCODE_F6 || sc == SDL_SCANCODE_BACKSPACE) {
            close();
            return true;
        }
        if (count > 0) {
            if (sc == SDL_SCANCODE_LEFT || sc == SDL_SCANCODE_A) {
                selected_ = std::max(0, selected_ - 1);
                return true;
            }
            if (sc == SDL_SCANCODE_RIGHT || sc == SDL_SCANCODE_D) {
                selected_ = std::min(count - 1, selected_ + 1);
                return true;
            }
            if (sc == SDL_SCANCODE_PAGEUP || sc == SDL_SCANCODE_UP) {
                selected_ = std::max(0, selected_ - 10);
                return true;
            }
            if (sc == SDL_SCANCODE_PAGEDOWN || sc == SDL_SCANCODE_DOWN) {
                selected_ = std::min(count - 1, selected_ + 10);
                return true;
            }
            if (sc == SDL_SCANCODE_HOME) {
                selected_ = 0;
                return true;
            }
            if (sc == SDL_SCANCODE_END) {
                selected_ = count - 1;
                return true;
            }
            if (sc == SDL_SCANCODE_RETURN || sc == SDL_SCANCODE_KP_ENTER ||
                sc == SDL_SCANCODE_SPACE || sc == SDL_SCANCODE_Z) {
                std::string err;
                if (restore_selected(&err)) {
                    if (restored_out) *restored_out = true;
                }
                return true;
            }
        }
        return true;
    }

    if (ev.type == SDL_EVENT_MOUSE_WHEEL && count > 0) {
        const int delta = (ev.wheel.y > 0) ? 1 : (ev.wheel.y < 0 ? -1 : 0);
        selected_ = std::clamp(selected_ + delta, 0, count - 1);
        return true;
    }

    // Filmstrip geometry (bottom 32% of window)
    const float strip_h = std::max(170.0f, win_h * 0.31f);
    const float strip_y = static_cast<float>(win_h) - strip_h;
    const float cell_w = 88.0f;
    const float cell_gap = 10.0f;
    const float pitch = cell_w + cell_gap;
    const float center_x = win_w * 0.5f;

    // Action buttons inside top-right of filmstrip header
    const float btn_w = 165.0f;
    const float btn_h = 28.0f;
    const float btn_y = strip_y + 8.0f;
    const float cancel_x = static_cast<float>(win_w) - btn_w - 16.0f;
    const float resume_x = cancel_x - btn_w - 10.0f;

    if (ev.type == SDL_EVENT_MOUSE_BUTTON_DOWN && ev.button.button == SDL_BUTTON_LEFT) {
        const float mx = ev.button.x;
        const float my = ev.button.y;

        // Check Cancel button
        if (mx >= cancel_x && mx <= cancel_x + btn_w && my >= btn_y && my <= btn_y + btn_h) {
            close();
            return true;
        }
        // Check Resume Here button
        if (count > 0 && mx >= resume_x && mx <= resume_x + btn_w && my >= btn_y && my <= btn_y + btn_h) {
            std::string err;
            if (restore_selected(&err)) {
                if (restored_out) *restored_out = true;
            }
            return true;
        }

        // Check click inside filmstrip cells
        if (count > 0 && my >= strip_y + 42.0f && my <= win_h - 14.0f) {
            const float rel = (mx - center_x) / pitch;
            const int hit = std::clamp(static_cast<int>(std::round(scroll_center_ + rel)), 0, count - 1);
            const uint64_t now = SDL_GetTicks();
            if (hit == last_click_index_ && (now - last_click_ticks_) < 380) {
                selected_ = hit;
                std::string err;
                if (restore_selected(&err)) {
                    if (restored_out) *restored_out = true;
                }
                return true;
            }
            selected_ = hit;
            last_click_index_ = hit;
            last_click_ticks_ = now;
            dragging_strip_ = true;
            return true;
        }

        // Clicking scrubber timeline bar at very bottom
        if (count > 0 && my >= win_h - 24.0f) {
            const float pad = 24.0f;
            const float t = std::clamp((mx - pad) / std::max(1.0f, win_w - 2.0f * pad), 0.0f, 1.0f);
            selected_ = std::clamp(static_cast<int>(std::round(t * (count - 1))), 0, count - 1);
            dragging_strip_ = true;
            return true;
        }
        return true;
    }

    if (ev.type == SDL_EVENT_MOUSE_BUTTON_UP && ev.button.button == SDL_BUTTON_LEFT) {
        dragging_strip_ = false;
        return true;
    }

    if (ev.type == SDL_EVENT_MOUSE_MOTION && dragging_strip_ && count > 0) {
        const float mx = ev.motion.x;
        const float pad = 24.0f;
        const float t = std::clamp((mx - pad) / std::max(1.0f, win_w - 2.0f * pad), 0.0f, 1.0f);
        selected_ = std::clamp(static_cast<int>(std::round(t * (count - 1))), 0, count - 1);
        return true;
    }

    if (ev.type == SDL_EVENT_MOUSE_BUTTON_DOWN && ev.button.button == SDL_BUTTON_RIGHT) {
        close();
        return true;
    }

    return true; // Consume all input while rewind overlay is open
}

void RewindManager::render(SDL_Renderer* renderer, int win_w, int win_h) {
    if (!open_ || !renderer) return;
    rebuild_preview_textures(renderer);

    const int count = static_cast<int>(frames_.size());
    const float strip_h = std::max(175.0f, win_h * 0.31f);
    const float strip_y = static_cast<float>(win_h) - strip_h;

    // Smooth scroll toward selected frame
    scroll_center_ += (static_cast<float>(selected_) - scroll_center_) * 0.28f;

    // 1) Dim background & show large preview of the selected rewind frame in the upper area!
    draw_filled_rect(renderer, 0, 0, static_cast<float>(win_w), static_cast<float>(win_h), 6, 10, 20, 210);

    if (count > 0 && selected_ >= 0 && selected_ < count) {
        const float avail_h = std::max(120.0f, strip_y - 24.0f);
        const float each_h = std::min(avail_h * 0.48f, (win_w * 0.72f) * (192.0f / 256.0f));
        const float each_w = each_h * (256.0f / 192.0f);
        const float px = (win_w - each_w) * 0.5f;
        const float py = (strip_y - (each_h * 2.0f + 6.0f)) * 0.5f;

        draw_filled_rect(renderer, px - 6, py - 6, each_w + 12, each_h * 2.0f + 18, 12, 20, 38, 240);
        draw_outline_rect(renderer, px - 6, py - 6, each_w + 12, each_h * 2.0f + 18, 240, 198, 92, 230, 2.0f);

        SDL_FRect r_top{px, py, each_w, each_h};
        SDL_FRect r_bot{px, py + each_h + 6.0f, each_w, each_h};
        if (cell_top_tex_[selected_]) SDL_RenderTexture(renderer, cell_top_tex_[selected_], nullptr, &r_top);
        if (cell_bot_tex_[selected_]) SDL_RenderTexture(renderer, cell_bot_tex_[selected_], nullptr, &r_bot);
    }

    // 2) PS5-style Cinema Filmstrip Container at Bottom
    draw_filled_rect(renderer, 0, strip_y, static_cast<float>(win_w), strip_h, 10, 14, 24, 246);
    draw_filled_rect(renderer, 0, strip_y, static_cast<float>(win_w), 2.0f, 242, 198, 92, 235);

    // Header title + timestamp badge
    draw_text(renderer, tr().rewind_title, 18.0f, strip_y + 10.0f, 246, 208, 108, 255, 1.05f);

    if (count > 0) {
        const double latest = frames_.back().timestamp_sec;
        const double sel_t = frames_[selected_].timestamp_sec;
        const double delta = std::max(0.0, latest - sel_t);
        char buf[96];
        std::snprintf(buf, sizeof(buf), "-%.1fs   (%d / %d)", delta, selected_ + 1, count);
        draw_text_centered(renderer, buf, win_w * 0.5f, strip_y + 11.0f, 135, 225, 255, 255, 1.0f);
    }

    // Resume / Cancel clickable buttons
    const float btn_w = 165.0f;
    const float btn_h = 28.0f;
    const float btn_y = strip_y + 8.0f;
    const float cancel_x = static_cast<float>(win_w) - btn_w - 16.0f;
    const float resume_x = cancel_x - btn_w - 10.0f;

    if (count > 0) {
        draw_filled_rect(renderer, resume_x, btn_y, btn_w, btn_h, 30, 102, 168, 240);
        draw_outline_rect(renderer, resume_x, btn_y, btn_w, btn_h, 130, 220, 255, 240, 1.0f);
        draw_text_centered(renderer, tr().rewind_resume_btn, resume_x + btn_w * 0.5f, btn_y + 5.0f, 255, 255, 255, 255, 0.92f);
    }
    draw_filled_rect(renderer, cancel_x, btn_y, btn_w, btn_h, 52, 34, 44, 230);
    draw_outline_rect(renderer, cancel_x, btn_y, btn_w, btn_h, 210, 130, 130, 220, 1.0f);
    draw_text_centered(renderer, tr().rewind_cancel_btn, cancel_x + btn_w * 0.5f, btn_y + 5.0f, 245, 220, 220, 255, 0.92f);

    // 3) Cinema Filmstrip Sprocket Holes (top & bottom of film reel)
    const float reel_y = strip_y + 42.0f;
    const float reel_h = strip_h - 74.0f;
    draw_filled_rect(renderer, 0, reel_y, static_cast<float>(win_w), reel_h, 18, 22, 32, 255);
    const float hole_w = 10.0f, hole_h = 6.0f, hole_step = 24.0f;
    const float hole_shift = std::fmod(scroll_center_ * 16.0f, hole_step);
    for (float hx = -hole_shift; hx < win_w; hx += hole_step) {
        draw_filled_rect(renderer, hx, reel_y + 3.0f, hole_w, hole_h, 55, 65, 86, 220);
        draw_filled_rect(renderer, hx, reel_y + reel_h - 9.0f, hole_w, hole_h, 55, 65, 86, 220);
    }

    if (count == 0) {
        draw_text_centered(renderer, tr().rewind_empty, win_w * 0.5f, reel_y + reel_h * 0.42f, 220, 228, 240, 255, 1.0f);
    } else {
        const float cell_w = 88.0f;
        const float cell_gap = 10.0f;
        const float pitch = cell_w + cell_gap;
        const float center_x = win_w * 0.5f;
        const float cell_inner_h = std::max(56.0f, reel_h - 28.0f);
        const float cell_y = reel_y + 13.0f;
        const double latest = frames_.back().timestamp_sec;

        for (int i = 0; i < count; ++i) {
            const float x = center_x + (static_cast<float>(i) - scroll_center_) * pitch - cell_w * 0.5f;
            if (x + cell_w < -20.0f || x > win_w + 20.0f) continue;

            const bool is_sel = (i == selected_);
            const float expand = is_sel ? 6.0f : 0.0f;
            const float cx = x - expand * 0.5f;
            const float cy = cell_y - expand * 0.5f;
            const float cw = cell_w + expand;
            const float ch = cell_inner_h + expand;

            // Cell frame
            draw_filled_rect(renderer, cx - 2, cy - 2, cw + 4, ch + 4,
                             is_sel ? 245 : 34, is_sel ? 202 : 42, is_sel ? 92 : 58, 255);
            const float half_h = ch * 0.5f;
            SDL_FRect rt{cx, cy, cw, half_h};
            SDL_FRect rb{cx, cy + half_h, cw, half_h};
            if (cell_top_tex_[i]) SDL_RenderTexture(renderer, cell_top_tex_[i], nullptr, &rt);
            if (cell_bot_tex_[i]) SDL_RenderTexture(renderer, cell_bot_tex_[i], nullptr, &rb);

            // Mini timestamp label under cell
            const double d = std::max(0.0, latest - frames_[i].timestamp_sec);
            char tbuf[24];
            std::snprintf(tbuf, sizeof(tbuf), "-%.1fs", d);
            draw_text_centered(renderer, tbuf, cx + cw * 0.5f, cy + ch + 3.0f,
                               is_sel ? 255 : 175, is_sel ? 226 : 190, is_sel ? 120 : 210, 255, 0.72f, false);
        }

        // Bottom Timeline Scrubber Bar
        const float pad = 24.0f;
        const float bar_w = std::max(10.0f, win_w - 2.0f * pad);
        const float bar_y = static_cast<float>(win_h) - 24.0f;
        draw_filled_rect(renderer, pad, bar_y, bar_w, 6.0f, 42, 52, 74, 255);
        const float ratio = (count > 1) ? (static_cast<float>(selected_) / static_cast<float>(count - 1)) : 1.0f;
        draw_filled_rect(renderer, pad, bar_y, bar_w * ratio, 6.0f, 90, 200, 255, 255);
        const float knob_x = pad + bar_w * ratio;
        draw_filled_rect(renderer, knob_x - 5.0f, bar_y - 4.0f, 10.0f, 14.0f, 248, 208, 96, 255);
    }

    // Bottom hint line
    draw_text_centered(renderer, tr().rewind_hint, win_w * 0.5f, static_cast<float>(win_h) - 16.0f,
                       185, 202, 225, 230, 0.78f, false);
}

} // namespace ffta2

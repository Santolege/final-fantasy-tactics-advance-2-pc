p = r"D:\AI\ffta2-pc\engine\runner\src\frontend.cpp"
s = open(p, "r", encoding="utf-8").read()

repls = [
    ('#include "frontend.h"',
     '#include "frontend.h"\n#include "ffta2_pc.h"\n#include "ffta2_hd.h"\n#include "ffta2_i18n.h"'),

    ('    if (presentation.windows[0])\n        SDL_DestroyWindow(presentation.windows[0]);',
     '    if (presentation.windows[0]) {\n        ffta2::pc_shutdown();\n        SDL_DestroyWindow(presentation.windows[0]);\n    }'),

    ('        presentation.separate ? "ndsrecomp - Top Screen"\n                               : "ndsrecomp firmware preview",',
     '        presentation.separate ? "Final Fantasy Tactics Advance 2 PC - Top Screen"\n                               : "Final Fantasy Tactics Advance 2 PC",'),

    ('    bool audio_review_paused = false;\n    while (running) {',
     '    bool audio_review_paused = false;\n    ffta2::pc_init(".");\n    ffta2::pc_on_window_created(presentation.windows[0], presentation.renderers[0]);\n    while (running) {'),

    ('        while (SDL_PollEvent(&event)) {',
     '''        while (SDL_PollEvent(&event)) {
            {
                int ow = 0, oh = 0;
                if (presentation.renderers[0]) {
                    SDL_GetCurrentRenderOutputSize(presentation.renderers[0], &ow, &oh);
                }
                const ffta2::PcActionResult pc_res = ffta2::pc_handle_event(
                    event, presentation.renderers[0], ow, oh);
                if (pc_res.state_restored) {
                    blend_cache.valid = false;
                    ++g_frame_digest_epoch;
                    publish_keys();
                    nds_set_touch(0, 0, false);
                }
                if (pc_res.request_quit) {
                    running = false;
                    break;
                }
                if (pc_res.request_toggle_fullscreen && presentation.windows[0]) {
                    const bool is_fs = (SDL_GetWindowFlags(presentation.windows[0]) & SDL_WINDOW_FULLSCREEN) != 0;
                    SDL_SetWindowFullscreen(presentation.windows[0], !is_fs);
                }
                if (pc_res.consumed) {
                    continue;
                }
            }'''),

    ('        if (g_frontend_paused) {',
     '        if (g_frontend_paused || ffta2::pc_should_pause_emulation()) {'),

    ('        const PresentationTicks presentation_ticks = present_screens(',
     '''        if (!g_capture.opt.enabled) {
            ffta2::pc_on_frame_complete(
                top_pixels, top_width, bottom_pixels, bottom_width,
                static_cast<double>(SDL_GetTicks()) / 1000.0, shown_frames);
        }
        const PresentationTicks presentation_ticks = present_screens('''),

    ('''    uint64_t start = SDL_GetPerformanceCounter();
    SDL_UpdateTexture(presentation.textures[0], nullptr, top_pixels,
                      top_width * sizeof(uint32_t));
    SDL_UpdateTexture(presentation.textures[1], nullptr, bottom_pixels,
                      bottom_width * sizeof(uint32_t));
    ticks.upload += SDL_GetPerformanceCounter() - start;
    if (!presentation.separate) {
        SDL_Renderer* renderer = presentation.renderers[0];
        start = SDL_GetPerformanceCounter();
        SDL_SetRenderDrawColor(renderer, 20, 20, 20, 255);
        SDL_RenderClear(renderer);
        const auto placement=nds_screen_placement(presentation.pip?NdsScreenLayout::PictureInPicture:NdsScreenLayout::Stacked,
            presentation.screen_widths[0],presentation.screen_widths[1],presentation.pip_corner,presentation.pip_main);
        const auto& a=placement.screens[0];const auto& b=placement.screens[1];
        const SDL_Rect top_rect{a.x,a.y,a.w,a.h},bottom_rect{b.x,b.y,b.w,b.h};
        const auto pointer=[&] {
            if(!virtual_stylus_visible)return;
            const auto r=nds_bottom_touch_rect(placement,presentation.screen_widths[1]);
            const SDL_Rect touch{r.x,r.y,r.w,r.h};
            draw_virtual_stylus(renderer,touch,virtual_stylus_x,virtual_stylus_y);
        };
        render_screen(presentation,int(placement.main_screen),placement.main_screen?bottom_rect:top_rect);
        if(placement.main_screen==1)pointer();
        render_screen(presentation,int(placement.main_screen^1u),placement.main_screen?top_rect:bottom_rect,
            nds_screen_opacity(placement,placement.main_screen^1u));
        if(placement.main_screen==0)pointer();
        draw_savestate_notice(renderer, presentation.pip?(placement.main_screen?bottom_rect:top_rect):bottom_rect, savestate_notice);
        ticks.draw += SDL_GetPerformanceCounter() - start;
        start = SDL_GetPerformanceCounter();
        review_present_renderer(renderer,0);
        ticks.swap += SDL_GetPerformanceCounter() - start;
        return ticks;
    }''',
     '''    uint64_t start = SDL_GetPerformanceCounter();
    static std::vector<uint32_t> s_hd_top, s_hd_bot;
    static SDL_Texture* s_hd_tex[2] = {nullptr, nullptr};
    static int s_hd_tex_w[2] = {0, 0}, s_hd_tex_h[2] = {0, 0};
    static SDL_Renderer* s_hd_renderer = nullptr;
    const bool use_hd = (!presentation.separate && ffta2::get_hd_mode() != ffta2::HdMode::Native);
    if (use_hd && presentation.renderers[0]) {
        if (s_hd_renderer != presentation.renderers[0]) {
            for (int k = 0; k < 2; ++k) {
                if (s_hd_tex[k]) SDL_DestroyTexture(s_hd_tex[k]);
                s_hd_tex[k] = nullptr; s_hd_tex_w[k] = 0; s_hd_tex_h[k] = 0;
            }
            s_hd_renderer = presentation.renderers[0];
        }
        int tw = 0, th = 0, bw = 0, bh = 0;
        ffta2::upscale_frame(top_pixels, top_width, kScreenHeight, s_hd_top, &tw, &th);
        ffta2::upscale_frame(bottom_pixels, bottom_width, kScreenHeight, s_hd_bot, &bw, &bh);
        auto ensure_hd_tex = [&](int idx, int w, int h, const uint32_t* px) {
            if (w <= 0 || h <= 0) return;
            if (!s_hd_tex[idx] || s_hd_tex_w[idx] != w || s_hd_tex_h[idx] != h) {
                if (s_hd_tex[idx]) SDL_DestroyTexture(s_hd_tex[idx]);
                s_hd_tex[idx] = SDL_CreateTexture(presentation.renderers[0], SDL_PIXELFORMAT_XRGB8888,
                                                  SDL_TEXTUREACCESS_STREAMING, w, h);
                if (s_hd_tex[idx]) SDL_SetTextureScaleMode(s_hd_tex[idx], SDL_SCALEMODE_LINEAR);
                s_hd_tex_w[idx] = w; s_hd_tex_h[idx] = h;
            }
            if (s_hd_tex[idx]) SDL_UpdateTexture(s_hd_tex[idx], nullptr, px, w * sizeof(uint32_t));
        };
        ensure_hd_tex(0, tw, th, s_hd_top.data());
        ensure_hd_tex(1, bw, bh, s_hd_bot.data());
    } else {
        SDL_UpdateTexture(presentation.textures[0], nullptr, top_pixels,
                          top_width * sizeof(uint32_t));
        SDL_UpdateTexture(presentation.textures[1], nullptr, bottom_pixels,
                          bottom_width * sizeof(uint32_t));
    }
    ticks.upload += SDL_GetPerformanceCounter() - start;
    if (!presentation.separate) {
        SDL_Renderer* renderer = presentation.renderers[0];
        start = SDL_GetPerformanceCounter();
        SDL_SetRenderDrawColor(renderer, 12, 16, 28, 255);
        SDL_RenderClear(renderer);
        const auto placement=nds_screen_placement(presentation.pip?NdsScreenLayout::PictureInPicture:NdsScreenLayout::Stacked,
            presentation.screen_widths[0],presentation.screen_widths[1],presentation.pip_corner,presentation.pip_main);
        const auto& a=placement.screens[0];const auto& b=placement.screens[1];
        const SDL_Rect top_rect{a.x,a.y,a.w,a.h},bottom_rect{b.x,b.y,b.w,b.h};
        const auto pointer=[&] {
            if(!virtual_stylus_visible)return;
            const auto r=nds_bottom_touch_rect(placement,presentation.screen_widths[1]);
            const SDL_Rect touch{r.x,r.y,r.w,r.h};
            draw_virtual_stylus(renderer,touch,virtual_stylus_x,virtual_stylus_y);
        };
        auto draw_scr = [&](int scr_idx, const SDL_Rect& dst_r, uint8_t alpha) {
            if (use_hd && s_hd_tex[scr_idx]) {
                SDL_SetTextureAlphaMod(s_hd_tex[scr_idx], alpha);
                SDL_FRect fdst{static_cast<float>(dst_r.x), static_cast<float>(dst_r.y),
                               static_cast<float>(dst_r.w), static_cast<float>(dst_r.h)};
                SDL_RenderTexture(renderer, s_hd_tex[scr_idx], nullptr, &fdst);
            } else {
                render_screen(presentation, scr_idx, dst_r, alpha);
            }
        };
        draw_scr(int(placement.main_screen),placement.main_screen?bottom_rect:top_rect, 255);
        if(placement.main_screen==1)pointer();
        draw_scr(int(placement.main_screen^1u),placement.main_screen?top_rect:bottom_rect,
            nds_screen_opacity(placement,placement.main_screen^1u));
        if(placement.main_screen==0)pointer();
        draw_savestate_notice(renderer, presentation.pip?(placement.main_screen?bottom_rect:top_rect):bottom_rect, savestate_notice);
        {
            int out_w = 0, out_h = 0;
            SDL_GetCurrentRenderOutputSize(renderer, &out_w, &out_h);
            int log_w = 0, log_h = 0;
            SDL_RendererLogicalPresentation log_mode = SDL_LOGICAL_PRESENTATION_DISABLED;
            SDL_GetRenderLogicalPresentation(renderer, &log_w, &log_h, &log_mode);
            if (out_w > 0 && out_h > 0) {
                SDL_SetRenderLogicalPresentation(renderer, 0, 0, SDL_LOGICAL_PRESENTATION_DISABLED);
                ffta2::pc_render_overlay(renderer, out_w, out_h);
                SDL_SetRenderLogicalPresentation(renderer, log_w, log_h, log_mode);
            }
        }
        ticks.draw += SDL_GetPerformanceCounter() - start;
        start = SDL_GetPerformanceCounter();
        review_present_renderer(renderer,0);
        ticks.swap += SDL_GetPerformanceCounter() - start;
        return ticks;
    }'''),
]

for idx, (old, new) in enumerate(repls, 1):
    assert old in s, f"Missing target #{idx}"
    s = s.replace(old, new, 1)

open(p, "w", encoding="utf-8", newline="\n").write(s)
print("All 8 frontend.cpp hooks applied cleanly!")

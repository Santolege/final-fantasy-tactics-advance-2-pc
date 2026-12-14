#pragma once

#include <SDL3/SDL.h>
#include <atomic>
#include <cstdint>
#include <string>
#include <thread>
#include <vector>

namespace ffta2 {

struct RewindFrame {
    std::vector<uint8_t> compressed_state;
    std::vector<uint32_t> thumb_top; // 128 x 96 ARGB/XRGB
    std::vector<uint32_t> thumb_bot; // 128 x 96 ARGB/XRGB
    double timestamp_sec = 0.0;
    uint64_t frame_index = 0;
};

class RewindManager {
public:
    static constexpr int kMaxSeconds = 100;
    static constexpr double kCaptureIntervalSec = 1.0;
    static constexpr size_t kMaxSnapshots = 100; // 100 * 1.0s = 100.0 seconds
    static constexpr int kThumbW = 128;
    static constexpr int kThumbH = 96;

    ~RewindManager();
    void reset();
    void on_gameplay_frame(const uint32_t* top_px, int top_w,
                           const uint32_t* bot_px, int bot_w,
                           double now_sec, uint64_t frame_num);

    bool is_open() const { return open_; }
    void open(SDL_Renderer* renderer);
    void close();

    // Returns true if user confirmed restoring a frame (caller should reset host blend cache / inputs).
    bool handle_event(const SDL_Event& ev, int win_w, int win_h, bool* restored_out);

    // Render the selected rewind frame preview (main viewport) + PS5-style bottom filmstrip bar.
    void render(SDL_Renderer* renderer, int win_w, int win_h);

    size_t snapshot_count() const { return frames_.size(); }
    double coverage_seconds() const {
        if (frames_.size() < 2) return 0.0;
        return frames_.back().timestamp_sec - frames_.front().timestamp_sec;
    }

private:
    void flush_async_compress(bool wait);
    void rebuild_preview_textures(SDL_Renderer* renderer);
    bool restore_selected(std::string* error);
    void destroy_textures();

    std::vector<RewindFrame> frames_;
    std::thread compress_thread_;
    std::atomic<bool> compress_busy_{false};
    bool pending_ready_ = false;
    RewindFrame pending_frame_;
    double last_capture_sec_ = -1.0;
    bool open_ = false;
    int selected_ = 0;
    float scroll_center_ = 0.0f;
    bool dragging_strip_ = false;
    uint64_t last_click_ticks_ = 0;
    int last_click_index_ = -1;

    // Cached SDL textures for filmstrip cells & preview
    SDL_Renderer* tex_renderer_ = nullptr;
    std::vector<SDL_Texture*> cell_top_tex_;
    std::vector<SDL_Texture*> cell_bot_tex_;
    bool textures_dirty_ = true;
};

RewindManager& rewind_manager();

} // namespace ffta2

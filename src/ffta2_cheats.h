#pragma once

#include <cstdint>
#include <string>
#include <vector>

namespace ffta2 {

struct CheatEntry {
    std::string id;
    std::string name_en;
    std::string name_ru;
    std::string name_uk;
    std::string note_en;
    std::string note_ru;
    std::string note_uk;
    bool enabled = false;
    bool is_custom = false;
    std::vector<std::pair<uint32_t, uint32_t>> ar_codes;
};

void cheats_init(const std::string& custom_file_path);
void cheats_apply_frame();
std::vector<CheatEntry>& cheats_list();
void cheats_toggle(size_t index);
const std::string& cheat_display_name(const CheatEntry& c);
const std::string& cheat_display_note(const CheatEntry& c);

} // namespace ffta2

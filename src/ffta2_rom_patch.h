#pragma once

#include <cstdint>
#include <string>
#include <vector>

namespace ffta2 {

// Load saved language preference ("en", "ru", "uk") from ffta2_lang.cfg (default "ru").
std::string load_saved_language_code(const std::string& base_dir);
void save_language_code(const std::string& base_dir, const std::string& code);

// Apply translations/ffta2_<lang>.ffpatch in memory to the loaded NDS cartridge image.
// Original ROM file on disk is never modified.
bool apply_rom_language_patch(std::vector<uint8_t>& rom, const std::string& base_dir);

// Hot-swap the active in-memory cartridge & in-RAM pc.idx to a new language ("en", "ru", "uk")
// on the fly without restarting the game!
bool hot_swap_rom_language(const std::string& base_dir, const std::string& code);

} // namespace ffta2

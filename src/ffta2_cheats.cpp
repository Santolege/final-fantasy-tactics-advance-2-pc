#include "ffta2_cheats.h"
#include "ffta2_i18n.h"
#include "state.h"

#include <cctype>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <sstream>

namespace ffta2 {

namespace {

std::vector<CheatEntry> g_cheats;

uint8_t ar_read8(uint32_t addr) {
    return bus_debug_read8(0, addr);
}

uint16_t ar_read16(uint32_t addr) {
    const uint32_t aligned = addr & ~1u;
    if ((aligned & 0xFF000000u) == 0x04000000u) {
        const uint32_t w = bus_device_read32(0, aligned & ~3u);
        return static_cast<uint16_t>((aligned & 2u) ? (w >> 16) : (w & 0xFFFFu));
    }
    const uint8_t b0 = ar_read8(aligned);
    const uint8_t b1 = ar_read8(aligned + 1);
    return static_cast<uint16_t>(b0 | (static_cast<uint16_t>(b1) << 8));
}

uint32_t ar_read32(uint32_t addr) {
    const uint32_t aligned = addr & ~3u;
    if ((aligned & 0xFF000000u) == 0x04000000u) {
        return bus_device_read32(0, aligned);
    }
    uint32_t v = 0;
    v |= static_cast<uint32_t>(ar_read8(aligned));
    v |= static_cast<uint32_t>(ar_read8(aligned + 1)) << 8;
    v |= static_cast<uint32_t>(ar_read8(aligned + 2)) << 16;
    v |= static_cast<uint32_t>(ar_read8(aligned + 3)) << 24;
    return v;
}

void ar_write8(uint32_t addr, uint8_t val) {
    const char* region = nullptr;
    uint32_t off = 0;
    if (bus_mod_resolve_ram(0, addr, 1, &region, &off)) {
        bus_mod_write_region(region, off, &val, 1);
    }
}

void ar_write16(uint32_t addr, uint16_t val) {
    const uint32_t aligned = addr & ~1u;
    const char* region = nullptr;
    uint32_t off = 0;
    if (bus_mod_resolve_ram(0, aligned, 2, &region, &off)) {
        uint8_t bytes[2] = {static_cast<uint8_t>(val & 0xFFu),
                            static_cast<uint8_t>((val >> 8) & 0xFFu)};
        bus_mod_write_region(region, off, bytes, 2);
    }
}

void ar_write32(uint32_t addr, uint32_t val) {
    const uint32_t aligned = addr & ~3u;
    const char* region = nullptr;
    uint32_t off = 0;
    if (bus_mod_resolve_ram(0, aligned, 4, &region, &off)) {
        uint8_t bytes[4] = {
            static_cast<uint8_t>(val & 0xFFu),
            static_cast<uint8_t>((val >> 8) & 0xFFu),
            static_cast<uint8_t>((val >> 16) & 0xFFu),
            static_cast<uint8_t>((val >> 24) & 0xFFu),
        };
        bus_mod_write_region(region, off, bytes, 4);
    }
}

void execute_ar_codes(const std::vector<std::pair<uint32_t, uint32_t>>& codes) {
    uint32_t offset = 0;
    uint32_t data_reg = 0;
    uint32_t cond_stack = 0;
    int cond_depth = 0;

    bool in_loop = false;
    size_t loop_start = 0;
    uint32_t loop_count = 0;
    uint32_t loop_cond_stack = 0;
    int loop_cond_depth = 0;

    auto is_active = [&]() { return cond_stack == 0; };
    auto push_cond = [&](bool ok) {
        if (cond_depth < 31) {
            cond_stack = (cond_stack << 1) | (ok ? 0u : 1u);
            ++cond_depth;
        }
    };

    for (size_t i = 0; i < codes.size(); ++i) {
        const uint32_t op = codes[i].first;
        const uint32_t val = codes[i].second;
        const uint8_t type = static_cast<uint8_t>(op >> 28);
        const uint32_t addr = op & 0x0FFFFFFFu;

        // Control opcodes that execute even when conditional is false
        if (type == 0xD) {
            const uint8_t sub = static_cast<uint8_t>((op >> 24) & 0xFu);
            if (sub == 0x0) { // D0000000: EndIf
                if (cond_depth > 0) {
                    cond_stack >>= 1;
                    --cond_depth;
                }
                continue;
            }
            if (sub == 0x1) { // D1000000: Repeat loop
                if (in_loop && loop_count > 0) {
                    --loop_count;
                    i = loop_start;
                    cond_stack = loop_cond_stack;
                    cond_depth = loop_cond_depth;
                } else {
                    in_loop = false;
                }
                continue;
            }
            if (sub == 0x2) { // D2000000: End loop + Reset all
                if (in_loop && loop_count > 0) {
                    --loop_count;
                    i = loop_start;
                    cond_stack = loop_cond_stack;
                    cond_depth = loop_cond_depth;
                } else {
                    in_loop = false;
                    offset = 0;
                    data_reg = 0;
                    cond_stack = 0;
                    cond_depth = 0;
                }
                continue;
            }
        }

        if (!is_active()) {
            // Track nested conditionals even while skipped
            if (type >= 0x3 && type <= 0xA) {
                push_cond(false);
            }
            continue;
        }

        switch (type) {
            case 0x0: // 32-bit write
                ar_write32(addr + offset, val);
                break;
            case 0x1: // 16-bit write
                ar_write16(addr + offset, static_cast<uint16_t>(val & 0xFFFFu));
                break;
            case 0x2: // 8-bit write
                ar_write8(addr + offset, static_cast<uint8_t>(val & 0xFFu));
                break;
            case 0x3: // If 32-bit [addr] < val
                push_cond(ar_read32(addr ? addr : offset) < val);
                break;
            case 0x4: // If 32-bit [addr] > val
                push_cond(ar_read32(addr ? addr : offset) > val);
                break;
            case 0x5: // If 32-bit [addr] == val
                push_cond(ar_read32(addr ? addr : offset) == val);
                break;
            case 0x6: // If 32-bit [addr] != val
                push_cond(ar_read32(addr ? addr : offset) != val);
                break;
            case 0x7: { // If 16-bit (~mask & [addr]) < val16
                const uint16_t mask = static_cast<uint16_t>(val >> 16);
                const uint16_t cmp = static_cast<uint16_t>(val & 0xFFFFu);
                push_cond((ar_read16(addr ? addr : offset) & ~mask) < cmp);
                break;
            }
            case 0x8: { // If 16-bit (~mask & [addr]) > val16
                const uint16_t mask = static_cast<uint16_t>(val >> 16);
                const uint16_t cmp = static_cast<uint16_t>(val & 0xFFFFu);
                push_cond((ar_read16(addr ? addr : offset) & ~mask) > cmp);
                break;
            }
            case 0x9: { // If 16-bit (~mask & [addr]) == val16
                const uint16_t mask = static_cast<uint16_t>(val >> 16);
                const uint16_t cmp = static_cast<uint16_t>(val & 0xFFFFu);
                push_cond((ar_read16(addr ? addr : offset) & ~mask) == cmp);
                break;
            }
            case 0xA: { // If 16-bit (~mask & [addr]) != val16
                const uint16_t mask = static_cast<uint16_t>(val >> 16);
                const uint16_t cmp = static_cast<uint16_t>(val & 0xFFFFu);
                push_cond((ar_read16(addr ? addr : offset) & ~mask) != cmp);
                break;
            }
            case 0xB: // Load offset from [addr + offset]
                offset = ar_read32(addr + offset);
                break;
            case 0xC: // Loop repeat
                if (((op >> 24) & 0xFu) == 0x0) {
                    in_loop = true;
                    loop_start = i;
                    loop_count = val;
                    loop_cond_stack = cond_stack;
                    loop_cond_depth = cond_depth;
                }
                break;
            case 0xD: {
                const uint8_t sub = static_cast<uint8_t>((op >> 24) & 0xFu);
                switch (sub) {
                    case 0x3: offset = val; break;
                    case 0x4: data_reg += val; break;
                    case 0x5: data_reg = val; break;
                    case 0x6:
                        ar_write32(val + offset, data_reg);
                        offset += 4;
                        break;
                    case 0x7:
                        ar_write16(val + offset, static_cast<uint16_t>(data_reg & 0xFFFFu));
                        offset += 2;
                        break;
                    case 0x8:
                        ar_write8(val + offset, static_cast<uint8_t>(data_reg & 0xFFu));
                        offset += 1;
                        break;
                    case 0x9: data_reg = ar_read32(val + offset); break;
                    case 0xA: data_reg = ar_read16(val + offset); break;
                    case 0xB: data_reg = ar_read8(val + offset); break;
                    case 0xC: offset += val; break;
                    default: break;
                }
                break;
            }
            default:
                break;
        }
    }
}

void add_builtin_cheats() {
    g_cheats.clear();

    g_cheats.push_back({
        "inf_gil",
        "Infinite Gil (99,999,999)",
        "Бесконечные гилы (99,999,999)",
        "Нескінченні гіли (99,999,999)",
        "Always keeps Gil at maximum",
        "Всегда держит максимум гилов",
        "Завжди тримає максимум гілів",
        false, false,
        {{0x0212D6FCu, 0x05F5E0FFu}}
    });

    g_cheats.push_back({
        "max_cp",
        "Max Clan Points (9,999 CP)",
        "Максимум очков клана (9,999 CP)",
        "Максимум очок клану (9,999 CP)",
        "Sets Clan Points to 9,999",
        "Устанавливает 9,999 очков клана",
        "Встановлює 9,999 очок клану",
        false, false,
        {{0x1212D700u, 0x0000270Fu}}
    });

    g_cheats.push_back({
        "max_hp_all",
        "Max HP — All Clan Members (999)",
        "Максимум HP всем бойцам клана (999)",
        "Максимум HP усім бійцям клану (999)",
        "Sets current HP to 999 for all 24 roster slots",
        "Устанавливает 999 HP для всех 24 слотов клана",
        "Встановлює 999 HP для всіх 24 слотів клану",
        false, false,
        {
            {0xC0000000u, 0x00000017u},
            {0x1212B154u, 0x000003E7u},
            {0xDC000000u, 0x0000011Cu},
            {0xD2000000u, 0x00000000u},
        }
    });

    g_cheats.push_back({
        "max_mp_all",
        "Max MP — All Clan Members (999)",
        "Максимум MP всем бойцам клана (999)",
        "Максимум MP усім бійцям клану (999)",
        "Sets current MP to 999 for all 24 roster slots",
        "Устанавливает 999 MP для всех 24 слотов клана",
        "Встановлює 999 MP для всіх 24 слотів клану",
        false, false,
        {
            {0xC0000000u, 0x00000017u},
            {0x1212B158u, 0x000003E7u},
            {0xDC000000u, 0x0000011Cu},
            {0xD2000000u, 0x00000000u},
        }
    });

    g_cheats.push_back({
        "max_talents",
        "Max Clan Talents (99 All)",
        "Максимум талантов клана (99 все)",
        "Максимум талантів клану (99 усі)",
        "Negotiation, Aptitude, Teamwork, Adaptability = 99",
        "Переговоры, Талант, Команда, Адаптация = 99",
        "Переговори, Талант, Команда, Адаптація = 99",
        false, false,
        {{0x0212D704u, 0x63636363u}}
    });

    g_cheats.push_back({
        "inf_items",
        "Infinite Item Usage",
        "Бесконечные предметы при использовании",
        "Нескінченні предмети при використанні",
        "Items are never consumed when used",
        "Предметы не тратятся при использовании",
        "Предмети не витрачаються при використанні",
        false, false,
        {
            {0x920F1466u, 0x0000B3A0u},
            {0x020F1464u, 0xE5D20003u},
            {0xD2000000u, 0x00000000u},
        }
    });

    g_cheats.push_back({
        "max_item_gain",
        "Max Item Quantity (x99 on Use/Gain)",
        "Максимум предметов (x99 при получении)",
        "Максимум предметів (x99 при отриманні)",
        "Any item gained or used becomes x99",
        "Любой полученный или использованный предмет становится x99",
        "Будь-який отриманий або використаний предмет стає x99",
        false, false,
        {
            {0x920F146Au, 0x0000A3A0u},
            {0x020F1468u, 0xE3A00063u},
            {0xD2000000u, 0x00000000u},
        }
    });

    // Master All Jobs (Hold Select / Tab)
    std::vector<std::pair<uint32_t, uint32_t>> master_jobs;
    master_jobs.push_back({0x94000130u, 0xFFFB0000u});
    master_jobs.push_back({0xC0000000u, 0x00000017u});
    for (uint32_t a = 0x0212B1A8u; a <= 0x0212B238u; a += 4u) {
        master_jobs.push_back({a, 0xFFFFFFFFu});
    }
    master_jobs.push_back({0xDC000000u, 0x0000011Cu});
    master_jobs.push_back({0xD2000000u, 0x00000000u});
    g_cheats.push_back({
        "master_jobs",
        "Master All Jobs & Abilities [Hold Tab/Select]",
        "Освоить все профессии и умения [Удерж. Tab/Select]",
        "Опанувати всі професії та вміння [Утрим. Tab/Select]",
        "Hold Select (Tab) on the party screen to master all abilities",
        "Удерживайте Select (Tab) в меню отряда для изучения всех умений",
        "Утримуйте Select (Tab) у меню загону для вивчення всіх умінь",
        false, false,
        std::move(master_jobs)
    });

    g_cheats.push_back({
        "all_equip",
        "All Weapons, Armor & Items x99 [Hold Tab/Select]",
        "Всё оружие, броня и предметы x99 [Удерж. Tab/Select]",
        "Уся зброя, броня та предмети x99 [Утрим. Tab/Select]",
        "Hold Select (Tab) to fill inventory with 99 of every item",
        "Удерживайте Select (Tab) для получения всех предметов x99",
        "Утримуйте Select (Tab) для отримання всіх предметів x99",
        false, false,
        {
            {0x94000130u, 0xFFFB0000u},
            {0xD3000000u, 0x0212CCDCu},
            {0xD5000000u, 0x63000000u},
            {0xC0000000u, 0x000001AFu},
            {0xD6000000u, 0x00000000u},
            {0xD4000000u, 0x00000001u},
            {0xD2000000u, 0x00000000u},
        }
    });

    g_cheats.push_back({
        "all_loot",
        "All Loot x99 [Hold Tab/Select]",
        "Весь лут x99 [Удерж. Tab/Select]",
        "Весь лут x99 [Утрим. Tab/Select]",
        "Hold Select (Tab) to unlock 99 of all Bazaar loot",
        "Удерживайте Select (Tab) для получения всего лута для Базара x99",
        "Утримуйте Select (Tab) для отримання всього луту для Базару x99",
        false, false,
        {
            {0x94000130u, 0xFFFB0000u},
            {0xD5000000u, 0x630001B0u},
            {0xC0000000u, 0x000000C8u},
            {0xD6000000u, 0x0212D39Cu},
            {0xD4000000u, 0x00000001u},
            {0xDC000000u, 0x00000000u},
            {0xD2000000u, 0x00000000u},
        }
    });
}

// Simple INI/TOML-like custom cheat loader:
// [Cheat Name]
// enabled = false
// 0212D6FC 05F5E0FF
void load_custom_cheats(const std::string& path) {
    std::ifstream in(path);
    if (!in.is_open()) return;

    CheatEntry cur{};
    bool has_cur = false;
    auto flush = [&]() {
        if (has_cur && !cur.ar_codes.empty()) {
            cur.is_custom = true;
            cur.name_ru = cur.name_en;
            cur.name_uk = cur.name_en;
            g_cheats.push_back(cur);
        }
        cur = CheatEntry{};
        has_cur = false;
    };

    std::string line;
    while (std::getline(in, line)) {
        // Strip comments & trim
        auto hash = line.find('#');
        if (hash != std::string::npos) line.resize(hash);
        size_t s = 0;
        while (s < line.size() && std::isspace(static_cast<unsigned char>(line[s]))) ++s;
        size_t e = line.size();
        while (e > s && std::isspace(static_cast<unsigned char>(line[e - 1]))) --e;
        line = line.substr(s, e - s);
        if (line.empty()) continue;

        if (line.front() == '[' && line.back() == ']') {
            flush();
            cur.name_en = line.substr(1, line.size() - 2);
            cur.id = "custom_" + std::to_string(g_cheats.size());
            has_cur = true;
            continue;
        }
        if (!has_cur) continue;

        if (line.rfind("enabled", 0) == 0) {
            cur.enabled = (line.find("true") != std::string::npos || line.find("1") != std::string::npos);
            continue;
        }
        uint32_t a = 0, b = 0;
        if (std::sscanf(line.c_str(), "%x %x", &a, &b) == 2) {
            cur.ar_codes.emplace_back(a, b);
        }
    }
    flush();
}

} // namespace

void cheats_init(const std::string& custom_file_path) {
    add_builtin_cheats();
    if (!custom_file_path.empty()) {
        load_custom_cheats(custom_file_path);
    }
}

void cheats_apply_frame() {
    for (const auto& c : g_cheats) {
        if (c.enabled && !c.ar_codes.empty()) {
            execute_ar_codes(c.ar_codes);
        }
    }
}

std::vector<CheatEntry>& cheats_list() { return g_cheats; }

void cheats_toggle(size_t index) {
    if (index < g_cheats.size()) {
        g_cheats[index].enabled = !g_cheats[index].enabled;
    }
}

const std::string& cheat_display_name(const CheatEntry& c) {
    switch (get_language()) {
        case Language::Russian: return c.name_ru.empty() ? c.name_en : c.name_ru;
        case Language::Ukrainian: return c.name_uk.empty() ? c.name_en : c.name_uk;
        default: return c.name_en;
    }
}

const std::string& cheat_display_note(const CheatEntry& c) {
    switch (get_language()) {
        case Language::Russian: return c.note_ru.empty() ? c.note_en : c.note_ru;
        case Language::Ukrainian: return c.note_uk.empty() ? c.note_en : c.note_uk;
        default: return c.note_en;
    }
}

} // namespace ffta2

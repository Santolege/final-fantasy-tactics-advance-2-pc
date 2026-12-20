#include "ffta2_rom_patch.h"
#include "ffta2_i18n.h"
#include "io.h"
#include "state.h"

#include <zlib.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <unordered_map>

namespace ffta2 {

namespace {

struct OpSpan {
    uint32_t off;
    uint32_t len;
};

std::vector<uint8_t> g_orig_rom;
std::string          g_active_base_dir = ".";
std::string          g_active_lang_code = "ru";
std::vector<uint8_t> g_active_pc_idx;
std::vector<uint8_t> g_active_pc_bin;
std::vector<OpSpan>  g_active_ops;

uint64_t rd_ram_u64(uint32_t addr) {
    uint64_t v = 0;
    for (uint32_t i = 0; i < 8; ++i) {
        v |= static_cast<uint64_t>(bus_debug_read8(0, addr + i)) << (i * 8);
    }
    return v;
}

uint64_t rd_buf_u64(const uint8_t* p) {
    uint64_t v = 0;
    for (int i = 0; i < 8; ++i) {
        v |= static_cast<uint64_t>(p[i]) << (i * 8);
    }
    return v;
}

void hot_patch_ram_buffers(const std::vector<uint8_t>& old_idx,
                           const std::vector<uint8_t>& new_idx,
                           const std::vector<uint8_t>& old_bin,
                           const std::vector<OpSpan>& old_ops,
                           const std::vector<uint8_t>& new_bin,
                           const std::vector<OpSpan>& new_ops) {
    struct SwapPair {
        const uint8_t* old_ptr;
        const uint8_t* new_ptr;
        uint32_t len;
        int id;
    };
    std::vector<SwapPair> pairs;
    if (old_idx.size() >= 64 && old_idx.size() == new_idx.size() && old_idx != new_idx) {
        pairs.push_back({old_idx.data(), new_idx.data(), static_cast<uint32_t>(old_idx.size()), -1});
    }
    if (old_ops.size() == new_ops.size()) {
        for (size_t i = 0; i < old_ops.size(); ++i) {
            const auto& a = old_ops[i];
            const auto& b = new_ops[i];
            if (a.len >= 64 && a.len == b.len &&
                a.off + a.len <= old_bin.size() && b.off + b.len <= new_bin.size()) {
                const uint8_t* pa = old_bin.data() + a.off;
                const uint8_t* pb = new_bin.data() + b.off;
                if (std::memcmp(pa, pb, a.len) != 0) {
                    pairs.push_back({pa, pb, a.len, static_cast<int>(i)});
                }
            }
        }
    }
    if (pairs.empty()) return;

    std::unordered_map<uint64_t, std::vector<size_t>> sig_map;
    sig_map.reserve(pairs.size() * 2);
    for (size_t i = 0; i < pairs.size(); ++i) {
        sig_map[rd_buf_u64(pairs[i].old_ptr)].push_back(i);
    }

    // Single fast pass over ARM9 4 MB Main RAM (0x02000000..0x023FFFFF)
    size_t swapped_count = 0;
    for (uint32_t addr = 0x02000000u; addr <= 0x02400000u - 64u; addr += 4u) {
        const uint64_t w = rd_ram_u64(addr);
        auto it = sig_map.find(w);
        if (it == sig_map.end()) continue;
        for (size_t pidx : it->second) {
            const auto& sp = pairs[pidx];
            if (addr + sp.len > 0x02400000u) continue;
            // Quick check tail 8 bytes + midpoint before full verification
            if (rd_ram_u64(addr + sp.len - 8) != rd_buf_u64(sp.old_ptr + sp.len - 8)) continue;
            bool match = true;
            // Check first 256 bytes and sampled stride across large buffers (or full check for <= 8KB)
            const uint32_t step = (sp.len > 8192u) ? 16u : 1u;
            for (uint32_t k = 8; k < sp.len; k += step) {
                if (bus_debug_read8(0, addr + k) != sp.old_ptr[k]) {
                    match = false;
                    break;
                }
            }
            if (match) {
                for (uint32_t k = 0; k < sp.len; ++k) {
                    bus_write_u8(addr + k, sp.new_ptr[k]);
                }
                ++swapped_count;
                std::fprintf(stderr, "[ffta2-i18n] Hot-swapped RAM buffer id=%d at 0x%08X (%u bytes)\n",
                             sp.id, addr, sp.len);
                break;
            }
        }
    }
    std::fprintf(stderr, "[ffta2-i18n] Total in-RAM localized buffers hot-swapped: %zu\n", swapped_count);
}

uint32_t rd_le32(const uint8_t* p) {
    return static_cast<uint32_t>(p[0]) |
           (static_cast<uint32_t>(p[1]) << 8) |
           (static_cast<uint32_t>(p[2]) << 16) |
           (static_cast<uint32_t>(p[3]) << 24);
}

void wr_le32(uint8_t* p, uint32_t v) {
    p[0] = static_cast<uint8_t>(v & 0xFFu);
    p[1] = static_cast<uint8_t>((v >> 8) & 0xFFu);
    p[2] = static_cast<uint8_t>((v >> 16) & 0xFFu);
    p[3] = static_cast<uint8_t>((v >> 24) & 0xFFu);
}

void wr_le16(uint8_t* p, uint16_t v) {
    p[0] = static_cast<uint8_t>(v & 0xFFu);
    p[1] = static_cast<uint8_t>((v >> 8) & 0xFFu);
}

uint16_t crc16_modbus(const uint8_t* data, size_t len) {
    uint16_t crc = 0xFFFFu;
    for (size_t i = 0; i < len; ++i) {
        crc ^= data[i];
        for (int b = 0; b < 8; ++b) {
            if (crc & 1u) crc = static_cast<uint16_t>((crc >> 1) ^ 0xA001u);
            else crc >>= 1;
        }
    }
    return crc;
}

} // namespace

std::string load_saved_language_code(const std::string& base_dir) {
    if (const char* env = std::getenv("FFTA2_LANG")) {
        std::string e(env);
        if (e == "en" || e == "ru" || e == "uk") return e;
    }
    std::ifstream in(base_dir + "/ffta2_lang.cfg");
    std::string code;
    if (in >> code) {
        if (code == "en" || code == "ru" || code == "uk") return code;
    }
    return "ru";
}

void save_language_code(const std::string& base_dir, const std::string& code) {
    std::ofstream out(base_dir + "/ffta2_lang.cfg", std::ios::trunc);
    if (out) out << code << "\n";
}

static bool build_patched_rom_for_code(const std::vector<uint8_t>& orig_rom,
                                       const std::string& base_dir,
                                       const std::string& code,
                                       std::vector<uint8_t>& out_rom,
                                       std::vector<uint8_t>& out_pc_idx,
                                       std::vector<uint8_t>& out_pc_bin,
                                       std::vector<OpSpan>& out_ops) {
    out_ops.clear();
    out_pc_bin.clear();
    if (orig_rom.size() < 0x200) return false;
    const uint32_t fat_off = rd_le32(orig_rom.data() + 0x48);
    const uint32_t fat_size = rd_le32(orig_rom.data() + 0x4C);
    if (fat_off + fat_size > orig_rom.size() || fat_size < 21 * 8) return false;

    const std::string patch_path = base_dir + "/translations/ffta2_" + code + ".ffpatch";
    std::ifstream pf(patch_path, std::ios::binary | std::ios::ate);
    if (!pf.is_open()) {
        if (code == "en") {
            out_rom = orig_rom;
            const uint32_t idx_s = rd_le32(orig_rom.data() + fat_off + 20 * 8);
            const uint32_t idx_e = rd_le32(orig_rom.data() + fat_off + 20 * 8 + 4);
            if (idx_e > idx_s && idx_e <= orig_rom.size()) {
                out_pc_idx.assign(orig_rom.begin() + idx_s, orig_rom.begin() + idx_e);
            }
            return true;
        }
        std::fprintf(stderr, "[ffta2-i18n] Patch not found: %s\n", patch_path.c_str());
        return false;
    }
    const auto psize = static_cast<size_t>(pf.tellg());
    if (psize < 20) return false;
    std::vector<uint8_t> pbuf(psize);
    pf.seekg(0);
    pf.read(reinterpret_cast<char*>(pbuf.data()), static_cast<std::streamsize>(psize));
    if (std::memcmp(pbuf.data(), "FFP1", 4) != 0) return false;

    size_t pos = 4;
    const uint32_t new_idx_size = rd_le32(pbuf.data() + pos); pos += 4;
    const uint32_t new_bin_size = rd_le32(pbuf.data() + pos); pos += 4;
    const uint32_t idx_zlen = rd_le32(pbuf.data() + pos); pos += 4;
    const uint32_t num_ops = rd_le32(pbuf.data() + pos); pos += 4;

    if (pos + idx_zlen > psize || new_idx_size > 1024u * 1024u || new_bin_size > 120u * 1024u * 1024u) {
        return false;
    }

    out_pc_idx.resize(new_idx_size);
    uLongf idx_out = new_idx_size;
    if (uncompress(out_pc_idx.data(), &idx_out, pbuf.data() + pos, idx_zlen) != Z_OK || idx_out != new_idx_size) {
        return false;
    }
    pos += idx_zlen;

    const uint32_t orig_bin_start = rd_le32(orig_rom.data() + fat_off + 19 * 8);
    const uint32_t orig_bin_end = rd_le32(orig_rom.data() + fat_off + 19 * 8 + 4);
    if (orig_bin_end > orig_rom.size() || orig_bin_end < orig_bin_start) return false;
    const uint32_t orig_bin_size = orig_bin_end - orig_bin_start;

    out_pc_bin.assign(new_bin_size, 0);
    out_ops.reserve(num_ops);
    for (uint32_t i = 0; i < num_ops; ++i) {
        if (pos >= psize) return false;
        const uint8_t op = pbuf[pos++];
        if (op == 0) {
            if (pos + 12 > psize) return false;
            const uint32_t dst_off = rd_le32(pbuf.data() + pos); pos += 4;
            const uint32_t src_off = rd_le32(pbuf.data() + pos); pos += 4;
            const uint32_t len = rd_le32(pbuf.data() + pos); pos += 4;
            if (dst_off + len > new_bin_size || src_off + len > orig_bin_size) return false;
            std::memcpy(out_pc_bin.data() + dst_off, orig_rom.data() + orig_bin_start + src_off, len);
            out_ops.push_back({dst_off, len});
        } else if (op == 1) {
            if (pos + 12 > psize) return false;
            const uint32_t dst_off = rd_le32(pbuf.data() + pos); pos += 4;
            const uint32_t raw_len = rd_le32(pbuf.data() + pos); pos += 4;
            const uint32_t z_len = rd_le32(pbuf.data() + pos); pos += 4;
            if (pos + z_len > psize || dst_off + raw_len > new_bin_size) return false;
            uLongf out_len = raw_len;
            if (uncompress(out_pc_bin.data() + dst_off, &out_len, pbuf.data() + pos, z_len) != Z_OK ||
                out_len != raw_len) {
                return false;
            }
            pos += z_len;
            out_ops.push_back({dst_off, raw_len});
        } else {
            return false;
        }
    }

    const uint32_t new_bin_off = 0x08000000u;
    const uint32_t new_idx_off = (new_bin_off + new_bin_size + 0x1FFu) & ~0x1FFu;
    const uint32_t used_end = (new_idx_off + new_idx_size + 0x1FFu) & ~0x1FFu;
    const uint32_t target_rom_size = 0x10000000u;
    if (used_end > target_rom_size) return false;

    out_rom = orig_rom;
    out_rom.resize(target_rom_size, 0xFFu);
    std::memcpy(out_rom.data() + new_bin_off, out_pc_bin.data(), new_bin_size);
    std::memcpy(out_rom.data() + new_idx_off, out_pc_idx.data(), new_idx_size);

    wr_le32(out_rom.data() + fat_off + 19 * 8, new_bin_off);
    wr_le32(out_rom.data() + fat_off + 19 * 8 + 4, new_bin_off + new_bin_size);
    wr_le32(out_rom.data() + fat_off + 20 * 8, new_idx_off);
    wr_le32(out_rom.data() + fat_off + 20 * 8 + 4, new_idx_off + new_idx_size);

    out_rom[0x14] = 0x0Bu;
    wr_le32(out_rom.data() + 0x80, used_end);
    wr_le16(out_rom.data() + 0x15E, crc16_modbus(out_rom.data(), 0x15E));

    std::fprintf(stderr, "[ffta2-i18n] Applied in-memory %s translation patch (%u ops, pc.bin=%u bytes)\n",
                 code.c_str(), num_ops, new_bin_size);
    return true;
}

bool apply_rom_language_patch(std::vector<uint8_t>& rom, const std::string& base_dir) {
    if (rom.size() < 0x200) return false;
    g_orig_rom = rom;

    const std::string code = load_saved_language_code(base_dir);
    if (code == "ru") set_language(Language::Russian);
    else if (code == "uk") set_language(Language::Ukrainian);
    else set_language(Language::English);

    std::vector<uint8_t> patched;
    std::vector<uint8_t> new_idx;
    std::vector<uint8_t> new_bin;
    std::vector<OpSpan>  new_ops;
    if (!build_patched_rom_for_code(g_orig_rom, base_dir, code, patched, new_idx, new_bin, new_ops)) {
        return false;
    }
    rom = std::move(patched);
    g_active_base_dir = base_dir;
    g_active_lang_code = code;
    g_active_pc_idx = std::move(new_idx);
    g_active_pc_bin = std::move(new_bin);
    g_active_ops = std::move(new_ops);
    return true;
}

bool hot_swap_rom_language(const std::string& base_dir, const std::string& code) {
    if (g_orig_rom.size() < 0x200) return false;
    std::vector<uint8_t> patched;
    std::vector<uint8_t> new_idx;
    std::vector<uint8_t> new_bin;
    std::vector<OpSpan>  new_ops;
    if (!build_patched_rom_for_code(g_orig_rom, base_dir, code, patched, new_idx, new_bin, new_ops)) {
        return false;
    }
    nds_io_replace_cartridge_bytes(patched.data(), static_cast<uint32_t>(patched.size()));
    if (!g_active_pc_idx.empty() && !new_idx.empty()) {
        hot_patch_ram_buffers(g_active_pc_idx, new_idx, g_active_pc_bin, g_active_ops, new_bin, new_ops);
    }
    g_active_base_dir = base_dir;
    g_active_lang_code = code;
    g_active_pc_idx = std::move(new_idx);
    g_active_pc_bin = std::move(new_bin);
    g_active_ops = std::move(new_ops);
    return true;
}

void sync_ram_language_after_load() {
    if (g_orig_rom.size() < 0x200 || g_active_pc_idx.empty()) return;
    static const char* kLangs[3] = {"en", "ru", "uk"};
    for (const char* other : kLangs) {
        if (g_active_lang_code == other) continue;
        std::vector<uint8_t> dummy_rom;
        std::vector<uint8_t> other_idx;
        std::vector<uint8_t> other_bin;
        std::vector<OpSpan>  other_ops;
        if (build_patched_rom_for_code(g_orig_rom, g_active_base_dir, other, dummy_rom, other_idx, other_bin, other_ops)) {
            hot_patch_ram_buffers(other_idx, g_active_pc_idx, other_bin, other_ops, g_active_pc_bin, g_active_ops);
        }
    }
}

} // namespace ffta2

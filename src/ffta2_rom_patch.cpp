#include "ffta2_rom_patch.h"
#include "ffta2_i18n.h"

#include <zlib.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>

namespace ffta2 {

namespace {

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

bool apply_rom_language_patch(std::vector<uint8_t>& rom, const std::string& base_dir) {
    if (rom.size() < 0x200) return false;

    const std::string code = load_saved_language_code(base_dir);
    if (code == "ru") set_language(Language::Russian);
    else if (code == "uk") set_language(Language::Ukrainian);
    else set_language(Language::English);

    if (code == "en") {
        std::fprintf(stderr, "[ffta2-i18n] Language: English (original ROM)\n");
        return true;
    }

    const std::string patch_path = base_dir + "/translations/ffta2_" + code + ".ffpatch";
    std::ifstream pf(patch_path, std::ios::binary | std::ios::ate);
    if (!pf.is_open()) {
        std::fprintf(stderr, "[ffta2-i18n] Patch not found: %s (continuing with original ROM text)\n",
                     patch_path.c_str());
        return false;
    }
    const auto psize = static_cast<size_t>(pf.tellg());
    if (psize < 20) return false;
    std::vector<uint8_t> pbuf(psize);
    pf.seekg(0);
    pf.read(reinterpret_cast<char*>(pbuf.data()), static_cast<std::streamsize>(psize));

    if (std::memcmp(pbuf.data(), "FFP1", 4) != 0) {
        std::fprintf(stderr, "[ffta2-i18n] Invalid patch magic in %s\n", patch_path.c_str());
        return false;
    }

    size_t pos = 4;
    const uint32_t new_idx_size = rd_le32(pbuf.data() + pos); pos += 4;
    const uint32_t new_bin_size = rd_le32(pbuf.data() + pos); pos += 4;
    const uint32_t idx_zlen = rd_le32(pbuf.data() + pos); pos += 4;
    const uint32_t num_ops = rd_le32(pbuf.data() + pos); pos += 4;

    if (pos + idx_zlen > psize || new_idx_size > 1024u * 1024u || new_bin_size > 120u * 1024u * 1024u) {
        std::fprintf(stderr, "[ffta2-i18n] Corrupt patch header\n");
        return false;
    }

    // Decompress new pc.idx
    std::vector<uint8_t> new_idx(new_idx_size);
    uLongf idx_out = new_idx_size;
    if (uncompress(new_idx.data(), &idx_out, pbuf.data() + pos, idx_zlen) != Z_OK || idx_out != new_idx_size) {
        std::fprintf(stderr, "[ffta2-i18n] Failed to decompress pc.idx\n");
        return false;
    }
    pos += idx_zlen;

    // Locate original pc.bin (FAT ID 19) and pc.idx (FAT ID 20)
    const uint32_t fat_off = rd_le32(rom.data() + 0x48);
    const uint32_t fat_size = rd_le32(rom.data() + 0x4C);
    if (fat_off + fat_size > rom.size() || fat_size < 21 * 8) return false;

    const uint32_t orig_bin_start = rd_le32(rom.data() + fat_off + 19 * 8);
    const uint32_t orig_bin_end = rd_le32(rom.data() + fat_off + 19 * 8 + 4);
    if (orig_bin_end > rom.size() || orig_bin_end < orig_bin_start) return false;
    const uint32_t orig_bin_size = orig_bin_end - orig_bin_start;

    // Build new pc.bin in memory from untouched slices + zlib-compressed translated slices
    std::vector<uint8_t> new_bin(new_bin_size, 0);
    for (uint32_t i = 0; i < num_ops; ++i) {
        if (pos >= psize) return false;
        const uint8_t op = pbuf[pos++];
        if (op == 0) {
            // Copy untouched slice from original pc.bin
            if (pos + 12 > psize) return false;
            const uint32_t dst_off = rd_le32(pbuf.data() + pos); pos += 4;
            const uint32_t src_off = rd_le32(pbuf.data() + pos); pos += 4;
            const uint32_t len = rd_le32(pbuf.data() + pos); pos += 4;
            if (dst_off + len > new_bin_size || src_off + len > orig_bin_size) return false;
            std::memcpy(new_bin.data() + dst_off, rom.data() + orig_bin_start + src_off, len);
        } else if (op == 1) {
            // Decompress new/translated file into new_bin
            if (pos + 12 > psize) return false;
            const uint32_t dst_off = rd_le32(pbuf.data() + pos); pos += 4;
            const uint32_t raw_len = rd_le32(pbuf.data() + pos); pos += 4;
            const uint32_t z_len = rd_le32(pbuf.data() + pos); pos += 4;
            if (pos + z_len > psize || dst_off + raw_len > new_bin_size) return false;
            uLongf out_len = raw_len;
            if (uncompress(new_bin.data() + dst_off, &out_len, pbuf.data() + pos, z_len) != Z_OK ||
                out_len != raw_len) {
                std::fprintf(stderr, "[ffta2-i18n] Failed to decompress op %u\n", i);
                return false;
            }
            pos += z_len;
        } else {
            return false;
        }
    }

    // Place new pc.bin + new pc.idx at 0x08000000 (expanding cartridge cleanly to 256 MB)
    const uint32_t new_bin_off = 0x08000000u;
    const uint32_t new_idx_off = (new_bin_off + new_bin_size + 0x1FFu) & ~0x1FFu;
    const uint32_t used_end = (new_idx_off + new_idx_size + 0x1FFu) & ~0x1FFu;
    const uint32_t target_rom_size = 0x10000000u; // 256 MB standard NDS cart size
    if (used_end > target_rom_size) return false;

    rom.resize(target_rom_size, 0xFFu);
    std::memcpy(rom.data() + new_bin_off, new_bin.data(), new_bin_size);
    std::memcpy(rom.data() + new_idx_off, new_idx.data(), new_idx_size);

    // Update FAT entries 19 (pc.bin) and 20 (pc.idx)
    wr_le32(rom.data() + fat_off + 19 * 8, new_bin_off);
    wr_le32(rom.data() + fat_off + 19 * 8 + 4, new_bin_off + new_bin_size);
    wr_le32(rom.data() + fat_off + 20 * 8, new_idx_off);
    wr_le32(rom.data() + fat_off + 20 * 8 + 4, new_idx_off + new_idx_size);

    // Update NDS header capacity (0x0B = 256MB), total used ROM size, and header CRC16
    rom[0x14] = 0x0Bu;
    wr_le32(rom.data() + 0x80, used_end);
    wr_le16(rom.data() + 0x15E, crc16_modbus(rom.data(), 0x15E));

    std::fprintf(stderr, "[ffta2-i18n] Applied in-memory %s translation patch (%u ops, pc.bin=%u bytes)\n",
                 code.c_str(), num_ops, new_bin_size);
    return true;
}

} // namespace ffta2

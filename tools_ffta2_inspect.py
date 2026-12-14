import struct
import ndspy.rom

ROM_PATH = r"D:\Games\Emu\NDS\Final Fantasy Tactics A2 - Grimoire of the Rift (US).nds"


def filename_crc(name: str) -> int:
    b = name.encode("utf-8")
    crc = b[0]
    for c in b[1:]:
        crc = (crc * 0x25 + c) & 0xFFFFFFFF
    return crc & 0x3FF


class Ffta2Archive:
    def __init__(self, idx_bytes: bytes, bin_bytes: bytes):
        self.idx = idx_bytes
        self.bin = bin_bytes
        num_ids, _ = struct.unpack_from("<II", idx_bytes, 0)
        pos = 8
        self.table = []
        for _ in range(num_ids):
            a, b, c = struct.unpack_from("<IIB", idx_bytes, pos)
            pos += 9
            self.table.append((a, b))
        self.extra_start = pos
        extra = idx_bytes[pos:]
        self.bottom = {}
        ep = 0
        while ep < len(extra):
            start_off = ep
            cnt = extra[ep]
            ep += 1
            if cnt == 0:
                break
            entries = []
            for i in range(cnt):
                off = struct.unpack_from("<I", extra, ep)[0]
                ep += 4
                if i == 0:
                    sz = 0
                else:
                    sz = struct.unpack_from("<I", extra, ep)[0]
                    ep += 8
                ch = extra[ep]
                ch_pos = extra[ep + 1]
                ep += 3
                entries.append((off * 4, sz * 4, ch, ch_pos))
            self.bottom[start_off] = entries

        self.files = []
        for a, b in self.table:
            if a == 0 and b == 0:
                self.files.append(None)
                continue
            of = (a & 0x3FFFFFF) * 2
            sz = ((a >> 26) + (b & 0xFFFF) * 64) * 4
            if (a & 1) == 1:
                index = (of // 4) - self.extra_start
                lst = []
                for e_off, e_sz, ch, ch_pos in self.bottom[index]:
                    nsz = sz if e_sz == 0 else e_sz
                    lst.append((ch, ch_pos, bin_bytes[e_off:e_off + nsz]))
                self.files.append(("list", lst))
            else:
                self.files.append(("single", bin_bytes[of:of + sz]))

    def get_file(self, name: str):
        fid = filename_crc(name)
        entry = self.files[fid]
        if entry is None:
            return None
        kind, payload = entry
        if kind == "single":
            return payload
        for ch, ch_pos, data in payload:
            if ch_pos < len(name) and ord(name[ch_pos]) == ch:
                return data
        return None


def unpack_idx_pak(idx_bytes: bytes, pak_bytes: bytes):
    num_entries = (len(idx_bytes) - 4) // 6
    out = []
    for i in range(num_entries):
        a1 = struct.unpack_from("<I", idx_bytes, 4 + i * 6)[0]
        ab1 = ((a1 << 5) & 0xFFFFFFFF) >> 8
        if (a1 & 7) != 0:
            if i != num_entries - 1:
                out.append(None)
            continue
        a2 = struct.unpack_from("<I", idx_bytes, 4 + (i + 1) * 6)[0]
        ab2 = ((a2 << 5) & 0xFFFFFFFF) >> 8
        size = (ab2 - ab1) << 2
        offset = ab1 << 2
        out.append(pak_bytes[offset:offset + size])
    return out


DECODE_MAP = {
    0x00: "\r", 0x01: " ",
    **{0x02 + i: chr(ord("A") + i) for i in range(26)},
    **{0x1C + i: chr(ord("a") + i) for i in range(26)},
    0x67: "0", 0x68: "1", 0x69: "2", 0x6A: "3", 0x6B: "4",
    0x6C: "5", 0x6D: "6", 0x6E: "7", 0x6F: "8", 0x70: "9",
    0x71: "~", 0x72: "`", 0x73: "!", 0x74: "?", 0x75: "#", 0x76: "%",
    0x77: "^", 0x78: "&", 0x79: "*", 0x7A: "/", 0x7B: "_", 0x7C: "+",
    0x7D: "=", 0x7E: ",", 0x7F: ".", 0x80: ";", 0x81: ":", 0x82: "¥",
    0x83: "'", 0x84: '"', 0x85: "„", 0x86: "(", 0x87: ")", 0x88: "[",
    0x89: "]", 0x8A: "{", 0x8B: "}", 0x8C: "|", 0x8D: "-", 0x8E: "ー",
    0x8F: "—", 0x90: "«", 0x91: "»", 0x92: "·", 0x93: "¡", 0x94: "¿",
    0x95: "°", 0x98: "♪", 0x99: "↓", 0x9A: "←", 0x9B: "↑", 0x9C: "→",
    0x9D: "™", 0x9E: "®", 0x9F: "©",
    0xA4: "<", 0xA5: ">", 0xA6: "≠", 0xA7: "≤", 0xA8: "≥",
}


def decode_str(data: bytes) -> str:
    res = []
    i = 0
    n = len(data)
    while i < n:
        b = data[i]
        i += 1
        if b == 0x00:
            continue
        if b >= 0xC0:
            p = data[i] if i < n else 0
            i += 1
            if b == 0xC0 and p == 0:
                res.append("\n")
            elif b == 0xC1:
                res.append("\\end\\")
            elif b == 0xC3 and p == 0:
                res.append("\\endPage\\")
            elif b == 0xC8 and p == 0:
                res.append("\\endOption\\")
            else:
                res.append(f"\\c{b:02X}:{p:02X}\\")
        else:
            res.append(DECODE_MAP.get(b, f"<{b:02X}>"))
    return "".join(res)


def main():
    rom = ndspy.rom.NintendoDSRom.fromFile(ROM_PATH)
    pc_idx = rom.getFileByName("master/pc.idx")
    pc_bin = rom.getFileByName("master/pc.bin")
    arc = Ffta2Archive(pc_idx, pc_bin)

    print("=== FONT FILES ===")
    for fn in [
        "menu/font/UseMoji_table.bin",
        "menu/font/UseMoji_image.bin",
        "menu/font/FontWidthTable.bin",
        "menu/font/fontpalette.bin",
    ]:
        d = arc.get_file(fn)
        print(f"  {fn:35s}: {len(d) if d else 'NONE'} bytes")
        if d:
            print(f"    head: {d[:32].hex()}")

    print("\n=== TEXT ARCHIVES ===")
    total_strings = 0
    for label, idx_n, pak_n, is_table in [
        ("JD_message_0", "system/rom/JD_message_rom_0.idx", "system/rom/JD_message_0.pak", True),
        ("ev_msg0", "event/rom/ev_msg0_rom.idx", "event/rom/ev_msg0.pak", True),
        ("JH_questtext_0", "system/rom/JH_questtext_rom_0.idx", "system/rom/JH_questtext_0.pak", False),
        ("JH_uwasatext_0", "system/rom/JH_uwasatext_rom_0.idx", "system/rom/JH_uwasatext_0.pak", False),
        ("JH_freepapermes_0", "system/rom/JH_freepapermes_rom_0.idx", "system/rom/JH_freepapermes_0.pak", False),
    ]:
        idx_d = arc.get_file(idx_n)
        pak_d = arc.get_file(pak_n)
        if not idx_d or not pak_d:
            print(f"  {label}: NOT FOUND")
            continue
        subfiles = unpack_idx_pak(idx_d, pak_d)
        non_empty = [s for s in subfiles if s]
        str_cnt = 0
        samples = []
        for sf in non_empty:
            if is_table:
                if len(sf) < 2:
                    continue
                cnt = struct.unpack_from("<H", sf, 0)[0]
                str_cnt += cnt
                if len(samples) < 3 and cnt > 0:
                    slen, soff, _ = struct.unpack_from("<IIH", sf, 2)
                    samples.append(decode_str(sf[soff:soff + slen])[:70])
            else:
                if len(sf) >= 14:
                    slen = struct.unpack_from("<I", sf, 4)[0]
                    str_cnt += 1
                    if len(samples) < 2:
                        samples.append(decode_str(sf[14:14 + slen])[:70])
        total_strings += str_cnt
        print(f"  {label:20s}: {len(non_empty):4d} subfiles, {str_cnt:6d} strings | samples: {samples[:2]}")
    print(f"TOTAL STRINGS IN GAME: {total_strings}")

    print("\n=== MENU / TITLE GRAPHICS ===")
    for fn in [
        "menu/nc_rom/us/nc_rom.idx",
        "menu/nc_rom/us/nc.pak",
        "menu/nc_rom/us/SubResPos.bin",
        "battle/bt_title/us/Battle_Start_1.obn",
        "battle/bt_title/us/GameOver.obn",
        "battle/bt_title/us/Title_Quest.obn",
    ]:
        d = arc.get_file(fn)
        print(f"  {fn:42s}: {len(d) if d else 'NONE'} bytes")
    nc_idx = arc.get_file("menu/nc_rom/us/nc_rom.idx")
    nc_pak = arc.get_file("menu/nc_rom/us/nc.pak")
    if nc_idx and nc_pak:
        ncs = unpack_idx_pak(nc_idx, nc_pak)
        print(f"  nc.pak subfiles: {len(ncs)} (non-empty: {sum(1 for x in ncs if x)})")


if __name__ == "__main__":
    main()

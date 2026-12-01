import os
import struct
import json
import sys


def read_fstring(buf, pos):
    length = struct.unpack_from("<i", buf, pos)[0]
    pos += 4
    if length == 0:
        return "", pos
    if length > 0:
        s = buf[pos : pos + length - 1].decode("utf-8", errors="replace")
        pos += length
        return s, pos
    else:
        wlen = -length
        s = buf[pos : pos + (wlen - 1) * 2].decode("utf-16-le", errors="replace")
        pos += wlen * 2
        return s, pos


def parse_locres(path):
    with open(path, "rb") as f:
        buf = f.read()
    magic = buf[:16]
    ver = buf[16]
    pos = 17
    str_off = struct.unpack_from("<q", buf, pos)[0]
    pos += 8
    # Read localized string array
    spos = str_off
    str_count = struct.unpack_from("<i", buf, spos)[0]
    spos += 4
    strings = []
    for _ in range(str_count):
        s, spos = read_fstring(buf, spos)
        if ver >= 2:
            spos += 4  # refcount
        strings.append(s)

    if ver >= 2:
        entries_count = struct.unpack_from("<I", buf, pos)[0]
        pos += 4
    ns_count = struct.unpack_from("<I", buf, pos)[0]
    pos += 4
    out = {}
    for _ in range(ns_count):
        if ver >= 2:
            pos += 4  # StrHash
        ns, pos = read_fstring(buf, pos)
        key_count = struct.unpack_from("<I", buf, pos)[0]
        pos += 4
        ns_dict = {}
        for _ in range(key_count):
            if ver >= 2:
                pos += 4  # StrHash
            key, pos = read_fstring(buf, pos)
            src_hash = struct.unpack_from("<I", buf, pos)[0]
            pos += 4
            if ver >= 1:
                str_idx = struct.unpack_from("<i", buf, pos)[0]
                pos += 4
                ns_dict[key] = strings[str_idx] if 0 <= str_idx < len(strings) else ""
        out[ns] = ns_dict
    return out


def parse_uasset_summary(uasset_path):
    with open(uasset_path, "rb") as f:
        buf = f.read()
    pos = 0
    tag, leg_ver, leg_ue3, fv_ue4, fv_lic, custom_cnt = struct.unpack_from("<Iiiiii", buf, pos)
    pos += 24
    for _ in range(custom_cnt):
        pos += 20
    total_header_size = struct.unpack_from("<i", buf, pos)[0]
    pos += 4
    folder_name, pos = read_fstring(buf, pos)
    pkg_flags = struct.unpack_from("<I", buf, pos)[0]
    pos += 4
    name_count, name_offset = struct.unpack_from("<ii", buf, pos)
    pos += 8
    # GatherableTextDataCount/Offset or LocalizationId depending on UE4.26/4.27 unversioned
    # Let's locate name_offset directly!
    npos = name_offset
    names = []
    for _ in range(name_count):
        nm, npos = read_fstring(buf, npos)
        npos += 4  # NonCasePreservingHash + CasePreservingHash (2+2 bytes)
        names.append(nm)
    return {
        "total_header_size": total_header_size,
        "folder_name": folder_name,
        "pkg_flags": hex(pkg_flags),
        "name_count": name_count,
        "name_offset": name_offset,
        "names": names,
        "raw_header": buf[pos:min(name_offset, pos + 128)],
    }


if __name__ == "__main__":
    base = r"D:\GAME\DST\项目资料\临时项目\风云决任务模组\analysis\pak_extract"
    q_loc = parse_locres(os.path.join(base, r"Localization\Quests任务表\zh-Hans\Quests任务表.locres"))
    print("Quests.locres namespaces:", {k: len(v) for k, v in q_loc.items()})
    for ns, d in q_loc.items():
        items = list(d.items())[:15]
        print(f"  NS '{ns}' sample:", items[:8])

    sys_loc = parse_locres(os.path.join(base, r"Localization\系统\zh-Hans\系统.locres"))
    for ns, d in sys_loc.items():
        for k, v in d.items():
            if v in ("未完成", "已完成", "已失败") or "任务" in v:
                if len(v) <= 12:
                    print(f"  SysLoc [{ns}][{k}] = {v}")

    for rel in [
        r"Tables\Quests.uasset",
        r"Tables\QuestTypes.uasset",
        r"PrimeUI\quest\BPMV_PrimeQuest.uasset",
        r"PrimeUI\quest\BPVE_QuestList.uasset",
        r"PrimeUI\quest\BPVE_QuestLine.uasset",
        r"PrimeUI\quest\Detail\BPVE_QuestDetail.uasset",
        r"WorldMapUI\BPMV_JHNeoUIWorldMap3.uasset",
        r"WorldMapUI\BPCMP_CourierStationLayer.uasset",
        r"WorldMapUI\BPCMP_CourierStationItem.uasset",
        r"WorldMapUI\DynamicLocation\BPVE_WorldmapDynamicLocation.uasset",
    ]:
        info = parse_uasset_summary(os.path.join(base, rel))
        print(f"\n=== {rel} (names={info['name_count']}) ===")
        interesting = [n for n in info["names"] if not n.startswith("/Engine/")]
        print(" ", interesting[:80])

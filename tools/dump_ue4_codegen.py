import os
import re
import struct
import json

EXE_PATH = r"D:\GAME\DST\项目资料\临时项目\风云决任务模组\analysis\ida\JH-Win64-Shipping.exe"
OUT_DIR = r"D:\GAME\DST\项目资料\临时项目\风云决任务模组\analysis"

with open(EXE_PATH, "rb") as f:
    data = f.read()

e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
num_sec = struct.unpack_from("<H", data, e_lfanew + 6)[0]
opt_hdr_size = struct.unpack_from("<H", data, e_lfanew + 20)[0]
opt_off = e_lfanew + 24
image_base = struct.unpack_from("<Q", data, opt_off + 24)[0]
sec_off = opt_off + opt_hdr_size
sections = {}
sec_list = []
for i in range(num_sec):
    s = sec_off + i * 40
    name = data[s : s + 8].rstrip(b"\x00").decode("ascii", errors="ignore")
    vsize, rva, raw_size, raw_ptr = struct.unpack_from("<IIII", data, s + 8)
    sections[name] = (rva, vsize, raw_ptr, raw_size)
    sec_list.append((name, rva, vsize, raw_ptr, raw_size))


def va_to_off(va):
    rva = va - image_base
    for _, srva, svsize, rptr, rsize in sec_list:
        if srva <= rva < srva + min(svsize, rsize):
            return rptr + (rva - srva)
    return None


def off_to_va(off):
    for _, srva, svsize, rptr, rsize in sec_list:
        if rptr <= off < rptr + rsize:
            return image_base + srva + (off - rptr)
    return None


def is_text_va(va):
    rva = va - image_base
    trva, tvsize, _, _ = sections[".text"]
    return trva <= rva < trva + tvsize


def is_rdata_va(va):
    rva = va - image_base
    for nm in (".rdata", ".data", "_RDATA"):
        if nm in sections:
            srva, svsize, _, _ = sections[nm]
            if srva <= rva < srva + svsize:
                return True
    return False


def read_ascii(va, max_len=128):
    off = va_to_off(va)
    if off is None or off < 0 or off >= len(data):
        return None
    end = data.find(b"\x00", off, min(len(data), off + max_len))
    if end == -1 or end == off:
        return None
    b = data[off:end]
    if all(32 <= c < 127 for c in b):
        return b.decode("ascii")
    return None


# 1. Dump UE4 Enums: FEnumeratorParam is { const char* NameUTF8; int64 Value; } (16 bytes)
# Notice earlier we saw "ERequirementType::..." or similar in .rdata! Let's search for "::" in ASCII strings!
enum_entries = {}
for m in re.finditer(rb"([A-Za-z0-9_]+)::([A-Za-z0-9_]+)\x00", data):
    ename = m.group(1).decode("ascii")
    vname = m.group(2).decode("ascii")
    str_va = off_to_va(m.start())
    enum_entries.setdefault(ename, []).append((vname, str_va))

print(f"Found {len(enum_entries)} enums with '::' strings")

# For target enums, find pointer to str_va in .rdata to read int64 Value right after it!
rdata_rva, rdata_vsize, rdata_ptr, rdata_raw = sections[".rdata"]
rdata_bytes = data[rdata_ptr : rdata_ptr + rdata_raw]

target_enums = [
    k for k in enum_entries
    if any(w in k for w in ["Quest", "Requirement", "Action", "Trigger", "WorldMap", "CourierStation", "NPC", "Item", "Dialog", "Dlg"])
]

enums_resolved = {}
for ename in sorted(target_enums):
    vals = []
    for vname, sva in enum_entries[ename]:
        packed = struct.pack("<Q", sva)
        idx = rdata_bytes.find(packed)
        val = None
        if idx != -1:
            val = struct.unpack_from("<q", rdata_bytes, idx + 8)[0]
        vals.append((val, vname))
    vals.sort(key=lambda x: (x[0] is None, x[0]))
    enums_resolved[ename] = vals

with open(os.path.join(OUT_DIR, "enums_dump.json"), "w", encoding="utf-8") as wf:
    json.dump(enums_resolved, wf, ensure_ascii=False, indent=2)

for ename in ["EJHNeoUIQuestListCategory", "EQuestClassFlag", "EQuestStep", "ERequirementType", "EActionType", "EJumpQuestStepType", "ENPCQuestStateOnTopName"]:
    if ename in enums_resolved:
        print(f"\n=== {ename} ===")
        for val, vname in enums_resolved[ename]:
            print(f"  {val}: {vname}")

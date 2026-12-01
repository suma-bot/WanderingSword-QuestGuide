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


# In UE4.26/4.27 x64 Shipping:
# FClassFunctionLinkInfo is { UFunction* (*CreateFuncPtr)(); const char* FuncNameUTF8; } (16 bytes)
# And inside UClass::RegisterNativeFunction or StaticRegisterNativesUClassName:
# FNativeFunctionRegistrar is { const char* Name; FNativeFuncPtr Pointer; } (16 bytes)!
# Wait: FNativeNameMapping / FNameNativePtrPair is { const char* NameUTF8; FNativeFuncPtr Pointer; } (16 bytes) in .rdata!
# Let's scan .rdata for arrays of { const char* NameUTF8 (.rdata), FNativeFuncPtr (.text) }!
rdata_rva, rdata_vsize, rdata_ptr, rdata_raw = sections[".rdata"]

native_funcs = []
# Step 8 bytes across .rdata
pos = rdata_ptr
end_pos = rdata_ptr + rdata_raw - 16
while pos < end_pos:
    p_name, p_fn = struct.unpack_from("<QQ", data, pos)
    if is_rdata_va(p_name) and is_text_va(p_fn):
        nm = read_ascii(p_name, 96)
        if nm and re.match(r"^[A-Za-z_][A-Za-z0-9_]{2,90}$", nm):
            # Check if part of a run or valid function entry in .pdata!
            native_funcs.append((off_to_va(pos), nm, p_fn))
    pos += 8

# Validate against .pdata! Every top-level x64 function in .text with stack frame (like UE4 exec* thunks) is in .pdata!
pdata_rva, pdata_vsize, pdata_ptr, pdata_raw = sections[".pdata"]
pdata_starts = {}
for off in range(pdata_ptr, pdata_ptr + pdata_raw, 12):
    begin_rva, end_rva, unwind_rva = struct.unpack_from("<III", data, off)
    if begin_rva == 0:
        continue
    pdata_starts[image_base + begin_rva] = image_base + end_rva

print(f"Total .pdata functions: {len(pdata_starts)}")

# Group consecutive FNameNativePtrPair entries (each pair is 16 bytes, registered per UClass!)
valid_pairs = []
i = 0
# Let's scan 8-byte aligned positions in .rdata for runs of {NameUTF8, execPtr} where execPtr in pdata_starts or 1-insn jmp
def is_valid_exec(va):
    if va in pdata_starts:
        return True
    off = va_to_off(va)
    if off and data[off] in (0xE9, 0x48, 0x40, 0xC3):
        return True
    return False

clusters = []
visited = set()
for pos in range(rdata_ptr, end_pos, 8):
    if pos in visited:
        continue
    p_name, p_fn = struct.unpack_from("<QQ", data, pos)
    if is_rdata_va(p_name) and is_text_va(p_fn) and is_valid_exec(p_fn):
        nm = read_ascii(p_name, 96)
        if nm and re.match(r"^[A-Za-z_][A-Za-z0-9_]{1,90}$", nm):
            run = []
            cur = pos
            while cur < end_pos:
                pn, pf = struct.unpack_from("<QQ", data, cur)
                if is_rdata_va(pn) and is_text_va(pf) and is_valid_exec(pf):
                    s = read_ascii(pn, 96)
                    if s and re.match(r"^[A-Za-z_][A-Za-z0-9_]{1,90}$", s):
                        run.append((s, hex(pf), hex(pdata_starts.get(pf, pf + 32))))
                        visited.add(cur)
                        visited.add(cur + 8)
                        cur += 16
                        continue
                break
            if run:
                clusters.append((hex(off_to_va(pos)), run))

print(f"Found {len(clusters)} native UFunction tables!")

# Also find xrefs in .text to UTF-16 class names (like L"UQuestManager" + 2 = L"QuestManager") to map each UClass to its StaticRegisterNatives!
target_classes = [
    "UQuestManager",
    "UQuestResManager",
    "UQuestFuncLib",
    "UQuestInfo",
    "UQuestSystem",
    "UDomainUtil_Quest",
    "UGlobalTriggerManager",
    "UGlobalTriggerResManager",
    "UManagerFuncLib",
    "UNPCFuncLib",
    "UNPCManager",
    "UJHNeoUIQuestVM",
    "UJHNeoUIQuestView",
    "UJHNeoUIQuestList",
    "UJHNeoUIQuestLine",
    "UJHNeoUIQuestDetailVE",
    "UJHNeoUIQuestStep",
    "UJHNeoUIQuestStepProg",
    "UJHNeoUIHUDQuestVE",
    "UJHNeoUIPrimeModuleVM",
    "UJHNeoUIWorldMapVM",
    "UJHNeoUIWorldMapView",
    "UJHNeoUIWorldMapViewBase",
    "UJHNeoUIWorldMapLayerBase",
    "UJHNeoUIWorldMapLayer_CourierStation",
    "UJHNeoUIWorldMapLayer_CourierStationItem",
    "UJHNeoUIWorldMapLayer_DynamicLocation",
    "UJHNeoUIWorldMap_DynamicLocation",
    "UNeoUIUniversalModuleVMBase",
    "UNeoUIUniversalModuleViewBase",
    "UNeoUIBaseVM",
]

# Dump clusters that contain any interesting method names
interesting_clusters = []
for c_va, run in clusters:
    names_concat = " ".join(x[0] for x in run)
    if any(k in names_concat for k in ["Quest", "WorldMap", "CourierStation", "GlobalTrigger", "Requirement", "Friendliness", "Tab", "Category", "Track", "ListItem", "Fold", "Detail", "SubModule", "RootData"]):
        interesting_clusters.append({"table_va": c_va, "funcs": run})

with open(os.path.join(OUT_DIR, "ufunc_clusters.json"), "w", encoding="utf-8") as wf:
    json.dump(interesting_clusters, wf, ensure_ascii=False, indent=2)

print(f"Saved {len(interesting_clusters)} interesting UFunction clusters to ufunc_clusters.json")
for c in interesting_clusters[:40]:
    print(f"\nCluster @ {c['table_va']} ({len(c['funcs'])} funcs):")
    for fn_name, fn_va, fn_end in c["funcs"][:25]:
        print(f"  {fn_name}: {fn_va}")

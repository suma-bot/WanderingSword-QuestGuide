import os, sys, struct, bisect

os.environ["IDADIR"] = r"D:\TOOLS\IDA"
os.add_dll_directory(r"D:\TOOLS\IDA")
sys.path.insert(0, r"D:\TOOLS\IDA\idalib\python")
sys.path.insert(0, r"D:\TOOLS\IDA\python")

import idapro

EXE_PATH = r"D:\GAME\DST\项目资料\临时项目\风云决任务模组\analysis\ida\JH-Win64-Shipping.exe"
I64_PATH = EXE_PATH + ".i64"
OUT_CPP = r"D:\GAME\DST\项目资料\临时项目\风云决任务模组\analysis\ida_decompiled_switches.cpp"

with open(EXE_PATH, "rb") as f:
    pe_data = f.read()

e_lfanew = struct.unpack_from("<I", pe_data, 0x3C)[0]
num_sec = struct.unpack_from("<H", pe_data, e_lfanew + 6)[0]
opt_hdr_size = struct.unpack_from("<H", pe_data, e_lfanew + 20)[0]
opt_off = e_lfanew + 24
image_base = struct.unpack_from("<Q", pe_data, opt_off + 24)[0]
sec_off = opt_off + opt_hdr_size
pdata_ptr = pdata_raw = 0
for i in range(num_sec):
    s = sec_off + i * 40
    name = pe_data[s : s + 8].rstrip(b"\x00").decode("ascii", errors="ignore")
    vsize, rva, raw_size, raw_ptr = struct.unpack_from("<IIII", pe_data, s + 8)
    if name == ".pdata":
        pdata_ptr, pdata_raw = raw_ptr, raw_size

pdata_funcs = []
for off in range(pdata_ptr, pdata_ptr + pdata_raw, 12):
    b_rva, e_rva, _ = struct.unpack_from("<III", pe_data, off)
    if b_rva:
        pdata_funcs.append((image_base + b_rva, image_base + e_rva))
pdata_funcs.sort()
pdata_starts = [x[0] for x in pdata_funcs]

def find_enclosing_func(ea):
    idx = bisect.bisect_right(pdata_starts, ea) - 1
    if idx >= 0:
        s_va, e_va = pdata_funcs[idx]
        if s_va <= ea < e_va:
            return s_va, e_va
    return ea, ea + 0x40

idapro.open_database(I64_PATH, run_auto_analysis=False)
import ida_funcs, ida_hexrays, ida_ua, ida_bytes, ida_auto, ida_nalt

ida_auto.enable_auto(False)
assert ida_hexrays.init_hexrays_plugin()

def find_jtab_targets(s_va, e_va):
    extra = []
    cur = s_va
    while cur < e_va - 7:
        ida_nalt.del_switch_info(cur)
        b0 = ida_bytes.get_byte(cur)
        op_off = cur + (1 if 0x40 <= b0 <= 0x4F else 0)
        if ida_bytes.get_byte(op_off) == 0x8B:
            modrm = ida_bytes.get_byte(op_off + 1)
            sib = ida_bytes.get_byte(op_off + 2)
            if (modrm & 0xC7) == 0x84 and (sib & 0xC0) == 0x80:
                disp32 = struct.unpack("<I", ida_bytes.get_bytes(op_off + 3, 4))[0]
                jtab_va = image_base + disp32
                if s_va <= jtab_va < 0x145500000:
                    for k in range(256):
                        raw = ida_bytes.get_bytes(jtab_va + k * 4, 4)
                        if not raw or len(raw) < 4:
                            break
                        tva = image_base + struct.unpack("<I", raw)[0]
                        if s_va <= tva < e_va:
                            extra.append(tva)
                        else:
                            break
        cur += 1
    return extra

def clean_and_decompile(ea, label):
    s_va, e_va = find_enclosing_func(ea)
    ida_funcs.del_func(s_va)
    for p in range(s_va, e_va):
        ida_nalt.del_switch_info(p)
    ida_bytes.del_items(s_va, ida_bytes.DELIT_SIMPLE, e_va - s_va)
    extra = find_jtab_targets(s_va, e_va)
    q = [s_va] + extra
    visited = set()
    while q:
        cur = q.pop()
        while s_va <= cur < e_va and cur not in visited:
            visited.add(cur)
            ilen = ida_ua.create_insn(cur)
            if ilen <= 0:
                break
            insn = ida_ua.insn_t()
            ida_ua.decode_insn(insn, cur)
            for op in insn.ops:
                if op.type == ida_ua.o_void:
                    break
                if op.type in (ida_ua.o_near, ida_ua.o_far):
                    if s_va <= op.addr < e_va and op.addr not in visited:
                        q.append(op.addr)
            b0 = ida_bytes.get_byte(cur)
            b1 = ida_bytes.get_byte(cur + 1)
            if b0 in (0xC3, 0xCB, 0xE9, 0xEB, 0xCC):
                break
            if b0 == 0xFF and 0xE0 <= b1 <= 0xE7:
                break
            if b0 == 0x41 and b1 == 0xFF and 0xE0 <= ida_bytes.get_byte(cur + 2) <= 0xE7:
                break
            cur += ilen
    ida_funcs.add_func(s_va, e_va)
    # Also let IDA's built-in jump table analyzer analyze just the indirect jmp instructions inside [s_va, e_va)!
    for p in range(s_va, e_va):
        b0 = ida_bytes.get_byte(p)
        b1 = ida_bytes.get_byte(p + 1)
        if (b0 == 0xFF and 0xE0 <= b1 <= 0xE7) or (b0 == 0x41 and b1 == 0xFF and 0xE0 <= ida_bytes.get_byte(p + 2) <= 0xE7):
            ida_ua.create_insn(p)
    try:
        cfunc = ida_hexrays.decompile(s_va)
        return f"// === {label} @ {hex(s_va)} .. {hex(e_va)} (extra={len(extra)}) ===\n{cfunc}\n"
    except Exception as ex:
        return f"// === {label} @ {hex(s_va)} ERROR: {ex} ===\n"

# Also dump WorldMapViewBase vtable at off_144476F40 and off_144477780 around +2032 (vt[254])!
vt_worldmap = 0x144477780
vt_worldmap_base = 0x144476F40
extra_vt = []
for idx in range(220, 270):
    fp1 = ida_bytes.get_qword(vt_worldmap + idx * 8)
    fp2 = ida_bytes.get_qword(vt_worldmap_base + idx * 8)
    extra_vt.append((f"WorldMapView::vt[{idx}](+{idx*8})", fp1))
    if fp2 != fp1:
        extra_vt.append((f"WorldMapViewBase::vt[{idx}](+{idx*8})", fp2))

funcs = [
    ("CheckRequirement_Impl", 0x140F7D5B0),
    ("FormatRequirementText", 0x140F88A70),
    ("QuestVM_BuildUnfinished", 0x1410CF940),
    ("QuestVM_BuildFinished", 0x1410CF4E0),
    ("QuestVM_BuildFailed", 0x1410CF080),
    ("QuestVM_BuildEntryJSON_1410ACFD0", 0x1410ACFD0),
    ("QuestVM_BuildList_1410D7B20", 0x1410D7B20),
    ("WorldMap_Init_14113C930", 0x14113C930),
    ("WorldMap_141135F50", 0x141135F50),
] + extra_vt

out = []
seen = set()
for lbl, ea in funcs:
    s_va, _ = find_enclosing_func(ea)
    if s_va in seen and "vt[" not in lbl:
        continue
    seen.add(s_va)
    out.append(clean_and_decompile(ea, lbl))

# Also dump the exact raw switch mapping for CheckRequirement_Impl (0x140F7D5B0) directly from the jump & value tables in PE!
s_va, e_va = find_enclosing_func(0x140F7D5B0)
out.append("// === RAW JUMP TABLE FOR CheckRequirement_Impl ===")
cur = s_va
while cur < e_va - 7:
    b0 = ida_bytes.get_byte(cur)
    op_off = cur + (1 if 0x40 <= b0 <= 0x4F else 0)
    if ida_bytes.get_byte(op_off) == 0x8B and (ida_bytes.get_byte(op_off + 1) & 0xC7) == 0x84 and (ida_bytes.get_byte(op_off + 2) & 0xC0) == 0x80:
        disp32 = struct.unpack("<I", ida_bytes.get_bytes(op_off + 3, 4))[0]
        jtab_va = image_base + disp32
        if s_va <= jtab_va < 0x145500000:
            out.append(f"// Jump table at {hex(jtab_va)} (insn at {hex(cur)}):")
            jtargets = []
            for k in range(100):
                tva = image_base + struct.unpack("<I", ida_bytes.get_bytes(jtab_va + k * 4, 4))[0]
                if s_va <= tva < e_va:
                    jtargets.append(tva)
                    out.append(f"//   jtab[{k}] = {hex(tva)}")
                else:
                    break
            # Check indirect byte table right after jtab_va
            vtab_va = jtab_va + len(jtargets) * 4
            out.append(f"// Possible byte index table at {hex(vtab_va)}:")
            for vk in range(72):
                vb = ida_bytes.get_byte(vtab_va + vk)
                t_str = hex(jtargets[vb]) if vb < len(jtargets) else f"idx_{vb}"
                out.append(f"//   val[{vk}] -> jtab[{vb}] ({t_str})")
    cur += 1

with open(OUT_CPP, "w", encoding="utf-8") as wf:
    wf.write("\n".join(out))
print("Saved", OUT_CPP)
idapro.close_database(save=False)

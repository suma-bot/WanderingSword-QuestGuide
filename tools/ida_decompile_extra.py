import os
import sys
import json
import struct
import bisect

os.environ["IDADIR"] = r"D:\TOOLS\IDA"
os.add_dll_directory(r"D:\TOOLS\IDA")
sys.path.insert(0, r"D:\TOOLS\IDA\idalib\python")
sys.path.insert(0, r"D:\TOOLS\IDA\python")

import idapro

EXE_PATH = r"D:\GAME\DST\项目资料\临时项目\风云决任务模组\analysis\ida\JH-Win64-Shipping.exe"
I64_PATH = EXE_PATH + ".i64"
UFUNC_JSON = r"D:\GAME\DST\项目资料\临时项目\风云决任务模组\analysis\ufunc_clusters.json"
OUT_CPP = r"D:\GAME\DST\项目资料\临时项目\风云决任务模组\analysis\ida_decompiled_extra.cpp"

IMAGE_BASE = 0x140000000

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


db_to_open = I64_PATH if os.path.exists(I64_PATH) else EXE_PATH
print(f"Opening {db_to_open}...")
idapro.open_database(db_to_open, run_auto_analysis=False)

import ida_funcs
import ida_hexrays
import ida_ua
import ida_bytes
import ida_auto
import ida_nalt
import ida_xref

ida_auto.enable_auto(False)
assert ida_hexrays.init_hexrays_plugin()
print("Hex-Rays ready!")


def detect_and_apply_msvc_switches(s_va, e_va):
    """
    Scan instructions in [s_va, e_va) for x64 MSVC switch pattern:
      mov reg32, ds:disp32[imgbase_reg + idx_reg*4]
      add reg64, imgbase_reg
      jmp reg64
    Read the 32-bit RVA jump table at (IMAGE_BASE + disp32), register switch_info_t,
    and return all target VAs inside [s_va, e_va).
    """
    extra_targets = []
    cur = s_va
    while cur < e_va - 7:
        # Look for jmp reg64: FF E0..E7 or 41 FF E0..E7
        b0 = ida_bytes.get_byte(cur)
        jmp_ea = None
        jmp_len = 0
        if b0 == 0xFF and 0xE0 <= ida_bytes.get_byte(cur + 1) <= 0xE7:
            jmp_ea = cur
            jmp_len = 2
        elif b0 == 0x41 and ida_bytes.get_byte(cur + 1) == 0xFF and 0xE0 <= ida_bytes.get_byte(cur + 2) <= 0xE7:
            jmp_ea = cur
            jmp_len = 3

        if jmp_ea is not None:
            # Scan backwards up to 24 bytes for SIB scale=4 disp32 load: 8B /r with SIB (scale=2 -> 0x80..0xBF)
            window_start = max(s_va, jmp_ea - 28)
            for p in range(window_start, jmp_ea - 6):
                # Optional REX prefix (0x40..0x4F) followed by 0x8B, modrm (mod=2 -> 0x80..0xBF, rm=4 -> SIB), sib (scale=2 -> 0x80..0xBF)
                op_off = p
                rex = 0
                bp = ida_bytes.get_byte(p)
                if 0x40 <= bp <= 0x4F:
                    rex = bp
                    op_off = p + 1
                if ida_bytes.get_byte(op_off) == 0x8B:
                    modrm = ida_bytes.get_byte(op_off + 1)
                    sib = ida_bytes.get_byte(op_off + 2)
                    if (modrm & 0xC7) == 0x84 and (sib & 0xC0) == 0x80:
                        disp32 = struct.unpack("<I", ida_bytes.get_bytes(op_off + 3, 4))[0]
                        jtab_va = IMAGE_BASE + disp32
                        if s_va <= jtab_va < 0x145500000:
                            # Read consecutive RVAs from jtab_va that point inside [s_va, e_va)
                            cases = []
                            for k in range(256):
                                raw = ida_bytes.get_bytes(jtab_va + k * 4, 4)
                                if not raw or len(raw) < 4:
                                    break
                                rva = struct.unpack("<I", raw)[0]
                                tva = IMAGE_BASE + rva
                                if s_va <= tva < e_va:
                                    cases.append(tva)
                                else:
                                    break
                            if len(cases) >= 2:
                                extra_targets.extend(cases)
                                si = ida_nalt.switch_info_t()
                                si.flags = ida_nalt.SWI_J32 | ida_nalt.SWI_ELBASE
                                si.jumps = jtab_va
                                si.elbase = IMAGE_BASE
                                si.ncases = len(cases)
                                si.lowcase = 0
                                si.startea = p
                                si.set_jtable_element_size(4)
                                vtab_va = jtab_va + len(cases) * 4
                                for vp in range(max(s_va, p - 32), p):
                                    vop = vp + (1 if 0x40 <= ida_bytes.get_byte(vp) <= 0x4F else 0)
                                    if ida_bytes.get_byte(vop) == 0x0F and ida_bytes.get_byte(vop + 1) == 0xB6:
                                        vmod = ida_bytes.get_byte(vop + 2)
                                        if (vmod & 0xC7) == 0x84:
                                            vdisp = struct.unpack("<I", ida_bytes.get_bytes(vop + 4, 4))[0]
                                            cand_vtab = IMAGE_BASE + vdisp
                                            if abs(cand_vtab - vtab_va) <= 64:
                                                vcnt = 0
                                                for vk in range(256):
                                                    vb = ida_bytes.get_byte(cand_vtab + vk)
                                                    if vb < len(cases):
                                                        vcnt += 1
                                                    else:
                                                        break
                                                if vcnt >= len(cases):
                                                    si.flags |= ida_nalt.SWI_INDIRECT
                                                    si.values = cand_vtab
                                                    si.set_vtable_element_size(1)
                                                    si.ncases = vcnt
                                                    si.jcases = len(cases)
                                                    si.startea = vp
                                                    break
                                try:
                                    ida_nalt.set_switch_info(jmp_ea, si)
                                    ida_xref.create_switch_xrefs(jmp_ea, si)
                                except Exception as ex:
                                    print(f"Switch info note at {hex(jmp_ea)}: {ex}")
                                break
        cur += 1
    return extra_targets


def make_code_in_func(s_va, e_va):
    ida_funcs.del_func(s_va)
    ida_bytes.del_items(s_va, ida_bytes.DELIT_SIMPLE, e_va - s_va)
    extra = detect_and_apply_msvc_switches(s_va, e_va)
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
    # Re-apply switch xrefs after instructions exist!
    detect_and_apply_msvc_switches(s_va, e_va)
    ida_funcs.add_func(s_va, e_va)


def decompile_func(ea, label="", depth=1, seen=None, out_lines=None, scan_vt_max=300):
    if seen is None:
        seen = set()
    if out_lines is None:
        out_lines = []
    s_va, e_va = find_enclosing_func(ea)
    if s_va in seen:
        return out_lines
    seen.add(s_va)

    make_code_in_func(s_va, e_va)
    try:
        cfunc = ida_hexrays.decompile(s_va)
        code = str(cfunc)
    except Exception as e:
        code = f"// Decompile error at {hex(s_va)}: {e}"

    out_lines.append("// ============================================================================")
    out_lines.append(f"// {label} @ {hex(s_va)} .. {hex(e_va)}")
    out_lines.append("// ============================================================================")
    out_lines.append(code)
    out_lines.append("")

    if depth > 0:
        cur = s_va
        callees = []
        while cur < e_va:
            insn = ida_ua.insn_t()
            ilen = ida_ua.decode_insn(insn, cur)
            if ilen <= 0:
                cur += 1
                continue
            b0 = ida_bytes.get_byte(cur)
            if b0 in (0xE8, 0xE9) and ilen == 5:
                rel = struct.unpack("<i", ida_bytes.get_bytes(cur + 1, 4))[0]
                target = (cur + 5 + rel) & 0xFFFFFFFFFFFFFFFF
                if 0x140F00000 <= target <= 0x141450000:
                    callees.append(("call", target))
            b012 = ida_bytes.get_bytes(cur, 3)
            if b012 and len(b012) == 3 and b012[0] in (0x48, 0x4C) and b012[1] == 0x8D and (b012[2] & 0xC7) == 0x05:
                rel = struct.unpack("<i", ida_bytes.get_bytes(cur + 3, 4))[0]
                target = (cur + 7 + rel) & 0xFFFFFFFFFFFFFFFF
                if 0x140F00000 <= target <= 0x141450000:
                    callees.append(("lea_fn", target))
                elif 0x143FF0000 <= target <= 0x145400000:
                    q0 = ida_bytes.get_qword(target)
                    q1 = ida_bytes.get_qword(target + 8)
                    if 0x140800000 <= q0 <= 0x143EE0000 and 0x140800000 <= q1 <= 0x143EE0000:
                        for vt_idx in range(scan_vt_max):
                            fp = ida_bytes.get_qword(target + vt_idx * 8)
                            if not (0x140800000 <= fp <= 0x143EE0000):
                                break
                            if 0x140F00000 <= fp <= 0x141270000 or 0x1413A0000 <= fp <= 0x141450000:
                                callees.append((f"vt[{vt_idx}](+{vt_idx*8})", fp))
            cur += ilen
        for tag_c, callee in callees[:80]:
            decompile_func(callee, f"{label} -> {tag_c}", depth - 1, seen, out_lines, scan_vt_max)
    return out_lines


targets = [
    ("CheckRequirement_Impl_FULL", 0x140F7D5B0, 0),
    ("FormatRequirementText_FULL", 0x140F88A70, 0),
    ("QuestVM_BuildUnfinished", 0x1410CF940, 2),
    ("QuestVM_BuildFinished", 0x1410CF4E0, 1),
    ("QuestVM_BuildFailed", 0x1410CF080, 1),
    ("QuestVM_BuildList_1410D7520", 0x1410D7520, 2),
    ("QuestVM_BuildList_1410D7B20", 0x1410D7B20, 2),
    ("WorldMap_Zoom_14113B020", 0x14113B020, 2),
    ("WorldMap_Pan_141123730", 0x141123730, 2),
    ("WorldMap_Drag_1411243E0", 0x1411243E0, 2),
    ("WorldMap_14112FCA0", 0x14112FCA0, 2),
    # Constructors / StaticClasses with scan_vt_max=300 so vt[120..299] (+960..+2392) are all decompiled!
    ("UJHNeoUIQuestView::GetPrivateStaticClass_FullVT", 0x141320FBD, 3),
    ("UJHNeoUIQuestList::GetPrivateStaticClass_FullVT", 0x14132092D, 3),
    ("UJHNeoUIQuestLine::GetPrivateStaticClass_FullVT", 0x14132060D, 3),
    ("UJHNeoUIQuestDetailVE::GetPrivateStaticClass_FullVT", 0x14131FDED, 3),
    ("UJHNeoUIQuestStep::GetPrivateStaticClass_FullVT", 0x14131FCED, 3),
    ("UJHNeoUIWorldMapView::GetPrivateStaticClass_FullVT", 0x141341BED, 3),
    ("UJHNeoUIWorldMapViewBase::GetPrivateStaticClass_FullVT", 0x141341B2D, 3),
    ("UJHNeoUIWorldMap_DynamicLocation::GetPrivateStaticClass_FullVT", 0x14134109D, 3),
]

# Also add Quest/WorldMap/GlobalTrigger UFunctions from ufunc_clusters.json
with open(UFUNC_JSON, encoding="utf-8") as f:
    clusters = json.load(f)

wanted_fn_substrings = [
    "HandleTabShow",
    "HandleListItem",
    "Track",
    "Category",
    "QuestList",
    "QuestLine",
    "QuestDetail",
    "UpdateTitle",
    "WorldMap",
    "DynamicLocation",
    "CourierStation",
    "SyncPos",
    "GlobalTrigger",
]
for c in clusters:
    for fn_name, fn_va_str, _ in c["funcs"]:
        if any(w in fn_name for w in wanted_fn_substrings):
            targets.append((f"UFunc::{fn_name}", int(fn_va_str, 16), 2))

seen = set()
lines = []
for lbl, va, depth in targets:
    decompile_func(va, lbl, depth=depth, seen=seen, out_lines=lines, scan_vt_max=300)

with open(OUT_CPP, "w", encoding="utf-8") as wf:
    wf.write("\n".join(lines))

print(f"Done! Decompiled {len(seen)} functions -> {OUT_CPP} ({len(lines)} lines)")
idapro.close_database(save=True)

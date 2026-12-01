import os
import sys
import struct
import bisect

os.environ["IDADIR"] = r"D:\TOOLS\IDA"
os.add_dll_directory(r"D:\TOOLS\IDA")
sys.path.insert(0, r"D:\TOOLS\IDA\idalib\python")
sys.path.insert(0, r"D:\TOOLS\IDA\python")

import idapro

EXE_PATH = r"D:\GAME\DST\项目资料\临时项目\风云决任务模组\analysis\ida\JH-Win64-Shipping.exe"
OUT_CPP = r"D:\GAME\DST\项目资料\临时项目\风云决任务模组\analysis\ida_decompiled_core.cpp"

# Remove any half-written .id0/.id1/.i64 lock files from killed task so open_database starts clean in 3s
for ext in (".id0", ".id1", ".id2", ".nam", ".til", ".i64"):
    p = EXE_PATH + ext
    if os.path.exists(p):
        try:
            os.remove(p)
        except OSError:
            pass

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


print("Opening PE in IDA with auto-analysis OFF...")
idapro.open_database(EXE_PATH, run_auto_analysis=False)

import ida_funcs
import ida_hexrays
import ida_ua
import ida_bytes
import ida_auto
import ida_xref

ida_auto.enable_auto(False)
assert ida_hexrays.init_hexrays_plugin()
print("Hex-Rays ready!")


def make_code_in_func(s_va, e_va):
    # Linear + queue-based instruction creation strictly within [s_va, e_va)
    ida_bytes.del_items(s_va, ida_bytes.DELIT_SIMPLE, e_va - s_va)
    q = [s_va]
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
            # Check operands for near code jumps within [s_va, e_va)
            for op in insn.ops:
                if op.type == ida_ua.o_void:
                    break
                if op.type in (ida_ua.o_near, ida_ua.o_far):
                    if s_va <= op.addr < e_va and op.addr not in visited:
                        q.append(op.addr)
            # Stop linear fallthrough after unconditional jmp or ret
            b0 = ida_bytes.get_byte(cur)
            if b0 in (0xC3, 0xCB, 0xE9, 0xEB, 0xCC):
                break
            cur += ilen
    ida_funcs.add_func(s_va, e_va)


def decompile_tree(ea, label="", depth=1, seen=None, out_lines=None):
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
                    # Check if vtable in .rdata (array of .text function pointers!)
                    q0 = ida_bytes.get_qword(target)
                    q1 = ida_bytes.get_qword(target + 8)
                    if 0x140800000 <= q0 <= 0x143EE0000 and 0x140800000 <= q1 <= 0x143EE0000:
                        # Scan vtable entries that lie in JH code (0x140f00000 .. 0x141450000)!
                        for vt_idx in range(120):
                            fp = ida_bytes.get_qword(target + vt_idx * 8)
                            if not (0x140800000 <= fp <= 0x143EE0000):
                                break
                            if 0x140F00000 <= fp <= 0x141270000 or 0x1413A0000 <= fp <= 0x141450000:
                                callees.append((f"vt[{vt_idx}]", fp))
            cur += ilen
        for tag_c, callee in callees[:40]:
            decompile_tree(callee, f"{label} -> {tag_c}", depth - 1, seen, out_lines)
    return out_lines


targets = [
    ("CheckRequirement_Impl", 0x140F7D5B0, 1),
    ("GetQuestStep_Impl", 0x140F89B20, 1),
    ("UQuestManager::execCanRequest", 0x14136EFD0, 2),
    ("UQuestManager::execFindRequestQuestInfoByNPCId", 0x14136F6E0, 2),
    ("UQuestManager::execGetQuestStep", 0x1413702D0, 2),
    ("UQuestManager::execHasQuest", 0x141370560, 2),
    ("UQuestManager::execRequestQuest", 0x141370A60, 2),
    ("UQuestManager::execFinishQuest", 0x14136F7F0, 2),
    ("UQuestManager::execFailQuest", 0x14136F630, 2),
    ("UQuestInfo::execCanRequest", 0x14136EF30, 2),
    ("UQuestInfo::execCanFinish", 0x14136EE90, 2),
    ("UQuestInfo::execGetDescription", 0x14136FA70, 2),
    ("UNPCFuncLib::execGetNPCLocationMapName", 0x14135F460, 2),
    ("UJHNeoUIQuestVM::GetPrivateStaticClass", 0x14131EDAD, 3),
    ("UJHNeoUIQuestVM::execHandleListItemClicked", 0x141323DF0, 2),
    ("UJHNeoUIQuestVM::execHandleTeamInfoChange", 0x141324150, 2),
    ("UJHNeoUIQuestView::GetPrivateStaticClass", 0x141320FBD, 3),
    ("UJHNeoUIQuestView::execGetCurrentList", 0x1413239E0, 2),
    ("UJHNeoUIQuestView::execGotoDefaultTabDirectlyAndFocusFirstItem", 0x141323AD0, 2),
    ("UJHNeoUIQuestView::execHandleTabShow_Unfinished", 0x141324130, 2),
    ("UJHNeoUIQuestList::GetPrivateStaticClass", 0x14132092D, 3),
    ("UJHNeoUIQuestLine::GetPrivateStaticClass", 0x14132060D, 3),
    ("UJHNeoUIQuestDetailVE::GetPrivateStaticClass", 0x14131FDED, 3),
    ("UJHNeoUIQuestStep::GetPrivateStaticClass", 0x14131FCED, 3),
    ("UJHNeoUIWorldMapVM::GetPrivateStaticClass", 0x141341FDD, 3),
    ("UJHNeoUIWorldMapView::GetPrivateStaticClass", 0x141341BED, 3),
    ("UJHNeoUIWorldMapViewBase::GetPrivateStaticClass", 0x141341B2D, 3),
    ("UJHNeoUIWorldMapViewBase::execSyncPosWithPlayerPos", 0x141344E20, 2),
    ("UJHNeoUIWorldMap_DynamicLocation::GetPrivateStaticClass", 0x14134109D, 3),
    ("UGlobalTriggerManager::GetPrivateStaticClass", 0x14128620D, 3),
]

seen = set()
lines = []
for lbl, va, depth in targets:
    decompile_tree(va, lbl, depth=depth, seen=seen, out_lines=lines)

with open(OUT_CPP, "w", encoding="utf-8") as wf:
    wf.write("\n".join(lines))

print(f"Done! Decompiled {len(seen)} functions -> {OUT_CPP} ({len(lines)} lines)")
idapro.close_database(save=True)

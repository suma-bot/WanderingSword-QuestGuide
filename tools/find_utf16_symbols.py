import os
import re
import struct
import sys

EXE_PATH = r"D:\GAME\DST\项目资料\临时项目\风云决任务模组\analysis\ida\JH-Win64-Shipping.exe"

with open(EXE_PATH, "rb") as f:
    data = f.read()

e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
num_sec = struct.unpack_from("<H", data, e_lfanew + 6)[0]
opt_hdr_size = struct.unpack_from("<H", data, e_lfanew + 20)[0]
opt_off = e_lfanew + 24
image_base = struct.unpack_from("<Q", data, opt_off + 24)[0]
sec_off = opt_off + opt_hdr_size
sections = []
for i in range(num_sec):
    s = sec_off + i * 40
    name = data[s : s + 8].rstrip(b"\x00").decode("ascii", errors="ignore")
    vsize, rva, raw_size, raw_ptr = struct.unpack_from("<IIII", data, s + 8)
    sections.append((name, rva, vsize, raw_ptr, raw_size))


def off_to_va(off):
    for _, srva, svsize, rptr, rsize in sections:
        if rptr <= off < rptr + rsize:
            return image_base + srva + (off - rptr)
    return None


def va_to_off(va):
    rva = va - image_base
    for _, srva, svsize, rptr, rsize in sections:
        if srva <= rva < srva + min(svsize, rsize):
            return rptr + (rva - srva)
    return None


# Find UTF-16LE strings mentioning Quest, WorldMap, Trigger, Requirement, Condition
w_pat = re.compile(rb"(?:[A-Za-z0-9_:/\.]\x00){5,120}\x00\x00")
matches = {}
for m in w_pat.finditer(data):
    s = m.group(0)[:-2].decode("utf-16-le", errors="ignore")
    if any(k in s for k in ["Quest", "WorldMap", "GlobalTrigger", "ManagerFuncLib", "Requirement", "EAction", "ERequirement"]):
        matches.setdefault(s, []).append(hex(off_to_va(m.start()) or 0))

print(f"Matched {len(matches)} UTF-16 strings:")
for s in sorted(matches):
    if len(s) < 90:
        print(f"  {s} @ {matches[s][0]}")

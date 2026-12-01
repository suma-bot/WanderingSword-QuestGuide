import os
import struct

EXE_PATH = r"D:\GAME\DST\项目资料\临时项目\风云决任务模组\analysis\ida\JH-Win64-Shipping.exe"


class PEReader:
    def __init__(self, path):
        with open(path, "rb") as f:
            self.data = f.read()
        e_lfanew = struct.unpack_from("<I", self.data, 0x3C)[0]
        num_sec = struct.unpack_from("<H", self.data, e_lfanew + 6)[0]
        opt_hdr_size = struct.unpack_from("<H", self.data, e_lfanew + 20)[0]
        opt_off = e_lfanew + 24
        self.image_base = struct.unpack_from("<Q", self.data, opt_off + 24)[0]
        sec_off = opt_off + opt_hdr_size
        self.sections = []
        for i in range(num_sec):
            s = sec_off + i * 40
            name = self.data[s : s + 8].rstrip(b"\x00").decode("ascii", errors="ignore")
            vsize, rva, raw_size, raw_ptr = struct.unpack_from("<IIII", self.data, s + 8)
            self.sections.append((name, rva, vsize, raw_ptr, raw_size))

    def va_to_off(self, va):
        rva = va - self.image_base
        for _, srva, svsize, rptr, rsize in self.sections:
            if srva <= rva < srva + min(svsize, rsize):
                return rptr + (rva - srva)
        return None

    def off_to_va(self, off):
        for _, srva, svsize, rptr, rsize in self.sections:
            if rptr <= off < rptr + rsize:
                return self.image_base + srva + (off - rptr)
        return None

    def read_cstr(self, va, max_len=256):
        off = self.va_to_off(va)
        if off is None or off < 0 or off >= len(self.data):
            return None
        end = self.data.find(b"\x00", off, min(len(self.data), off + max_len))
        if end == -1:
            return None
        try:
            return self.data[off:end].decode("utf-8")
        except UnicodeDecodeError:
            return None


if __name__ == "__main__":
    pe = PEReader(EXE_PATH)
    print("ImageBase:", hex(pe.image_base))
    for s in pe.sections:
        print(" Section:", s[0], "RVA=", hex(s[1]), "Size=", hex(s[2]))

    # Search for ASCII strings matching Quest / WorldMap / Manager / Trigger class & function names
    import re
    targets = [
        b"JHNeoUIQuest",
        b"JHNeoUIWorldMap",
        b"QuestManager",
        b"QuestFuncLib",
        b"ManagerFuncLib",
        b"EJHNeoUIQuest",
        b"EQuest",
        b"Condition",
        b"GlobalTrigger",
        b"CourierStation",
    ]
    found = set()
    for pat in re.finditer(rb"[A-Za-z0-9_:/]{5,120}", pe.data):
        s = pat.group(0)
        for t in targets:
            if t in s:
                found.add(s.decode("ascii"))
                break
    for item in sorted(found):
        if any(k in item for k in ["Quest", "WorldMap", "ManagerFuncLib", "CourierStation", "GlobalTrigger"]):
            print(" ", item)

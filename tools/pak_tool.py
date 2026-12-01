import os
import struct
import zlib
import sys

PAK_PATH = r"D:\GAME\Wandering Sword\Wandering_Sword\Content\Paks\Wandering_Sword-WindowsNoEditor.pak"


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


class PakReader:
    def __init__(self, path=PAK_PATH):
        self.path = path
        self.f = open(path, "rb")
        self.f.seek(-256, 2)
        tail = self.f.read(256)
        mp = tail.find(b"\xe1\x12\x6f\x5a")
        if mp == -1:
            raise ValueError("Pak magic not found")
        self.version, self.idx_off, self.idx_size = struct.unpack_from("<IQQ", tail, mp + 4)
        comp_raw = tail[mp + 44 : mp + 44 + 32 * 5]
        self.comp_methods = [None]
        for i in range(5):
            name = comp_raw[i * 32 : (i + 1) * 32].split(b"\x00", 1)[0].decode("ascii", errors="ignore")
            if name:
                self.comp_methods.append(name)

        self.f.seek(self.idx_off)
        idx_buf = self.f.read(self.idx_size)
        pos = 0
        self.mount_point, pos = read_fstring(idx_buf, pos)
        self.num_entries, self.seed = struct.unpack_from("<iQ", idx_buf, pos)
        pos += 12
        b_ph = struct.unpack_from("<i", idx_buf, pos)[0]
        pos += 4
        if b_ph:
            pos += 16 + 20
        b_fdi = struct.unpack_from("<i", idx_buf, pos)[0]
        pos += 4
        if not b_fdi:
            raise ValueError("No FullDirectoryIndex")
        self.fdi_off, self.fdi_size = struct.unpack_from("<QQ", idx_buf, pos)
        pos += 16 + 20
        enc_size = struct.unpack_from("<i", idx_buf, pos)[0]
        pos += 4
        self.encoded_entries = idx_buf[pos : pos + enc_size]

        self.f.seek(self.fdi_off)
        fdi_buf = self.f.read(self.fdi_size)
        p = 0
        dir_count = struct.unpack_from("<i", fdi_buf, p)[0]
        p += 4
        self.files = {}
        for _ in range(dir_count):
            dir_name, p = read_fstring(fdi_buf, p)
            file_count = struct.unpack_from("<i", fdi_buf, p)[0]
            p += 4
            for _ in range(file_count):
                fname, p = read_fstring(fdi_buf, p)
                enc_off = struct.unpack_from("<i", fdi_buf, p)[0]
                p += 4
                full_path = dir_name + fname
                self.files[full_path] = enc_off

    def decode_entry(self, enc_off):
        buf = self.encoded_entries
        pos = enc_off
        bits = struct.unpack_from("<I", buf, pos)[0]
        pos += 4
        comp_method_idx = (bits >> 23) & 0x3F
        encrypted = (bits & (1 << 22)) != 0
        comp_block_count = (bits >> 6) & 0xFFFF
        comp_block_size = bits & 0x3F
        if comp_block_size == 0x3F:
            comp_block_size = struct.unpack_from("<I", buf, pos)[0]
            pos += 4
        else:
            comp_block_size = comp_block_size << 11

        is_off_32 = (bits & (1 << 31)) != 0
        if is_off_32:
            offset = struct.unpack_from("<I", buf, pos)[0]
            pos += 4
        else:
            offset = struct.unpack_from("<Q", buf, pos)[0]
            pos += 8

        is_uncomp_32 = (bits & (1 << 30)) != 0
        if is_uncomp_32:
            uncomp_size = struct.unpack_from("<I", buf, pos)[0]
            pos += 4
        else:
            uncomp_size = struct.unpack_from("<Q", buf, pos)[0]
            pos += 8

        if comp_method_idx != 0:
            is_size_32 = (bits & (1 << 29)) != 0
            if is_size_32:
                comp_size = struct.unpack_from("<I", buf, pos)[0]
                pos += 4
            else:
                comp_size = struct.unpack_from("<Q", buf, pos)[0]
                pos += 8
        else:
            comp_size = uncomp_size

        blocks = []
        if comp_block_count > 0:
            if comp_method_idx != 0:
                if comp_block_count == 1 and not encrypted:
                    # Header size before data in pak file
                    hdr_size = 8 + 8 + 8 + 4 + 20 + 4 + (16 * 1) + 1 + 4
                    blocks.append((offset + hdr_size, offset + hdr_size + comp_size))
                else:
                    hdr_size = 8 + 8 + 8 + 4 + 20 + 4 + (16 * comp_block_count) + 1 + 4
                    cur_off = offset + hdr_size
                    for _ in range(comp_block_count):
                        bsize = struct.unpack_from("<I", buf, pos)[0]
                        pos += 4
                        blocks.append((cur_off, cur_off + bsize))
                        cur_off += bsize
        return {
            "offset": offset,
            "comp_size": comp_size,
            "uncomp_size": uncomp_size,
            "comp_method": self.comp_methods[comp_method_idx] if comp_method_idx < len(self.comp_methods) else comp_method_idx,
            "encrypted": encrypted,
            "blocks": blocks,
            "comp_block_count": comp_block_count,
        }

    def read_file(self, vpath):
        enc_off = self.files[vpath]
        info = self.decode_entry(enc_off)
        if info["encrypted"]:
            raise ValueError(f"Encrypted entry: {vpath}")
        if not info["comp_method"]:
            # Read inline pak entry header to find exact payload start
            self.f.seek(info["offset"])
            hdr = self.f.read(64)
            # offset(8), size(8), uncomp(8), method(4), hash(20), enc(1), blk_sz(4) = 53 bytes when method==0
            payload_off = info["offset"] + 53
            self.f.seek(payload_off)
            return self.f.read(info["uncomp_size"])
        else:
            out = bytearray()
            for bstart, bend in info["blocks"]:
                self.f.seek(bstart)
                chunk = self.f.read(bend - bstart)
                if info["comp_method"].lower() == "zlib":
                    out.extend(zlib.decompress(chunk))
                else:
                    raise ValueError(f"Unsupported compression {info['comp_method']}")
            return bytes(out)


if __name__ == "__main__":
    pr = PakReader()
    print(f"Total files in pak: {len(pr.files)}")
    cmd = sys.argv[1] if len(sys.argv) > 1 else "summary"
    if cmd == "summary":
        top_dirs = {}
        for p in pr.files:
            parts = p.split("/")
            key = "/".join(parts[:4]) if len(parts) >= 4 else p
            top_dirs[key] = top_dirs.get(key, 0) + 1
        for k, v in sorted(top_dirs.items()):
            if "Wandering_Sword" in k:
                print(f"  {k}: {v}")
    elif cmd == "search":
        pattern = sys.argv[2].lower()
        for p in sorted(pr.files):
            if pattern in p.lower():
                print(p)
    elif cmd == "extract":
        prefix = sys.argv[2]
        out_dir = sys.argv[3]
        count = 0
        for p in sorted(pr.files):
            if p.startswith(prefix):
                rel = p[len(prefix):].lstrip("/")
                dest = os.path.join(out_dir, rel)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                data = pr.read_file(p)
                with open(dest, "wb") as wf:
                    wf.write(data)
                count += 1
        print(f"Extracted {count} files to {out_dir}")

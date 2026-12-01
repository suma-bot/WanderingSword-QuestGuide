import os
import struct
import json
import glob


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


def load_all_locres(loc_root):
    loc_db = {}
    for path in glob.glob(os.path.join(loc_root, "**", "zh-Hans", "*.locres"), recursive=True):
        with open(path, "rb") as f:
            buf = f.read()
        ver = buf[16]
        pos = 17
        str_off = struct.unpack_from("<q", buf, pos)[0]
        pos += 8
        spos = str_off
        str_count = struct.unpack_from("<i", buf, spos)[0]
        spos += 4
        strings = []
        for _ in range(str_count):
            s, spos = read_fstring(buf, spos)
            if ver >= 2:
                spos += 4
            strings.append(s)
        if ver >= 2:
            pos += 4
        ns_count = struct.unpack_from("<I", buf, pos)[0]
        pos += 4
        for _ in range(ns_count):
            if ver >= 2:
                pos += 4
            ns, pos = read_fstring(buf, pos)
            key_count = struct.unpack_from("<I", buf, pos)[0]
            pos += 4
            ns_dict = loc_db.setdefault(ns, {})
            for _ in range(key_count):
                if ver >= 2:
                    pos += 4
                key, pos = read_fstring(buf, pos)
                pos += 4  # src_hash
                if ver >= 1:
                    str_idx = struct.unpack_from("<i", buf, pos)[0]
                    pos += 4
                    if 0 <= str_idx < len(strings):
                        ns_dict[key] = strings[str_idx]
    return loc_db


class UAssetPackage:
    def __init__(self, uasset_path, loc_db=None):
        self.uasset_path = uasset_path
        self.uexp_path = os.path.splitext(uasset_path)[0] + ".uexp"
        self.loc_db = loc_db or {}
        with open(uasset_path, "rb") as f:
            self.uasset = f.read()
        with open(self.uexp_path, "rb") as f:
            self.uexp = f.read()
        self._parse_summary()

    def _parse_summary(self):
        b = self.uasset
        pos = 0
        tag, leg_ver, leg_ue3, fv_ue4, fv_lic, custom_cnt = struct.unpack_from("<Iiiiii", b, pos)
        pos += 24 + custom_cnt * 20
        self.total_header_size = struct.unpack_from("<i", b, pos)[0]
        pos += 4
        self.folder_name, pos = read_fstring(b, pos)
        self.pkg_flags = struct.unpack_from("<I", b, pos)[0]
        pos += 4
        self.name_count, self.name_offset = struct.unpack_from("<ii", b, pos)
        pos += 8
        # UE4.26/4.27 unversioned cooked summary:
        # Check if LocalizationId FString is present (only if !PKG_FilterEditorOnly; in cooked pak FilterEditorOnly=0x80000000 is set!)
        if not (self.pkg_flags & 0x80000000):
            _, pos = read_fstring(b, pos)
        gather_cnt, gather_off = struct.unpack_from("<ii", b, pos)
        pos += 8
        self.export_count, self.export_offset = struct.unpack_from("<ii", b, pos)
        pos += 8
        self.import_count, self.import_offset = struct.unpack_from("<ii", b, pos)
        pos += 8

        # Read NameMap
        npos = self.name_offset
        self.names = []
        for _ in range(self.name_count):
            nm, npos = read_fstring(b, npos)
            npos += 4
            self.names.append(nm)

        # Read ImportMap (each FObjectImport is 28 bytes: ClassPackage(8), ClassName(8), OuterIndex(4), ObjectName(8))
        ipos = self.import_offset
        self.imports = []
        for _ in range(self.import_count):
            cp = self.read_fname(b, ipos)[0]
            cn = self.read_fname(b, ipos + 8)[0]
            outer = struct.unpack_from("<i", b, ipos + 16)[0]
            on = self.read_fname(b, ipos + 20)[0]
            ipos += 28
            self.imports.append({"class_pkg": cp, "class_name": cn, "outer": outer, "name": on})

    def read_fname(self, buf, pos):
        idx, num = struct.unpack_from("<ii", buf, pos)
        nm = self.names[idx] if 0 <= idx < len(self.names) else f"__Name_{idx}"
        if num > 0:
            nm = f"{nm}_{num - 1}"
        return nm, pos + 8

    def resolve_pkg_index(self, idx):
        if idx == 0:
            return None
        if idx < 0:
            imp_idx = -idx - 1
            if 0 <= imp_idx < len(self.imports):
                imp = self.imports[imp_idx]
                if imp["outer"] < 0 and (-imp["outer"] - 1) < len(self.imports):
                    parent = self.imports[-imp["outer"] - 1]["name"]
                    return f"{parent}.{imp['name']}"
                return imp["name"]
            return f"Import({idx})"
        return f"Export({idx})"

    def read_ftext(self, buf, pos, end_pos=None):
        flags = struct.unpack_from("<I", buf, pos)[0]
        htype = struct.unpack_from("<b", buf, pos + 4)[0]
        pos += 5
        if htype == -1:  # None
            has_ci = struct.unpack_from("<i", buf, pos)[0]
            pos += 4
            if has_ci:
                s, pos = read_fstring(buf, pos)
                return s, pos
            return "", pos
        elif htype == 0:  # Base
            ns, pos = read_fstring(buf, pos)
            key, pos = read_fstring(buf, pos)
            src, pos = read_fstring(buf, pos)
            resolved = self.loc_db.get(ns, {}).get(key)
            if resolved is None and ns == "":
                resolved = self.loc_db.get("", {}).get(key)
            return (resolved if resolved is not None else src), pos
        elif htype == 11:  # StringTableEntry
            tid, pos = self.read_fname(buf, pos)
            key, pos = read_fstring(buf, pos)
            return f"[ST:{tid}:{key}]", pos
        else:
            if end_pos is not None:
                return f"<FText htype={htype}>", end_pos
            raise ValueError(f"Unsupported FText history type {htype} at {pos}")

    def read_prop_tag(self, buf, pos):
        pname, pos = self.read_fname(buf, pos)
        if pname == "None":
            return {"name": "None"}, pos
        ptype, pos = self.read_fname(buf, pos)
        size, arr_idx = struct.unpack_from("<ii", buf, pos)
        pos += 8
        tag = {"name": pname, "type": ptype, "size": size, "arr_idx": arr_idx}
        if ptype == "StructProperty":
            tag["struct_name"], pos = self.read_fname(buf, pos)
            tag["struct_guid"] = buf[pos : pos + 16].hex()
            pos += 16
            tag["has_guid"] = buf[pos]
            pos += 1
        elif ptype == "BoolProperty":
            tag["bool_val"] = buf[pos] != 0
            tag["has_guid"] = buf[pos + 1]
            pos += 2
        elif ptype in ("ByteProperty", "EnumProperty"):
            tag["enum_name"], pos = self.read_fname(buf, pos)
            tag["has_guid"] = buf[pos]
            pos += 1
        elif ptype in ("ArrayProperty", "SetProperty"):
            tag["inner_type"], pos = self.read_fname(buf, pos)
            tag["has_guid"] = buf[pos]
            pos += 1
        elif ptype == "MapProperty":
            tag["key_type"], pos = self.read_fname(buf, pos)
            tag["val_type"], pos = self.read_fname(buf, pos)
            tag["has_guid"] = buf[pos]
            pos += 1
        else:
            tag["has_guid"] = buf[pos]
            pos += 1
        if tag.get("has_guid"):
            pos += 16
        return tag, pos

    def read_struct_payload(self, buf, pos, struct_name, end_pos=None):
        if struct_name == "Vector":
            return list(struct.unpack_from("<fff", buf, pos)), pos + 12
        elif struct_name == "Vector2D":
            return list(struct.unpack_from("<ff", buf, pos)), pos + 8
        elif struct_name == "Rotator":
            return list(struct.unpack_from("<fff", buf, pos)), pos + 12
        elif struct_name == "IntPoint":
            return list(struct.unpack_from("<ii", buf, pos)), pos + 8
        elif struct_name == "LinearColor":
            return list(struct.unpack_from("<ffff", buf, pos)), pos + 16
        elif struct_name == "Color":
            return list(struct.unpack_from("<BBBB", buf, pos)), pos + 4
        elif struct_name == "Guid":
            return buf[pos : pos + 16].hex(), pos + 16
        elif struct_name in ("SoftObjectPath", "SoftClassPath"):
            apath, pos = self.read_fname(buf, pos)
            sub, pos = read_fstring(buf, pos)
            return (f"{apath}:{sub}" if sub else apath), pos
        elif struct_name == "GameplayTag":
            gn, pos = self.read_fname(buf, pos)
            return gn, pos
        else:
            return self.read_tagged_props(buf, pos)

    def read_elem(self, buf, pos, ptype, proto_tag=None):
        if ptype == "IntProperty":
            return struct.unpack_from("<i", buf, pos)[0], pos + 4
        elif ptype == "UInt32Property":
            return struct.unpack_from("<I", buf, pos)[0], pos + 4
        elif ptype == "Int64Property":
            return struct.unpack_from("<q", buf, pos)[0], pos + 8
        elif ptype == "Int16Property":
            return struct.unpack_from("<h", buf, pos)[0], pos + 2
        elif ptype == "Int8Property":
            return struct.unpack_from("<b", buf, pos)[0], pos + 1
        elif ptype == "FloatProperty":
            return round(struct.unpack_from("<f", buf, pos)[0], 5), pos + 4
        elif ptype == "BoolProperty":
            return (buf[pos] != 0), pos + 1
        elif ptype == "ByteProperty":
            return buf[pos], pos + 1
        elif ptype == "EnumProperty":
            en, pos = self.read_fname(buf, pos)
            return en, pos
        elif ptype == "NameProperty":
            return self.read_fname(buf, pos)
        elif ptype == "StrProperty":
            return read_fstring(buf, pos)
        elif ptype in ("ObjectProperty", "ClassProperty"):
            idx = struct.unpack_from("<i", buf, pos)[0]
            return self.resolve_pkg_index(idx), pos + 4
        elif ptype in ("SoftObjectProperty", "SoftClassProperty"):
            apath, pos = self.read_fname(buf, pos)
            sub, pos = read_fstring(buf, pos)
            return (f"{apath}:{sub}" if sub else apath), pos
        elif ptype == "TextProperty":
            return self.read_ftext(buf, pos)
        elif ptype == "StructProperty":
            sname = proto_tag["struct_name"] if proto_tag else "Generic"
            return self.read_struct_payload(buf, pos, sname)
        else:
            raise ValueError(f"Unsupported array/map element type {ptype} at {pos}")

    VALID_PROP_TYPES = {
        "BoolProperty", "ByteProperty", "Int8Property", "Int16Property", "IntProperty",
        "Int64Property", "UInt16Property", "UInt32Property", "UInt64Property",
        "FloatProperty", "DoubleProperty", "NameProperty", "StrProperty", "TextProperty",
        "ObjectProperty", "WeakObjectProperty", "LazyObjectProperty", "SoftObjectProperty",
        "ClassProperty", "SoftClassProperty", "InterfaceProperty", "EnumProperty",
        "StructProperty", "ArrayProperty", "SetProperty", "MapProperty",
        "DelegateProperty", "MulticastDelegateProperty", "MulticastInlineDelegateProperty",
        "MulticastSparseDelegateProperty", "FieldPathProperty",
    }

    def read_tagged_props(self, buf, pos):
        obj = {}
        steps = 0
        while pos < len(buf):
            steps += 1
            if steps > 10000:
                raise ValueError("Exceeded max tagged props count")
            if pos + 8 > len(buf):
                break
            tag, pos = self.read_prop_tag(buf, pos)
            pname = tag["name"]
            if pname == "None":
                break
            if pname.startswith("__Name_"):
                raise ValueError(f"Invalid prop name {pname}")
            ptype = tag["type"]
            if ptype not in self.VALID_PROP_TYPES:
                raise ValueError(f"Invalid prop type {ptype} for {pname}")
            size = tag["size"]
            if size < 0 or pos + size > len(buf) or (size == 0 and ptype not in ("BoolProperty", "StructProperty", "StrProperty", "TextProperty", "ArrayProperty", "SetProperty", "MapProperty")):
                raise ValueError(f"Invalid prop size {size} for {ptype} {pname}")
            val_start = pos
            val_end = val_start + size
            if size == 0 and ptype != "BoolProperty":
                # Even for empty containers, serialized size is >= 4; size==0 struct means empty struct
                obj[pname] = {} if ptype == "StructProperty" else None
                continue
            try:
                if ptype == "BoolProperty":
                    val = tag["bool_val"]
                elif ptype == "ByteProperty":
                    if size == 1:
                        val = buf[pos]
                    elif size == 8:
                        val, _ = self.read_fname(buf, pos)
                    else:
                        val = buf[pos:val_end].hex()
                elif ptype == "EnumProperty":
                    val, _ = self.read_fname(buf, pos)
                elif ptype == "StructProperty":
                    val, _ = self.read_struct_payload(buf, pos, tag["struct_name"], val_end)
                elif ptype in ("ArrayProperty", "SetProperty"):
                    if ptype == "SetProperty":
                        num_rem = struct.unpack_from("<i", buf, pos)[0]
                        if not (0 <= num_rem <= 100000):
                            raise ValueError(f"Bad Set num_rem {num_rem}")
                        p = pos + 4
                        for _ in range(num_rem):
                            _, p = self.read_elem(buf, p, tag["inner_type"])
                        cnt = struct.unpack_from("<i", buf, p)[0]
                        if not (0 <= cnt <= 100000):
                            raise ValueError(f"Bad Set cnt {cnt}")
                        p += 4
                        arr = []
                        for _ in range(cnt):
                            v, p = self.read_elem(buf, p, tag["inner_type"])
                            arr.append(v)
                        val = arr
                    else:
                        cnt = struct.unpack_from("<i", buf, pos)[0]
                        if not (0 <= cnt <= 200000):
                            raise ValueError(f"Bad Array cnt {cnt}")
                        p = pos + 4
                        inner = tag["inner_type"]
                        proto = None
                        if inner == "StructProperty":
                            proto, p = self.read_prop_tag(buf, p)
                        arr = []
                        for _ in range(cnt):
                            if inner in ("ByteProperty", "EnumProperty") and cnt > 0 and (val_end - p) == cnt * 8:
                                v, p = self.read_fname(buf, p)
                            else:
                                v, p = self.read_elem(buf, p, inner, proto)
                            arr.append(v)
                        val = arr
                elif ptype == "MapProperty":
                    num_rem = struct.unpack_from("<i", buf, pos)[0]
                    if not (0 <= num_rem <= 100000):
                        raise ValueError(f"Bad Map num_rem {num_rem}")
                    p = pos + 4
                    for _ in range(num_rem):
                        _, p = self.read_elem(buf, p, tag["key_type"])
                    cnt = struct.unpack_from("<i", buf, p)[0]
                    if not (0 <= cnt <= 100000):
                        raise ValueError(f"Bad Map cnt {cnt}")
                    p += 4
                    mp = {}
                    for _ in range(cnt):
                        k, p = self.read_elem(buf, p, tag["key_type"])
                        v, p = self.read_elem(buf, p, tag["val_type"])
                        mp[str(k)] = v
                    val = mp
                elif ptype == "TextProperty":
                    val, _ = self.read_ftext(buf, pos, val_end)
                else:
                    val, _ = self.read_elem(buf, pos, ptype)
            except Exception as e:
                val = f"<ERR {ptype}: {e}>"
            pos = val_end
            if tag["arr_idx"] > 0:
                existing = obj.get(pname)
                if not isinstance(existing, list):
                    existing = [existing]
                existing.append(val)
                obj[pname] = existing
            else:
                obj[pname] = val
        return obj, pos

    def parse_datatable(self):
        buf = self.uexp
        dt_props, pos = self.read_tagged_props(buf, 0)
        pos += 4  # FObjectExport::Serialize Guid/Bool 4 zero bytes
        row_count = struct.unpack_from("<i", buf, pos)[0]
        pos += 4
        rows = {}
        for _ in range(row_count):
            row_name, pos = self.read_fname(buf, pos)
            row_val, pos = self.read_tagged_props(buf, pos)
            rows[row_name] = row_val
        return dt_props, rows


if __name__ == "__main__":
    base = r"D:\GAME\DST\项目资料\临时项目\风云决任务模组\analysis\pak_extract"
    loc_db = load_all_locres(os.path.join(base, "Localization"))
    print("Loaded loc_db namespaces:", {k: len(v) for k, v in loc_db.items()})

    for tname in ["QuestTypes", "CourierStation", "Maps", "GlobalTrigger", "Quests"]:
        pkg = UAssetPackage(os.path.join(base, "Tables", f"{tname}.uasset"), loc_db)
        dt_props, rows = pkg.parse_datatable()
        print(f"\n=== {tname}: {len(rows)} rows (RowStruct={dt_props.get('RowStruct')}) ===")
        sample_keys = list(rows.keys())[:3]
        for k in sample_keys:
            print(f"  Row[{k}]: {json.dumps(rows[k], ensure_ascii=False)[:500]}")

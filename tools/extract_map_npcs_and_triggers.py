import os
import json
import zlib
import struct
from pak_tool import PakReader, read_fstring
from uasset_parser import UAssetPackage, load_all_locres

BASE_DIR = r"D:\GAME\DST\项目资料\临时项目\风云决任务模组"
PAK_EXTRACT = os.path.join(BASE_DIR, "analysis", "pak_extract")
OUT_JSON = os.path.join(BASE_DIR, "analysis", "map_npcs_and_triggers.json")
DESC_TITLE_JSON = os.path.join(BASE_DIR, "analysis", "ui_desc_title_dump.json")


class LazyPakEntryReader:
    """Reads arbitrary uncompressed byte slices from a Pak entry by only decompressing touched Zlib blocks."""
    def __init__(self, pr: PakReader, vpath: str):
        self.pr = pr
        self.vpath = vpath
        enc_off = pr.files[vpath]
        # Decode entry including comp_block_size
        buf = pr.encoded_entries
        pos = enc_off
        bits = struct.unpack_from("<I", buf, pos)[0]
        pos += 4
        comp_method_idx = (bits >> 23) & 0x3F
        self.encrypted = (bits & (1 << 22)) != 0
        comp_block_count = (bits >> 6) & 0xFFFF
        comp_block_size = bits & 0x3F
        if comp_block_size == 0x3F:
            comp_block_size = struct.unpack_from("<I", buf, pos)[0]
            pos += 4
        else:
            comp_block_size = comp_block_size << 11

        if (bits & (1 << 31)) != 0:
            offset = struct.unpack_from("<I", buf, pos)[0]
            pos += 4
        else:
            offset = struct.unpack_from("<Q", buf, pos)[0]
            pos += 8

        if (bits & (1 << 30)) != 0:
            uncomp_size = struct.unpack_from("<I", buf, pos)[0]
            pos += 4
        else:
            uncomp_size = struct.unpack_from("<Q", buf, pos)[0]
            pos += 8

        if comp_method_idx != 0:
            if (bits & (1 << 29)) != 0:
                comp_size = struct.unpack_from("<I", buf, pos)[0]
                pos += 4
            else:
                comp_size = struct.unpack_from("<Q", buf, pos)[0]
                pos += 8
        else:
            comp_size = uncomp_size

        blocks = []
        if comp_block_count > 0 and comp_method_idx != 0:
            if comp_block_count == 1 and not self.encrypted:
                hdr_size = 8 + 8 + 8 + 4 + 20 + 4 + 16 + 1 + 4
                blocks.append((offset + hdr_size, offset + hdr_size + comp_size))
            else:
                hdr_size = 8 + 8 + 8 + 4 + 20 + 4 + (16 * comp_block_count) + 1 + 4
                cur_off = offset + hdr_size
                for _ in range(comp_block_count):
                    bsize = struct.unpack_from("<I", buf, pos)[0]
                    pos += 4
                    blocks.append((cur_off, cur_off + bsize))
                    cur_off += bsize

        self.offset = offset
        self.uncomp_size = uncomp_size
        self.comp_method = pr.comp_methods[comp_method_idx] if comp_method_idx < len(pr.comp_methods) else None
        self.block_size = comp_block_size if comp_block_size > 0 else uncomp_size
        self.blocks = blocks
        self._block_cache = {}

    def __len__(self):
        return self.uncomp_size

    def read_slice(self, start: int, size: int) -> bytes:
        if size <= 0 or start >= self.uncomp_size:
            return b""
        end = min(start + size, self.uncomp_size)
        if not self.comp_method:
            self.pr.f.seek(self.offset + 53 + start)
            return self.pr.f.read(end - start)
        if len(self.blocks) == 1:
            if 0 not in self._block_cache:
                bstart, bend = self.blocks[0]
                self.pr.f.seek(bstart)
                self._block_cache[0] = zlib.decompress(self.pr.f.read(bend - bstart))
            return self._block_cache[0][start:end]

        bsz = self.block_size
        first_blk = start // bsz
        last_blk = (end - 1) // bsz
        out = bytearray()
        for bi in range(first_blk, last_blk + 1):
            if bi >= len(self.blocks):
                break
            if bi not in self._block_cache:
                bstart, bend = self.blocks[bi]
                self.pr.f.seek(bstart)
                self._block_cache[bi] = zlib.decompress(self.pr.f.read(bend - bstart))
            blk_data = self._block_cache[bi]
            b_uncomp_start = bi * bsz
            s0 = max(0, start - b_uncomp_start)
            s1 = min(len(blk_data), end - b_uncomp_start)
            if s1 > s0:
                out.extend(blk_data[s0:s1])
        return bytes(out)


class LazyMemoryUAssetPackage(UAssetPackage):
    def __init__(self, vpath, uasset_bytes, lazy_uexp: LazyPakEntryReader, loc_db=None):
        self.uasset_path = vpath
        self.uexp_path = os.path.splitext(vpath)[0] + ".uexp"
        self.loc_db = loc_db or {}
        self.uasset = uasset_bytes
        self.lazy_uexp = lazy_uexp
        self._parse_summary()


def parse_exports_lazy(pkg: LazyMemoryUAssetPackage, filter_fn=None, max_export_bytes=512 * 1024):
    b = pkg.uasset
    pos = 0
    tag, leg_ver, leg_ue3, fv_ue4, fv_lic, custom_cnt = struct.unpack_from("<Iiiiii", b, pos)
    pos += 24 + custom_cnt * 20 + 4
    _, pos = read_fstring(b, pos)
    pkg_flags = struct.unpack_from("<I", b, pos)[0]
    pos += 4 + 8
    if not (pkg_flags & 0x80000000):
        _, pos = read_fstring(b, pos)
    pos += 8 + 8 + 8
    depends_off = struct.unpack_from("<i", b, pos)[0]

    exp_total_bytes = depends_off - pkg.export_offset
    stride = exp_total_bytes // pkg.export_count if pkg.export_count > 0 else 0

    exports = []
    epos = pkg.export_offset
    raw_headers = []
    for i in range(pkg.export_count):
        c_idx, s_idx, t_idx, o_idx = struct.unpack_from("<iiii", b, epos)
        obj_name, _ = pkg.read_fname(b, epos + 16)
        obj_flags = struct.unpack_from("<I", b, epos + 24)[0]
        serial_size, serial_off = struct.unpack_from("<qq", b, epos + 28)
        epos += stride
        cls_name = pkg.resolve_pkg_index(c_idx)
        sup_name = pkg.resolve_pkg_index(s_idx)
        raw_headers.append((i, obj_name, cls_name, sup_name, o_idx, serial_size, serial_off))

    uexp_len = len(pkg.lazy_uexp)
    for i, obj_name, cls_name, sup_name, o_idx, serial_size, serial_off in raw_headers:
        if filter_fn and not filter_fn(obj_name, cls_name, sup_name):
            continue
        uexp_off = serial_off - pkg.total_header_size
        props = {}
        if 0 <= uexp_off < uexp_len and 0 < serial_size <= max_export_bytes:
            chunk = pkg.lazy_uexp.read_slice(uexp_off, serial_size)
            try:
                props, _ = pkg.read_tagged_props(chunk, 0)
            except Exception as ex:
                props = {"__parse_error__": str(ex)}
        outer_name = None
        if 0 < o_idx <= len(raw_headers):
            outer_name = raw_headers[o_idx - 1][1]
        elif o_idx < 0:
            outer_name = pkg.resolve_pkg_index(o_idx)
        exports.append({
            "export_idx": i + 1,
            "name": obj_name,
            "class": cls_name,
            "super": sup_name,
            "outer": outer_name,
            "serial_size": serial_size,
            "props": props,
        })
    return exports, raw_headers


def parse_datatable_lazy(pkg: LazyMemoryUAssetPackage):
    exports, _ = parse_exports_lazy(pkg, max_export_bytes=16 * 1024 * 1024)
    dt_rows = None
    if exports and exports[0]["class"] and "DataTable" in str(exports[0]["class"]):
        b = pkg.uasset
        serial_size, serial_off = struct.unpack_from("<qq", b, pkg.export_offset + 28)
        uexp_off = serial_off - pkg.total_header_size
        chunk = pkg.lazy_uexp.read_slice(uexp_off, serial_size)
        _, after_props = pkg.read_tagged_props(chunk, 0)
        p = after_props + 4
        if p + 4 <= len(chunk):
            row_cnt = struct.unpack_from("<i", chunk, p)[0]
            p += 4
            dt_rows = {}
            for _ in range(row_cnt):
                rname, p = pkg.read_fname(chunk, p)
                rprops, p = pkg.read_tagged_props(chunk, p)
                dt_rows[rname] = rprops
    return {"exports": exports, "datatable_rows": dt_rows}


def main():
    print("Loading locres...", flush=True)
    loc_db = load_all_locres(os.path.join(PAK_EXTRACT, "Localization"))
    print("Opening PakReader...", flush=True)
    pr = PakReader()

    # 1. Dump all Quest UI & WorldMap UI widget assets (case-insensitive)
    if not os.path.exists(DESC_TITLE_JSON) or os.path.getsize(DESC_TITLE_JSON) < 100:
        quest_ui_extra = {}
        for p in sorted(pr.files):
            pl = p.lower()
            if ("/quest/" in pl and "ui" in pl or "worldmapui" in pl) and pl.endswith(".uasset"):
                uexp_p = p[:-7] + ".uexp"
                if uexp_p in pr.files:
                    pkg = LazyMemoryUAssetPackage(p, pr.read_file(p), LazyPakEntryReader(pr, uexp_p), loc_db)
                    exps, _ = parse_exports_lazy(pkg, filter_fn=lambda n, c, s: "Function" not in str(c))
                    quest_ui_extra[p] = exps
        with open(DESC_TITLE_JSON, "w", encoding="utf-8") as wf:
            json.dump(quest_ui_extra, wf, ensure_ascii=False, indent=2)
        print(f"Dumped {len(quest_ui_extra)} UI widget assets to {DESC_TITLE_JSON}", flush=True)
    else:
        print(f"Reusing existing {DESC_TITLE_JSON}", flush=True)

    # 2. Categorize JH/Maps files
    special_assets = {}
    map_uassets = []
    umap_files = []
    quest_bp_files = []

    for p in sorted(pr.files):
        if not p.startswith("Wandering_Sword/Content/JH/"):
            continue
        if p.endswith(".umap"):
            umap_files.append(p)
        elif p.endswith(".uasset"):
            bn = os.path.basename(p)
            if "/Quest/" in p or bn.startswith("Quest_"):
                quest_bp_files.append(p)
            elif p.startswith("Wandering_Sword/Content/JH/Maps/"):
                map_uassets.append(p)

    print(f"Found {len(umap_files)} .umap files, {len(quest_bp_files)} Quest BP files, {len(map_uassets)} other .uasset files in JH/Maps/", flush=True)

    for p in map_uassets:
        bn = os.path.basename(p).lower()
        if any(k in bn for k in ("tab", "npc", "pos", "trigger", "quest", "talk", "map", "point", "spawn")):
            uexp_p = p[:-7] + ".uexp"
            if uexp_p in pr.files:
                try:
                    pkg = LazyMemoryUAssetPackage(p, pr.read_file(p), LazyPakEntryReader(pr, uexp_p), loc_db)
                    parsed = parse_datatable_lazy(pkg)
                    if parsed["datatable_rows"] is not None:
                        special_assets[p] = {"type": "DataTable", "row_count": len(parsed["datatable_rows"]), "rows": parsed["datatable_rows"]}
                    else:
                        non_empty = [e for e in parsed["exports"] if e["props"] and "__parse_error__" not in e["props"]]
                        special_assets[p] = {"type": "Asset", "export_count": len(parsed["exports"]), "sample_exports": non_empty[:15]}
                except Exception as e:
                    special_assets[p] = {"error": str(e)}

    print(f"Parsed {len(special_assets)} special map assets", flush=True)

    # 3. Scan all .umap files using lazy Zlib block slicing!
    IGNORE_CLASSES = {
        "StaticMeshComponent", "StaticMeshActor", "SceneComponent", "BoxComponent",
        "SphereComponent", "CapsuleComponent", "SkeletalMeshComponent", "AudioComponent",
        "ParticleSystemComponent", "DecalComponent", "PointLightComponent", "SpotLightComponent",
        "DirectionalLightComponent", "ExponentialHeightFogComponent", "SkyLightComponent",
        "PostProcessVolume", "LightmassImportanceVolume", "NavMeshBoundsVolume",
        "BlockingVolume", "CameraActor", "CameraComponent", "SpringArmComponent",
        "BrushComponent", "ModelComponent", "HierarchicalInstancedStaticMeshComponent",
        "InstancedStaticMeshComponent", "BillboardComponent", "ArrowComponent",
        "TextRenderComponent", "WidgetComponent", "MaterialInstanceDynamic",
        "NavigationDataChunkActor", "RecastNavMesh", "WorldSettings", "Level",
        "Polys", "Model", "AtmosphericFog", "AtmosphericFogComponent",
        "Landscape", "LandscapeComponent", "LandscapeHeightfieldCollisionComponent",
        "LandscapeGizmoActiveActor", "MaterialInstanceConstant", "Texture2D",
    }

    umap_class_counts = {}
    map_placements = {}

    def umap_filter(obj_name, cls_name, sup_name):
        c = str(cls_name or "")
        if c in IGNORE_CLASSES:
            return False
        cl = c.lower()
        nl = str(obj_name or "").lower()
        if any(k in cl or k in nl for k in ("npc", "quest", "trigger", "talk", "dlg", "spawn", "tele", "trans", "interact", "portal", "point", "jh", "box", "chest")):
            return True
        return False

    for idx, upath in enumerate(umap_files):
        if idx % 50 == 0:
            print(f"  Scanning umap {idx}/{len(umap_files)}: {os.path.basename(upath)}...", flush=True)
        uexp_p = upath[:-5] + ".uexp"
        if uexp_p not in pr.files:
            continue
        try:
            pkg = LazyMemoryUAssetPackage(upath, pr.read_file(upath), LazyPakEntryReader(pr, uexp_p), loc_db)
            exps, raw_hdrs = parse_exports_lazy(pkg, filter_fn=umap_filter, max_export_bytes=256 * 1024)
            for _, _, cls_name, _, _, _, _ in raw_hdrs:
                umap_class_counts[str(cls_name)] = umap_class_counts.get(str(cls_name), 0) + 1

            interesting = []
            for e in exps:
                prp = e["props"]
                if not prp:
                    continue
                keys = set(prp.keys()) - {
                    "RelativeLocation", "RelativeRotation", "RelativeScale3D",
                    "AttachParent", "Mobility", "bHiddenInGame",
                    "UCSModifiedProperties", "BlueprintCreatedComponents", "InstanceComponents",
                    "CreationMethod", "bNetAddressable",
                }
                if not keys:
                    continue
                interesting.append({
                    "name": e["name"],
                    "class": e["class"],
                    "outer": e["outer"],
                    "props": prp,
                })
            map_name = os.path.splitext(os.path.basename(upath))[0]
            if interesting:
                map_placements[map_name] = {
                    "vpath": upath,
                    "entries": interesting,
                }
        except Exception as ex:
            map_placements[upath] = {"error": str(ex)}

    print(f"Scanned {len(umap_files)} .umap files -> {len(map_placements)} maps have interesting actors", flush=True)

    # 4. Scan all Quest_*.uasset files in JH/Maps/
    quest_bps = {}
    for idx, qpath in enumerate(quest_bp_files):
        if idx % 100 == 0:
            print(f"  Scanning Quest BP {idx}/{len(quest_bp_files)}...", flush=True)
        uexp_p = qpath[:-7] + ".uexp"
        if uexp_p not in pr.files:
            continue
        try:
            pkg = LazyMemoryUAssetPackage(qpath, pr.read_file(qpath), LazyPakEntryReader(pr, uexp_p), loc_db)
            exps, _ = parse_exports_lazy(
                pkg,
                filter_fn=lambda n, c, s: "Function" not in str(c) and "BlueprintGeneratedClass" not in str(c),
                max_export_bytes=256 * 1024,
            )
            non_empty = []
            for e in exps:
                if e["props"] and "__parse_error__" not in e["props"]:
                    non_empty.append({
                        "name": e["name"],
                        "class": e["class"],
                        "props": e["props"],
                    })
            interesting_names = [
                n for n in pkg.names
                if any(k in n for k in ("LV_", "Quest", "NPC", "Trigger", "Dlg", "Talk", "Item", "Skill"))
                and not n.startswith("/Script/")
                and not n.startswith("/Engine/")
            ]
            quest_bps[qpath] = {
                "folder": os.path.dirname(qpath),
                "interesting_names": interesting_names,
                "exports_with_props": non_empty,
            }
        except Exception as ex:
            quest_bps[qpath] = {"error": str(ex)}

    print(f"Scanned {len(quest_bps)} Quest BP files", flush=True)

    top_classes = sorted(
        [(k, v) for k, v in umap_class_counts.items() if k not in IGNORE_CLASSES],
        key=lambda x: -x[1]
    )[:80]

    out_data = {
        "top_umap_classes": top_classes,
        "special_assets": special_assets,
        "map_placements": map_placements,
        "quest_bps": quest_bps,
    }
    with open(OUT_JSON, "w", encoding="utf-8") as wf:
        json.dump(out_data, wf, ensure_ascii=False, indent=2)
    print(f"Saved complete output to {OUT_JSON} (size={os.path.getsize(OUT_JSON) / (1024*1024):.2f} MB)", flush=True)


if __name__ == "__main__":
    main()

import os
import struct
import json
import glob
from uasset_parser import UAssetPackage, load_all_locres, read_fstring

PAK_EXTRACT = r"D:\GAME\DST\项目资料\临时项目\风云决任务模组\analysis\pak_extract"
OUT_JSON = r"D:\GAME\DST\项目资料\临时项目\风云决任务模组\analysis\ui_and_richtext_dump.json"

loc_db = load_all_locres(os.path.join(PAK_EXTRACT, "Localization"))


def parse_export_map_and_props(pkg: UAssetPackage):
    """
    Parse FObjectExport entries in UE4.26/4.27 cooked .uasset, then parse each export's
    tagged properties from .uexp!
    In UE4.26/4.27 (VER_UE4_COOKED_ASSETS_IN_EDITOR_SUPPORT / UE4.26):
    Let's determine export entry stride dynamically: (import_offset - export_offset) // export_count
    or find where exports end!
    """
    b = pkg.uasset
    # In UE4 summary, export_offset comes BEFORE import_offset OR after import_offset?
    # Let's check offsets!
    # Wait: in UE4 FPackageFileSummary:
    # NameOffset < GatherableTextDataOffset < ImportOffset < ExportOffset < DependsOffset!
    # Let's read DependsOffset right after ImportCount, ImportOffset!
    pos = 0
    tag, leg_ver, leg_ue3, fv_ue4, fv_lic, custom_cnt = struct.unpack_from("<Iiiiii", b, pos)
    pos += 24 + custom_cnt * 20 + 4
    _, pos = read_fstring(b, pos)
    pkg_flags = struct.unpack_from("<I", b, pos)[0]
    pos += 4 + 8  # flags + name_cnt/off
    if not (pkg_flags & 0x80000000):
        _, pos = read_fstring(b, pos)
    pos += 8 + 8 + 8  # gather + export + import
    depends_off = struct.unpack_from("<i", b, pos)[0]

    exp_total_bytes = depends_off - pkg.export_offset
    stride = exp_total_bytes // pkg.export_count if pkg.export_count > 0 else 0

    exports = []
    epos = pkg.export_offset
    for i in range(pkg.export_count):
        # Standard UE4.26 FObjectExport layout (104 bytes):
        # 0: ClassIndex (i32)
        # 4: SuperIndex (i32)
        # 8: TemplateIndex (i32)
        # 12: OuterIndex (i32)
        # 16: ObjectName (FName = 8 bytes)
        # 24: ObjectFlags (u32)
        # 28: SerialSize (i64)
        # 36: SerialOffset (i64)
        c_idx, s_idx, t_idx, o_idx = struct.unpack_from("<iiii", b, epos)
        obj_name, _ = pkg.read_fname(b, epos + 16)
        obj_flags = struct.unpack_from("<I", b, epos + 24)[0]
        serial_size, serial_off = struct.unpack_from("<qq", b, epos + 28)
        epos += stride

        uexp_off = serial_off - pkg.total_header_size
        props = {}
        if 0 <= uexp_off < len(pkg.uexp) and serial_size > 0:
            chunk = pkg.uexp[uexp_off : uexp_off + serial_size]
            try:
                props, _ = pkg.read_tagged_props(chunk, 0)
            except Exception as ex:
                props = {"__parse_error__": str(ex)}

        exports.append({
            "export_idx": i + 1,
            "name": obj_name,
            "class": pkg.resolve_pkg_index(c_idx),
            "super": pkg.resolve_pkg_index(s_idx),
            "outer_idx": o_idx,
            "serial_size": serial_size,
            "props": props,
        })

    # Resolve outer names
    for ex in exports:
        oi = ex["outer_idx"]
        if oi > 0 and oi <= len(exports):
            ex["outer"] = exports[oi - 1]["name"]
        elif oi < 0:
            ex["outer"] = pkg.resolve_pkg_index(oi)
        else:
            ex["outer"] = None
    return exports


def parse_datatable_if_possible(uasset_path):
    pkg = UAssetPackage(uasset_path, loc_db)
    exports = parse_export_map_and_props(pkg)
    # Check if DataTable (first export class == DataTable)
    dt_rows = None
    if exports and exports[0]["class"] and "DataTable" in str(exports[0]["class"]):
        # Parse DataTable rows right after Export 0's tagged properties!
        b = pkg.uasset
        # Re-read Export 0 offset
        pos = 0
        _, _, _, _, _, custom_cnt = struct.unpack_from("<Iiiiii", b, pos)
        pos += 24 + custom_cnt * 20 + 4
        _, pos = read_fstring(b, pos)
        pkg_flags = struct.unpack_from("<I", b, pos)[0]
        pos += 4 + 8
        if not (pkg_flags & 0x80000000):
            _, pos = read_fstring(b, pos)
        pos += 24
        serial_size, serial_off = struct.unpack_from("<qq", b, pkg.export_offset + 28)
        uexp_off = serial_off - pkg.total_header_size
        chunk = pkg.uexp[uexp_off : uexp_off + serial_size]
        _, after_props = pkg.read_tagged_props(chunk, 0)
        # 4 bytes null GUID/flags (0) then row_count (int32)!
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


result = {"richtext_tables": {}, "ui_blueprints": {}}

for rt_path in sorted(glob.glob(os.path.join(PAK_EXTRACT, "Tables", "RichTextStyle*.uasset"))):
    nm = os.path.splitext(os.path.basename(rt_path))[0]
    try:
        parsed = parse_datatable_if_possible(rt_path)
        # Extract concise color & font summary per style tag!
        rows_summary = {}
        if parsed["datatable_rows"]:
            for tag_name, rdata in parsed["datatable_rows"].items():
                font = rdata.get("Font", {})
                color = rdata.get("ColorAndOpacity", {}).get("SpecifiedColor")
                rows_summary[tag_name] = {
                    "size": font.get("Size"),
                    "typeface": font.get("TypefaceFontName"),
                    "color": color,
                }
        result["richtext_tables"][nm] = rows_summary
    except Exception as e:
        result["richtext_tables"][nm] = {"error": str(e)}

ui_files = [
    os.path.join(PAK_EXTRACT, "PrimeUI", "quest", "BPMV_PrimeQuest.uasset"),
    os.path.join(PAK_EXTRACT, "PrimeUI", "quest", "BPVE_QuestList.uasset"),
    os.path.join(PAK_EXTRACT, "PrimeUI", "quest", "BPVE_QuestLine.uasset"),
    os.path.join(PAK_EXTRACT, "PrimeUI", "quest", "Detail", "BPVE_QuestDetail.uasset"),
    os.path.join(PAK_EXTRACT, "PrimeUI", "quest", "Detail", "BPCMP_QuestStep.uasset"),
    os.path.join(PAK_EXTRACT, "PrimeUI", "quest", "Detail", "BPVE_QuestStepProg.uasset"),
    os.path.join(PAK_EXTRACT, "WorldMapUI", "BPMV_JHNeoUIWorldMap3.uasset"),
    os.path.join(PAK_EXTRACT, "WorldMapUI", "NODLC", "BPMV_JHNeoUIWorldMap_NODLC.uasset"),
    os.path.join(PAK_EXTRACT, "WorldMapUI", "DynamicLocation", "BPVE_WorldmapDynamicLocation.uasset"),
]

for upath in ui_files:
    if os.path.exists(upath):
        nm = os.path.splitext(os.path.basename(upath))[0]
        parsed = parse_datatable_if_possible(upath)
        result["ui_blueprints"][nm] = parsed["exports"]

with open(OUT_JSON, "w", encoding="utf-8") as wf:
    json.dump(result, wf, ensure_ascii=False, indent=2)

print(f"Saved UI & RichText dump to {OUT_JSON}!")
for rt_nm, styles in result["richtext_tables"].items():
    print(f"RichText [{rt_nm}]: {list(styles.keys())}")
for bp_nm, exps in result["ui_blueprints"].items():
    print(f"UI BP [{bp_nm}]: {len(exps)} exports")

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

with open(ROOT / "analysis" / "ui_and_richtext_dump.json", "r", encoding="utf-8") as f:
    ui = json.load(f)["ui_blueprints"]

for bp_name, exports in ui.items():
    print(f"=== {bp_name} ({len(exports)} exports) ===")
    for ex in exports:
        cls = str(ex.get("class", ""))
        if "MovieScene" in cls or "CompiledData" in cls:
            continue
        props = ex.get("props", {})
        print(f"  [{ex['export_idx']}] {ex['name']} : {cls} (super={ex.get('super')}, outer={ex.get('outer')})")
        if "Slot" in cls:
            print(f"      slot_props={json.dumps(props, ensure_ascii=False)}")
        elif props:
            short_props = {k: v for k, v in props.items() if k not in ("WidgetStyle", "WidgetBarStyle", "FontL10N_Default", "DebugRichText")}
            print(f"      props={json.dumps(short_props, ensure_ascii=False)}")

print("\n=== UFunc Clusters Matching Quest / WorldMap / NPC / Item / Team / DLC ===")
with open(ROOT / "analysis" / "ufunc_clusters.json", "r", encoding="utf-8") as f:
    clusters = json.load(f)

keywords = ("Quest", "WorldMap", "Friendliness", "Team", "Manager", "DLC", "ConstructWidget", "AddChild", "Create")
for c in clusters:
    names = [fn[0] for fn in c.get("funcs", [])]
    if any(any(kw in n for kw in keywords) for n in names):
        print(f"Cluster {c['table_va']}: {names}")

print("\n=== Headers in ida_decompiled_*.cpp ===")
for fn in ["ida_decompiled_core.cpp", "ida_decompiled_extra.cpp", "ida_decompiled_switches.cpp"]:
    p = ROOT / "analysis" / fn
    if p.exists():
        print(f"-- {fn} --")
        for i, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if line.startswith("// ") and not line.startswith("// =="):
                print(f"  L{i}: {line}")

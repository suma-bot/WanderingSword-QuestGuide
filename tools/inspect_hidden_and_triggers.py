import os
import json
from pak_tool import PakReader
from extract_map_npcs_and_triggers import LazyMemoryUAssetPackage, LazyPakEntryReader, parse_exports_lazy
from uasset_parser import load_all_locres

BASE_DIR = r"D:\GAME\DST\项目资料\临时项目\风云决任务模组"
PAK_EXTRACT = os.path.join(BASE_DIR, "analysis", "pak_extract")
loc_db = load_all_locres(os.path.join(PAK_EXTRACT, "Localization"))
pr = PakReader()

# 1. Inspect ALL exports of LV_25_P.umap (梧桐村) without class filter (skipping meshes/lights) to see how NPCs & Quest triggers are placed!
SKIP = {
    "/Script/Engine.StaticMeshComponent", "/Script/Engine.StaticMeshActor",
    "/Script/JHLevelRuntime.JHInstancedStaticMeshComponent", "/Script/Engine.Texture2D",
    "/Script/Landscape.LandscapeMaterialInstanceConstant", "/Script/Engine.Model",
    "/Script/Engine.BodySetup", "/Script/Engine.BrushComponent",
    "/Script/Landscape.LandscapeComponent", "/Script/Landscape.LandscapeLODStreamingProxy",
    "/Script/Landscape.LandscapeHeightfieldCollisionComponent", "/Script/Engine.BlockingVolume",
    "/Script/Foliage.FoliageInstancedStaticMeshComponent", "/Script/Engine.SceneComponent",
    "/Script/Paper2D.PaperFlipbookComponent", "/Script/Engine.CapsuleComponent",
    "/Script/Engine.AudioComponent", "/Script/Engine.MaterialInstanceDynamic",
    "/Script/Engine.AmbientSound", "/Script/Engine.ParticleSystemComponent",
    "/Script/Engine.BillboardComponent", "/Script/Engine.CharacterMovementComponent",
    "/Script/JH.JHPaperFlipbookComponent", "/Script/NavigationSystem.RecastNavMesh",
    "/Script/Engine.NavigationDataChunkActor", "/Script/Engine.LightmassImportanceVolume",
    "/Script/Engine.PostProcessVolume", "/Script/Engine.SkyLightComponent",
    "/Script/Engine.DirectionalLightComponent", "/Script/Engine.PointLightComponent",
    "/Script/Engine.SpotLightComponent", "/Script/Engine.ExponentialHeightFogComponent",
    "/Script/Engine.AtmosphericFogComponent", "/Script/Engine.DecalComponent",
    "/Script/UMG.WidgetComponent", "/Script/Engine.SphereComponent",
}

for umap_vpath in [
    "Wandering_Sword/Content/JH/Maps/JiangNan/Map25/LV_25_P.umap",
    "Wandering_Sword/Content/JH/Maps/JiangNan/Map20/LV_20_P.umap",
]:
    if umap_vpath not in pr.files:
        # find matching
        matches = [p for p in pr.files if p.endswith(os.path.basename(umap_vpath))]
        if matches:
            umap_vpath = matches[0]
    uexp_vpath = umap_vpath[:-5] + ".uexp"
    pkg = LazyMemoryUAssetPackage(umap_vpath, pr.read_file(umap_vpath), LazyPakEntryReader(pr, uexp_vpath), loc_db)
    exps, _ = parse_exports_lazy(pkg, filter_fn=lambda n, c, s: str(c) not in SKIP, max_export_bytes=256 * 1024)
    print(f"\n=== {umap_vpath}: {len(exps)} non-mesh exports ===")
    by_cls = {}
    for e in exps:
        by_cls.setdefault(str(e["class"]), []).append(e)
    for cls, items in sorted(by_cls.items(), key=lambda x: -len(x[1])):
        sample = items[0]
        print(f"  Class {cls}: count={len(items)}, sample_name={sample['name']}, sample_props={json.dumps(sample['props'], ensure_ascii=False)[:400]}")

# 2. Check sample Quest where Reqs=[] in summary, e.g., 11064 (北望), 11855 (白帝剑器), 12015 (锦蛇青梅), 16000 (异种金蝎), 28000 (东海明珠)
with open(os.path.join(BASE_DIR, "analysis", "quest_master_raw.json"), "r", encoding="utf-8") as f:
    master = json.load(f)["quests"]

for qid in ["11064", "11855", "12015", "16000", "28000", "29500", "30150"]:
    q = master[qid]
    print(f"\n=== Quest {qid}: {q['Name']} (bAutoRequest={q['bAutoRequest']}, ChildCount={q['ChildCount']}) ===")
    print(f"  Descript: {q['Descript']}")
    for st in q["Steps"][:5]:
        print(f"  Step {st['StepId']} ({st['Name']} | {st['EntryText']}): autoReq={st['bAutoRequest']}, reqNPCs={[n['Name'] for n in st['RequestNPCs']]}, reqs={[r['Desc'] for r in st['RequestRequirements']]}, acts={[a['Desc'] for a in st['Actions']]}")

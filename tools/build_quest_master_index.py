import os
import re
import math
import json
from collections import defaultdict

BASE_DIR = r"D:\GAME\DST\项目资料\临时项目\风云决任务模组"
TABLES_DIR = os.path.join(BASE_DIR, "analysis", "tables_json")
MAP_DUMP_PATH = os.path.join(BASE_DIR, "analysis", "map_npcs_and_triggers.json")
OUT_MASTER = os.path.join(BASE_DIR, "analysis", "quest_master_raw.json")
OUT_CITIES = os.path.join(BASE_DIR, "analysis", "city_worldmap_nodes.json")
OUT_SUMMARY = os.path.join(BASE_DIR, "analysis", "quest_master_summary.txt")


def load_table(name):
    with open(os.path.join(TABLES_DIR, f"{name}.json"), "r", encoding="utf-8") as f:
        return json.load(f)


def calc_worldmap_canvas_pos(pos_x: float, pos_y: float, wm_type: int):
    """Exact formula from sub_14113CB50 (BPMV_JHNeoUIWorldMap3_C)."""
    if wm_type == 1:
        cx = math.floor((pos_y - 2320.0) * 0.015655737 + 191.0 + 0.5) + 1435
        cy = math.floor(178.0 - (pos_x + 7850.0) * 0.015614035 + 0.5) + 416
    else:
        cx = math.floor((pos_y + 2930.0) * 0.018428572 + 580.5 + 0.5) + 320
        cy = math.floor(540.0 - (pos_x + 6070.0) * 0.018461538 + 0.5)
    return cx, cy


def main():
    print("Loading JSON DataTables...", flush=True)
    quests = load_table("Quests")
    quest_dlgs = load_table("QuestDlgs")
    global_triggers = load_table("GlobalTrigger")
    npc_talks = load_table("NPCTalks")
    npcs = load_table("NPCs")
    maps = load_table("Maps")
    couriers = load_table("CourierStation")
    items = load_table("Items")
    skills = load_table("Skills")
    guilds = load_table("Guilds")
    achievements = load_table("Achievement")
    pictorials = load_table("PictorialBook")

    npc_names = {int(v["Id"]): v.get("Name", f"NPC_{k}") for k, v in npcs.items() if "Id" in v}
    # Check Item/Skill ID field names
    item_names = {}
    for k, v in items.items():
        iid = v.get("Id", v.get("ItemId", int(k) if k.isdigit() else None))
        if iid is not None:
            item_names[int(iid)] = v.get("Name", v.get("ItemName", f"Item_{iid}"))

    skill_names = {}
    for k, v in skills.items():
        sid = v.get("Id", v.get("SkillId", int(k) if k.isdigit() else None))
        if sid is not None:
            skill_names[int(sid)] = v.get("Name", v.get("SkillName", f"Skill_{sid}"))

    guild_names = {}
    for k, v in guilds.items():
        gid = v.get("Id", v.get("GuildId", int(k) if k.isdigit() else None))
        if gid is not None:
            guild_names[int(gid)] = v.get("Name", v.get("GuildName", f"Guild_{gid}"))

    # 1. Build Map -> WorldMap City Node index
    map_by_name = {}
    coord_groups = defaultdict(list)
    for k, m in maps.items():
        mname = m.get("MapName", "")
        vname = m.get("ViewName", "")
        px = float(m.get("WorldMapPosX", 0.0))
        py = float(m.get("WorldMapPosY", 0.0))
        wtype = int(m.get("WorldMapType", 0))
        cx, cy = calc_worldmap_canvas_pos(px, py, wtype)
        entry = {
            "MapId": m.get("MapId", int(k) if k.isdigit() else k),
            "MapName": mname,
            "ViewName": vname,
            "WorldMapPosX": px,
            "WorldMapPosY": py,
            "WorldMapType": wtype,
            "CanvasX": cx,
            "CanvasY": cy,
            "bInCave": m.get("bInCave", False),
        }
        map_by_name[mname] = entry
        if px != 0.0 or py != 0.0:
            coord_groups[(wtype, round(px, 1), round(py, 1))].append(entry)

    city_nodes = {}
    map_to_city_name = {}
    for (wtype, px, py), group in sorted(coord_groups.items(), key=lambda x: (x[0][0], x[1][0]["MapId"])):
        # Pick primary surface map ViewName (prefer non-cave, shortest base LV_*_P name)
        non_cave = [g for g in group if not g["bInCave"] and g["ViewName"]]
        candidates = non_cave if non_cave else [g for g in group if g["ViewName"]]
        candidates.sort(key=lambda g: (len(g["MapName"]), g["MapId"]))
        primary_name = candidates[0]["ViewName"] if candidates else group[0]["MapName"]
        cx, cy = group[0]["CanvasX"], group[0]["CanvasY"]
        sub_views = sorted(set(g["ViewName"] for g in group if g["ViewName"]))
        sub_maps = [g["MapName"] for g in group]
        node_key = primary_name
        if node_key in city_nodes:
            node_key = f"{primary_name}_{group[0]['MapId']}"
        city_nodes[node_key] = {
            "CityKey": node_key,
            "DisplayName": primary_name,
            "WorldMapType": wtype,
            "WorldMapPosX": px,
            "WorldMapPosY": py,
            "CanvasX": cx,
            "CanvasY": cy,
            "SubViewNames": sub_views,
            "MapNames": sub_maps,
        }
        for g in group:
            map_to_city_name[g["MapName"]] = node_key

    print(f"Built {len(city_nodes)} unique WorldMap city/region nodes from {len(maps)} Maps rows", flush=True)

    # 2. Load map_npcs_and_triggers.json and extract NPC -> Maps & QuestBP -> Maps/Props
    print(f"Loading {MAP_DUMP_PATH}...", flush=True)
    with open(MAP_DUMP_PATH, "r", encoding="utf-8") as f:
        map_dump = json.load(f)

    print("Top 25 umap actor classes:", map_dump["top_umap_classes"][:25], flush=True)
    special_summary = []
    for sp_path, sp_val in sorted(map_dump["special_assets"].items()):
        if sp_val.get("type") == "DataTable":
            special_summary.append(f"  DataTable {sp_path}: {sp_val['row_count']} rows, sample keys={list(sp_val['rows'].keys())[:8]}")
    print(f"Found {len(special_summary)} DataTables in JH/Maps/:\n" + "\n".join(special_summary[:25]), flush=True)

    # Extract NPC placements and Quest/Trigger actors from umap_placements
    npc_to_maps = defaultdict(set)
    quest_to_maps = defaultdict(set)
    umap_sample_props_by_class = {}

    def scan_props_for_ids(mname, cls_str, obj_name, props):
        if cls_str not in umap_sample_props_by_class and props:
            umap_sample_props_by_class[cls_str] = {"map": mname, "name": obj_name, "props": props}
        for pk, pv in props.items():
            pkl = pk.lower()
            if isinstance(pv, int):
                if pkl in ("npcid", "fixnpcid", "charid", "id") and "npc" in (cls_str.lower() + obj_name.lower() + pkl):
                    if pv > 0:
                        npc_to_maps[pv].add(mname)
                elif "questid" in pkl or (pkl == "id" and "quest" in cls_str.lower()):
                    if pv > 0:
                        quest_to_maps[pv].add(mname)
            elif isinstance(pv, list):
                if "npc" in pkl:
                    for elem in pv:
                        if isinstance(elem, int) and elem > 0:
                            npc_to_maps[elem].add(mname)
                        elif isinstance(elem, dict):
                            scan_props_for_ids(mname, cls_str, obj_name, elem)
                elif "quest" in pkl or "req" in pkl or "act" in pkl:
                    for elem in pv:
                        if isinstance(elem, int) and elem > 0 and "quest" in pkl:
                            quest_to_maps[elem].add(mname)
                        elif isinstance(elem, dict):
                            scan_props_for_ids(mname, cls_str, obj_name, elem)
            elif isinstance(pv, dict):
                scan_props_for_ids(mname, cls_str, obj_name, pv)

    for mname, mdata in map_dump["map_placements"].items():
        if "entries" not in mdata:
            continue
        for ent in mdata["entries"]:
            scan_props_for_ids(mname, str(ent.get("class") or ""), str(ent.get("name") or ""), ent.get("props") or {})

    # Also check TB_Tab_Map or BP_NpcPos or any DataTables inside special_assets!
    for sp_path, sp_val in map_dump["special_assets"].items():
        if sp_val.get("type") == "DataTable":
            # Extract map prefix from path if under Maps/<Region>/<MapFolder>/
            for rkey, rval in sp_val["rows"].items():
                if isinstance(rval, dict):
                    npc_id = rval.get("NPCId", rval.get("NpcId", rval.get("Id")))
                    mp_nm = rval.get("MapName", rval.get("LevelName"))
                    if isinstance(npc_id, int) and npc_id > 0 and isinstance(mp_nm, str) and mp_nm:
                        npc_to_maps[npc_id].add(mp_nm)

    # Extract Quest_<id> BP info
    quest_bp_by_id = {}
    q_re = re.compile(r"Quest_(\d+)")
    lv_re = re.compile(r"^(LV_[A-Za-z0-9_]+|Map_?[A-Za-z0-9_]+)$")
    for qpath, qinfo in map_dump["quest_bps"].items():
        if "error" in qinfo:
            continue
        m = q_re.search(os.path.basename(qpath))
        qid = int(m.group(1)) if m else None
        lv_refs = [n for n in qinfo.get("interesting_names", []) if lv_re.match(n)]
        folder_parts = qpath.split("/")
        # e.g. Wandering_Sword/Content/JH/Maps/JiangNan/Map20/Quest/Quest_11001.uasset
        region_hint = "/".join(folder_parts[4:-2]) if len(folder_parts) > 6 else qinfo.get("folder", "")
        entry = {
            "vpath": qpath,
            "region_hint": region_hint,
            "lv_refs": lv_refs,
            "interesting_names": qinfo.get("interesting_names", [])[:40],
            "exports_props": qinfo.get("exports_with_props", []),
        }
        if qid is not None:
            quest_bp_by_id[qid] = entry
            for lv in lv_refs:
                quest_to_maps[qid].add(lv)

    print(f"Mapped {len(npc_to_maps)} NPCIds to maps, {len(quest_bp_by_id)} QuestIds to Quest BPs", flush=True)

    # Map folder hint (e.g. JiangNan/Map20) -> LV_20_P via DefaultFightSetting or umap vpath!
    folder_to_mapname = {}
    for mname, mdata in map_dump["map_placements"].items():
        vp = mdata.get("vpath", "")
        if vp and mname in map_by_name:
            parts = vp.split("/")
            if len(parts) >= 6:
                fhint = "/".join(parts[4:-1])
                # Prefer primary map name (ending in _P or shortest)
                if fhint not in folder_to_mapname or len(mname) < len(folder_to_mapname[fhint]):
                    folder_to_mapname[fhint] = mname

    # Enrich quest_to_maps from folder_to_mapname
    for qid, qbp in quest_bp_by_id.items():
        rh = qbp["region_hint"]
        if rh in folder_to_mapname:
            quest_to_maps[qid].add(folder_to_mapname[rh])

    # 3. Format helper for Requirements & Actions
    quest_raw_title = {}
    for k, q in quests.items():
        qid = int(q["QuestId"])
        nm = q.get("Name", "") or q.get("EntryText", "")
        owner = int(q.get("OwnerQuestId", 0))
        quest_raw_title[qid] = (nm, owner)

    def resolve_quest_label(qid: int) -> str:
        if qid not in quest_raw_title:
            return f"Quest#{qid}"
        nm, owner = quest_raw_title[qid]
        if owner != 0 and owner in quest_raw_title:
            pnm, _ = quest_raw_title[owner]
            if pnm and nm and pnm != nm:
                return f"{pnm}->{nm}({qid})"
            elif pnm:
                return f"{pnm}({qid}[父{owner}])"
        return f"{nm or '未命名'}({qid})"

    def format_req(r: dict) -> dict:
        rtype = str(r.get("Type", "")).replace("ERequirementType::", "")
        rid = int(r.get("Id", 0))
        rnum = float(r.get("Num", 0.0))
        desc = f"{rtype}({rid}, {rnum})"
        if rtype in ("PreQuest", "PreQuestOnHell"):
            st_map = {0: "未接", 1: "进行中", 2: "已失败", 4: "已完成"}
            desc = f"{rtype}: {resolve_quest_label(rid)} == {st_map.get(int(rnum), int(rnum))}"
        elif rtype == "HasQuest":
            desc = f"HasQuest(已接或已完): {resolve_quest_label(rid)}"
        elif rtype == "NoQuest":
            desc = f"NoQuest(截止/互斥未触发): {resolve_quest_label(rid)}"
        elif rtype in ("Item", "SavedItem", "Equip"):
            desc = f"{rtype}: {item_names.get(rid, f'Item#{rid}')}({rid}) >= {int(rnum)}"
        elif rtype == "ItemUp":
            desc = f"ItemUp: {item_names.get(rid, f'Item#{rid}')}({rid}) < {int(rnum)}"
        elif rtype == "Friendliness":
            desc = f"好感度: {npc_names.get(rid, f'NPC#{rid}')}({rid}) >= {int(rnum)}"
        elif rtype == "FriendlinessUp":
            desc = f"好感度上限: {npc_names.get(rid, f'NPC#{rid}')}({rid}) < {int(rnum)}"
        elif rtype == "TeamMember":
            desc = f"队友在队: {npc_names.get(rid, f'NPC#{rid}')}({rid})"
        elif rtype == "SkillLv":
            desc = f"技能等级: {skill_names.get(rid, f'Skill#{rid}')}({rid}) >= {int(rnum)}"
        elif rtype == "GuildHonor":
            desc = f"门派贡献/声望: {guild_names.get(rid, f'Guild#{rid}')} >= {int(rnum)}"
        elif rtype == "Money":
            desc = f"铜钱 > {int(rnum)}"
        return {"Type": rtype, "Id": rid, "Num": rnum, "Desc": desc}

    def format_act(a: dict) -> dict:
        atype = str(a.get("Type", "")).replace("EActionType::", "")
        aid = int(a.get("Id", 0))
        anum = float(a.get("Num", 0.0))
        desc = f"{atype}({aid}, {anum})"
        if atype in ("AddItem", "RemoveItem", "AddEquip"):
            desc = f"{atype}: {item_names.get(aid, f'Item#{aid}')}({aid}) x{int(anum)}"
        elif atype in ("AddSkill", "LearnSkill"):
            desc = f"{atype}: {skill_names.get(aid, f'Skill#{aid}')}({aid}) lv.{int(anum)}"
        elif atype in ("Friendliness", "AddFriendliness", "CFriendliness"):
            desc = f"好感变化: {npc_names.get(aid, f'NPC#{aid}')}({aid}) {anum:+g}"
        elif atype in ("JumpStep", "RequestQuest", "FinishQuest", "FailQuest"):
            desc = f"{atype}: {resolve_quest_label(aid)} -> {int(anum)}"
        elif atype in ("AddTeamMember", "RemoveTeamMember"):
            desc = f"{atype}: {npc_names.get(aid, f'NPC#{aid}')}({aid})"
        return {"Type": atype, "Id": aid, "Num": anum, "Desc": desc}

    # 4. Merge Parent Quests + Child Steps
    children_by_owner = defaultdict(list)
    top_quests = []
    for k, q in quests.items():
        owner = int(q.get("OwnerQuestId", 0))
        if owner == 0:
            top_quests.append(q)
        else:
            children_by_owner[owner].append(q)

    top_quests.sort(key=lambda x: int(x["QuestId"]))
    for owner in children_by_owner:
        children_by_owner[owner].sort(key=lambda x: int(x["QuestId"]))

    def resolve_npc_cities(nid: int):
        mnames = sorted(npc_to_maps.get(nid, set()))
        cities = sorted(set(map_to_city_name[m] for m in mnames if m in map_to_city_name))
        views = sorted(set(map_by_name[m]["ViewName"] for m in mnames if m in map_by_name and map_by_name[m]["ViewName"]))
        return {"NPCId": nid, "Name": npc_names.get(nid, f"NPC#{nid}"), "Maps": mnames, "ViewNames": views, "Cities": cities}

    master_quests = {}
    counts = defaultdict(int)

    for pq in top_quests:
        qid = int(pq["QuestId"])
        cflag = str(pq.get("ClassFlag", "")).replace("EQuestClassFlag::", "")
        bshow = bool(pq.get("bIsShow", False))
        counts[f"{cflag}_show={bshow}"] += 1

        kids = children_by_owner.get(qid, [])
        all_rows = [pq] + kids

        # Collect RequestRequirements from parent + first child step(s)
        parent_reqs = [format_req(r) for r in pq.get("RequestRequirements", [])]
        first_step_reqs = [format_req(r) for r in kids[0].get("RequestRequirements", [])] if kids else []

        # Collect all NPCs involved across parent + children
        req_npcs = list(pq.get("RequestNPCIds", []))
        if not req_npcs and kids:
            req_npcs = list(kids[0].get("RequestNPCIds", []))
        fin_npcs = list(pq.get("FinishNPCIds", []))

        all_npc_ids = set(req_npcs) | set(fin_npcs)
        all_maps = set(quest_to_maps.get(qid, set()))
        steps_summary = []
        all_rewards = []
        all_no_quests = []
        all_pre_quests = []

        for r in (parent_reqs + first_step_reqs):
            if r["Type"] == "NoQuest":
                all_no_quests.append(r)
            elif r["Type"] in ("PreQuest", "PreQuestOnHell", "HasQuest"):
                all_pre_quests.append(r)

        for row in all_rows:
            sqid = int(row["QuestId"])
            for m in quest_to_maps.get(sqid, set()):
                all_maps.add(m)
            for nid in row.get("RequestNPCIds", []) + row.get("FinishNPCIds", []) + row.get("ProcessingNPCIds", []):
                all_npc_ids.add(int(nid))

            s_reqs = [format_req(r) for r in row.get("RequestRequirements", [])]
            f_reqs = [format_req(r) for r in row.get("FinishingRequirements", [])]
            f_acts = [format_act(a) for a in row.get("FinishedActions", [])]
            for idx_opt in range(1, 6):
                opt_txt = row.get(f"OptionText{idx_opt}", "")
                opt_acts = [format_act(a) for a in row.get(f"OptionActions{idx_opt}", [])]
                if opt_acts:
                    for oa in opt_acts:
                        oa["Option"] = opt_txt
                    f_acts.extend(opt_acts)

            for a in f_acts:
                if a["Type"] not in ("JumpStep", "RequestQuest", "FinishQuest"):
                    all_rewards.append(a)

            if sqid != qid:
                bp_info = quest_bp_by_id.get(sqid)
                steps_summary.append({
                    "StepId": sqid,
                    "Name": row.get("Name", ""),
                    "EntryText": row.get("EntryText", ""),
                    "Descript": row.get("Descript", ""),
                    "bIsShow": bool(row.get("bIsShow", False)),
                    "bAutoRequest": bool(row.get("bAutoRequest", False)),
                    "bAutoFinish": bool(row.get("bAutoFinish", False)),
                    "Blueprint": row.get("Blueprint", "None"),
                    "RegionHint": bp_info["region_hint"] if bp_info else "",
                    "RequestNPCs": [resolve_npc_cities(int(x)) for x in row.get("RequestNPCIds", [])],
                    "FinishNPCs": [resolve_npc_cities(int(x)) for x in row.get("FinishNPCIds", [])],
                    "RequestRequirements": s_reqs,
                    "FinishingRequirements": f_reqs,
                    "Actions": f_acts,
                })

        inferred_cities = sorted(set(map_to_city_name[m] for m in all_maps if m in map_to_city_name))
        inferred_views = sorted(set(map_by_name[m]["ViewName"] for m in all_maps if m in map_by_name and map_by_name[m]["ViewName"]))
        bp_parent = quest_bp_by_id.get(qid)

        master_quests[str(qid)] = {
            "QuestId": qid,
            "Name": pq.get("Name", ""),
            "EntryText": pq.get("EntryText", ""),
            "Descript": pq.get("Descript", ""),
            "ClassFlag": cflag,
            "bIsShow": bshow,
            "QuestType": pq.get("QuestType", 0),
            "bAutoRequest": bool(pq.get("bAutoRequest", False)),
            "Blueprint": pq.get("Blueprint", "None"),
            "RegionHint": bp_parent["region_hint"] if bp_parent else (steps_summary[0]["RegionHint"] if steps_summary else ""),
            "RequestNPCs": [resolve_npc_cities(int(x)) for x in req_npcs],
            "FinishNPCs": [resolve_npc_cities(int(x)) for x in fin_npcs],
            "AllInvolvedNPCs": [resolve_npc_cities(int(x)) for x in sorted(all_npc_ids) if x > 0],
            "Maps": sorted(all_maps),
            "ViewNames": inferred_views,
            "Cities": inferred_cities,
            "ParentRequestRequirements": parent_reqs,
            "FirstStepRequestRequirements": first_step_reqs,
            "PreQuestSummary": all_pre_quests,
            "NoQuestCutoffs": all_no_quests,
            "RewardsSummary": all_rewards,
            "ChildCount": len(kids),
            "Steps": steps_summary,
        }

    # Check GlobalTrigger references to quests (reveals automatic failure/skip rules!)
    formatted_global_triggers = []
    for gk, gv in global_triggers.items():
        req_groups = []
        for rg in gv.get("Reqs", []):
            req_groups.append([format_req(r) for r in rg.get("Requirements", [])])
        acts = [format_act(a) for a in gv.get("Acts", [])]
        formatted_global_triggers.append({
            "Id": gv.get("Id", gk),
            "TriggerType": gv.get("TriggerType", ""),
            "ReqGroups": req_groups,
            "Acts": acts,
        })

    # Save city_worldmap_nodes.json
    with open(OUT_CITIES, "w", encoding="utf-8") as wf:
        json.dump(city_nodes, wf, ensure_ascii=False, indent=2)

    # Save quest_master_raw.json
    master_out = {
        "counts": dict(counts),
        "global_triggers": formatted_global_triggers,
        "umap_sample_classes": umap_sample_props_by_class,
        "quests": master_quests,
    }
    with open(OUT_MASTER, "w", encoding="utf-8") as wf:
        json.dump(master_out, wf, ensure_ascii=False, indent=2)

    # Write human-readable summary report of all Shown Main Quests, Shown Side Quests, and Hidden Quests!
    lines = []
    lines.append(f"=== QUEST COUNTS: {dict(counts)} ===\n")
    lines.append(f"=== WORLD MAP CITIES ({len(city_nodes)}) ===")
    for ck, cv in city_nodes.items():
        lines.append(f"  [{cv['WorldMapType']}] {ck} ({cv['DisplayName']}) -> Canvas({cv['CanvasX']}, {cv['CanvasY']}) SubViews={cv['SubViewNames']}")

    lines.append("\n=== SHOWN MAIN QUESTS (Primary, bIsShow=True) ===")
    for qid_s, q in master_quests.items():
        if q["ClassFlag"] == "Primary" and q["bIsShow"]:
            reqs = [r["Desc"] for r in (q["ParentRequestRequirements"] + q["FirstStepRequestRequirements"])]
            lines.append(f"  [{q['QuestId']}] {q['Name']} | Steps={q['ChildCount']} | Cities={q['Cities']} | Reqs={reqs}")

    lines.append("\n=== SHOWN SIDE QUESTS (Secondary, bIsShow=True) ===")
    for qid_s, q in master_quests.items():
        if q["ClassFlag"] == "Secondary" and q["bIsShow"]:
            reqs = [r["Desc"] for r in (q["ParentRequestRequirements"] + q["FirstStepRequestRequirements"])]
            rnpcs = [f"{n['Name']}({n['NPCId']}@{n['Cities']})" for n in q["RequestNPCs"]]
            lines.append(f"  [{q['QuestId']}] {q['Name']} | NPC={rnpcs} | Cities={q['Cities']} | Region={q['RegionHint']} | Reqs={reqs}")

    lines.append("\n=== HIDDEN QUESTS (bIsShow=False, Primary & Secondary) ===")
    for qid_s, q in master_quests.items():
        if not q["bIsShow"]:
            reqs = [r["Desc"] for r in (q["ParentRequestRequirements"] + q["FirstStepRequestRequirements"])]
            rnpcs = [f"{n['Name']}({n['NPCId']})" for n in q["RequestNPCs"]]
            lines.append(f"  [{q['QuestId']}][{q['ClassFlag']}] {q['Name'] or q['EntryText'] or '(no name)'} | Steps={q['ChildCount']} | NPC={rnpcs} | Cities={q['Cities']} | Region={q['RegionHint']} | Reqs={reqs}")

    lines.append("\n=== GLOBAL TRIGGERS ===")
    for gt in formatted_global_triggers:
        lines.append(f"  GT[{gt['Id']}] ({gt['TriggerType']}): Acts={[a['Desc'] for a in gt['Acts']]} <= Reqs={[[r['Desc'] for r in rg] for rg in gt['ReqGroups']]}")

    with open(OUT_SUMMARY, "w", encoding="utf-8") as wf:
        wf.write("\n".join(lines))

    print(f"Saved {OUT_CITIES}, {OUT_MASTER}, and {OUT_SUMMARY} ({len(lines)} summary lines)!", flush=True)


if __name__ == "__main__":
    main()

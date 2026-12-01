import os
import re
import json
from collections import defaultdict

BASE_DIR = r"D:\GAME\DST\项目资料\临时项目\风云决任务模组"
TABLES_DIR = os.path.join(BASE_DIR, "analysis", "tables_json")
MAP_DUMP_PATH = os.path.join(BASE_DIR, "analysis", "map_npcs_and_triggers.json")
CITIES_PATH = os.path.join(BASE_DIR, "analysis", "city_worldmap_nodes.json")
OUT_GRAPH = os.path.join(BASE_DIR, "analysis", "complete_trigger_graph.json")
OUT_REPORT = os.path.join(BASE_DIR, "analysis", "complete_quest_catalog.txt")


def load_table(name):
    with open(os.path.join(TABLES_DIR, f"{name}.json"), "r", encoding="utf-8") as f:
        return json.load(f)


def main():
    quests = load_table("Quests")
    npcs = load_table("NPCs")
    maps = load_table("Maps")
    items = load_table("Items")
    skills = load_table("Skills")
    with open(CITIES_PATH, "r", encoding="utf-8") as f:
        city_nodes = json.load(f)
    with open(MAP_DUMP_PATH, "r", encoding="utf-8") as f:
        map_dump = json.load(f)

    npc_names = {int(v["Id"]): v.get("Name", f"NPC_{k}") for k, v in npcs.items() if "Id" in v}
    item_names = {int(v.get("Id", k)): v.get("Name", f"Item_{k}") for k, v in items.items() if str(v.get("Id", k)).isdigit()}
    skill_names = {int(v.get("Id", k)): v.get("Name", f"Skill_{k}") for k, v in skills.items() if str(v.get("Id", k)).isdigit()}

    # Build folder -> city AND prefix -> city mapping so sublevels like LV_25_NPC / LV_26_Quest resolve 100%!
    map_to_city = {}
    for ck, cnode in city_nodes.items():
        for mn in cnode["MapNames"]:
            map_to_city[mn] = ck

    folder_to_city = {}
    for mname, mdata in map_dump["map_placements"].items():
        vp = mdata.get("vpath", "")
        if mname in map_to_city and vp:
            folder = os.path.dirname(vp)
            # Keep primary city for folder
            if folder not in folder_to_city:
                folder_to_city[folder] = map_to_city[mname]

    # Resolve every umap in map_placements to its city!
    umap_to_city = {}
    for mname, mdata in map_dump["map_placements"].items():
        if mname in map_to_city:
            umap_to_city[mname] = map_to_city[mname]
            continue
        vp = mdata.get("vpath", "")
        folder = os.path.dirname(vp)
        if folder in folder_to_city:
            umap_to_city[mname] = folder_to_city[folder]
            continue
        # Fallback: strip _NPC, _Quest, _Sound, _Light, _Design, _S1, etc. and check prefix_P
        base_m = re.sub(r"(_NPC|_Quest|_Design|_Art|_Audio|_FX|_Light|_Sub.*|_S\d+)$", "", mname, flags=re.IGNORECASE)
        if base_m in map_to_city:
            umap_to_city[mname] = map_to_city[base_m]
        elif (base_m + "_P") in map_to_city:
            umap_to_city[mname] = map_to_city[base_m + "_P"]

    print(f"Resolved {len(umap_to_city)}/{len(map_dump['map_placements'])} umap sublevels to WorldMap cities!", flush=True)

    # Map every step QuestId -> parent OwnerQuestId (or itself if OwnerQuestId==0)
    step_to_root = {}
    quest_names = {}
    for k, q in quests.items():
        qid = int(q["QuestId"])
        owner = int(q.get("OwnerQuestId", 0))
        step_to_root[qid] = owner if owner != 0 else qid
        quest_names[qid] = q.get("Name", "") or q.get("EntryText", "")

    def qlabel(qid: int) -> str:
        root = step_to_root.get(qid, qid)
        rname = quest_names.get(root, "")
        sname = quest_names.get(qid, "")
        if root != qid:
            return f"{rname or f'Q#{root}'}[{root}]->{sname or ''}[{qid}]"
        return f"{rname or f'Q#{qid}'}[{qid}]"

    def fmt_req(r: dict) -> str:
        t = str(r.get("Type", "")).replace("ERequirementType::", "")
        i = int(r.get("Id", 0))
        n = float(r.get("Num", 0.0))
        if t in ("PreQuest", "PreQuestOnHell"):
            st = {0: "未接", 1: "进行中", 2: "失败", 4: "完成"}.get(int(n), str(int(n)))
            return f"{t}({qlabel(i)}=={st})"
        if t == "NoQuest":
            return f"NoQuest(截止:{qlabel(i)})"
        if t == "HasQuest":
            return f"HasQuest({qlabel(i)})"
        if t == "Friendliness":
            return f"好感({npc_names.get(i, i)}>={int(n)})"
        if t == "FriendlinessUp":
            return f"好感({npc_names.get(i, i)}<{int(n)})"
        if t == "TeamMember":
            return f"在队({npc_names.get(i, i)})"
        if t in ("Item", "SavedItem", "Equip"):
            return f"{t}({item_names.get(i, i)}>={int(n)})"
        if t == "SkillLv":
            return f"技能({skill_names.get(i, i)}>={int(n)})"
        if t == "Money":
            return f"铜钱>{int(n)}"
        return f"{t}({i},{n:g})"

    # 1. Extract ALL BP_SceneNPC placements AND ALL JHTriggerBox / RequirementActionSettings across all 589 umaps!
    npc_cities = defaultdict(set)
    npc_maps = defaultdict(set)
    trigger_edges_to_quest = defaultdict(list)  # root_qid -> list of trigger box sources

    for mname, mdata in map_dump["map_placements"].items():
        city = umap_to_city.get(mname, "")
        for ent in mdata.get("entries", []):
            cls = str(ent.get("class") or "")
            prp = ent.get("props") or {}
            # Scene NPC
            if "SceneNPC" in cls or "NPCId" in prp:
                nid = prp.get("NPCId")
                if isinstance(nid, int) and nid > 0:
                    npc_maps[nid].add(mname)
                    if city:
                        npc_cities[nid].add(city)
            # TriggerBox or actor with RequirementActionSettings
            ras = prp.get("RequirementActionSettings")
            if isinstance(ras, list):
                for idx_s, setting in enumerate(ras):
                    if not isinstance(setting, dict):
                        continue
                    reqs = setting.get("Requirements", [])
                    acts = setting.get("Actions", [])
                    for a in acts:
                        if not isinstance(a, dict):
                            continue
                        at = str(a.get("Type", "")).replace("EActionType::", "")
                        aid = int(a.get("Id", 0))
                        anum = float(a.get("Num", 0.0))
                        if at in ("JumpStep", "CQuestStep") and aid > 0:
                            root_q = step_to_root.get(aid, aid)
                            trigger_edges_to_quest[root_q].append({
                                "Source": f"MapTrigger@{city or mname}({mname}:{ent.get('name')})",
                                "City": city,
                                "Map": mname,
                                "TargetStep": aid,
                                "TargetState": int(anum),
                                "Reqs": [fmt_req(r) for r in reqs if isinstance(r, dict)],
                                "RawReqs": reqs,
                            })

    print(f"Mapped {len(npc_cities)} NPCs to exact WorldMap cities via sublevels!", flush=True)
    print(f"Extracted MapTrigger edges into {len(trigger_edges_to_quest)} root quests!", flush=True)

    # 2. Extract Quest -> Quest incoming activation edges (from FinishedActions / OptionActions / ProcessedActions)
    quest_incoming_edges = defaultdict(list)
    for k, q in quests.items():
        src_qid = int(q["QuestId"])
        src_root = step_to_root[src_qid]
        all_act_lists = [q.get("FinishedActions", []), q.get("FailedActions", [])]
        for i in range(1, 6):
            all_act_lists.append(q.get(f"OptionActions{i}", []))
        for i in range(1, 4):
            all_act_lists.append(q.get(f"ProcessedActions{i}", []))
        src_reqs = [fmt_req(r) for r in q.get("RequestRequirements", [])]
        for act_list in all_act_lists:
            for a in act_list:
                if not isinstance(a, dict):
                    continue
                at = str(a.get("Type", "")).replace("EActionType::", "")
                aid = int(a.get("Id", 0))
                anum = float(a.get("Num", 0.0))
                if at in ("JumpStep", "CQuestStep") and aid > 0:
                    dst_root = step_to_root.get(aid, aid)
                    if dst_root != src_root:
                        quest_incoming_edges[dst_root].append({
                            "FromQuest": qlabel(src_qid),
                            "FromRootId": src_root,
                            "FromStepId": src_qid,
                            "TargetStep": aid,
                            "TargetState": int(anum),
                            "FromStepReqs": src_reqs,
                        })

    print(f"Extracted cross-quest JumpStep/CQuestStep edges into {len(quest_incoming_edges)} root quests!", flush=True)

    # 3. Build complete catalog for all 248 Shown Side Quests + all 183 Hidden Secondary Quests + 60 Shown Main Quests!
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

    catalog = {}
    report_lines = []

    for pq in top_quests:
        qid = int(pq["QuestId"])
        cflag = str(pq.get("ClassFlag", "")).replace("EQuestClassFlag::", "")
        bshow = bool(pq.get("bIsShow", False))
        kids = children_by_owner.get(qid, [])
        all_rows = [pq] + kids

        # Collect NPCs and their resolved cities
        req_npc_ids = list(pq.get("RequestNPCIds", []))
        if not req_npc_ids:
            for kd in kids[:3]:
                if kd.get("RequestNPCIds"):
                    req_npc_ids = list(kd.get("RequestNPCIds"))
                    break

        involved_npcs = []
        seen_nids = set()
        cities_set = set()
        for row in all_rows:
            for nid in row.get("RequestNPCIds", []) + row.get("FinishNPCIds", []) + row.get("ProcessingNPCIds", []):
                nid = int(nid)
                if nid > 0 and nid not in seen_nids:
                    seen_nids.add(nid)
                    nc = sorted(npc_cities.get(nid, set()))
                    cities_set.update(nc)
                    involved_npcs.append({"NPCId": nid, "Name": npc_names.get(nid, f"NPC#{nid}"), "Cities": nc})

        for mt in trigger_edges_to_quest.get(qid, []):
            if mt["City"]:
                cities_set.add(mt["City"])

        # Collect ALL external PreQuest / NoQuest / Friendliness / TeamMember / Item / DLC requirements across parent + early steps + map triggers
        ext_reqs = []
        seen_req_str = set()
        for row in all_rows[:4]:
            for r in row.get("RequestRequirements", []):
                rt = str(r.get("Type", "")).replace("ERequirementType::", "")
                rid = int(r.get("Id", 0))
                # Skip internal self-step PreQuest/NoQuest unless NoQuest is self-once guard
                if rt in ("PreQuest", "HasQuest", "NoQuest") and step_to_root.get(rid, rid) == qid:
                    continue
                s = fmt_req(r)
                if s not in seen_req_str:
                    seen_req_str.add(s)
                    ext_reqs.append({"Formatted": s, "Raw": r})

        # Also check all steps for NoQuest external cutoffs!
        ext_cutoffs = []
        for row in all_rows:
            for r in row.get("RequestRequirements", []):
                rt = str(r.get("Type", "")).replace("ERequirementType::", "")
                rid = int(r.get("Id", 0))
                if rt == "NoQuest" and step_to_root.get(rid, rid) != qid:
                    s = fmt_req(r)
                    if s not in ext_cutoffs:
                        ext_cutoffs.append(s)

        # Collect rewards (items, skills, favorability)
        rewards = []
        for row in all_rows:
            acts = list(row.get("FinishedActions", []))
            for oi in range(1, 6):
                acts.extend(row.get(f"OptionActions{oi}", []))
            for a in acts:
                at = str(a.get("Type", "")).replace("EActionType::", "")
                aid = int(a.get("Id", 0))
                anum = float(a.get("Num", 0.0))
                if at == "CItem" and anum > 0:
                    rewards.append(f"物品:{item_names.get(aid, aid)}x{int(anum)}")
                elif at in ("CSkill", "LearnSkill", "AddSkill"):
                    rewards.append(f"武学:{skill_names.get(aid, aid)}")
                elif at == "CYHD" and anum != 0:
                    rewards.append(f"好感:{npc_names.get(aid, aid)}{anum:+g}")
                elif at == "CMoney" and anum > 0:
                    rewards.append(f"铜钱+{int(anum)}")

        start_npcs_fmt = [f"{npc_names.get(int(x), x)}({x}@{sorted(npc_cities.get(int(x), set()))})" for x in req_npc_ids]

        entry = {
            "QuestId": qid,
            "Name": pq.get("Name", ""),
            "Descript": pq.get("Descript", ""),
            "ClassFlag": cflag,
            "bIsShow": bshow,
            "ChildCount": len(kids),
            "StartNPCs": start_npcs_fmt,
            "InvolvedNPCs": involved_npcs,
            "Cities": sorted(cities_set),
            "ExternalReqs": [x["Formatted"] for x in ext_reqs],
            "RawExternalReqs": [x["Raw"] for x in ext_reqs],
            "ExternalCutoffs": ext_cutoffs,
            "MapTriggers": trigger_edges_to_quest.get(qid, []),
            "IncomingQuestEdges": quest_incoming_edges.get(qid, []),
            "Rewards": sorted(set(rewards)),
            "StepNames": [f"{st['QuestId']}:{st.get('Name') or st.get('EntryText') or ''}" for st in kids if st.get("Name") or st.get("EntryText")],
        }
        catalog[str(qid)] = entry

        if cflag == "Secondary" and bshow:
            mt_short = [f"{m['Source']}{m['Reqs']}" for m in entry["MapTriggers"][:3]]
            in_short = [f"{e['FromQuest']}->{e['TargetState']}" for e in entry["IncomingQuestEdges"][:3]]
            report_lines.append(
                f"[{qid}] {entry['Name']} | StartNPC={start_npcs_fmt} | Cities={entry['Cities']}\n"
                f"    Reqs={entry['ExternalReqs']} | Cutoffs={entry['ExternalCutoffs']}\n"
                f"    MapTriggers={mt_short} | FromQuests={in_short}\n"
                f"    Rewards={entry['Rewards'][:10]}"
            )

    report_lines.append("\n================ HIDDEN SECONDARY QUESTS WITH TRIGGERS/NPCS ================")
    for pq in top_quests:
        qid = int(pq["QuestId"])
        e = catalog[str(qid)]
        if e["ClassFlag"] == "Secondary" and not e["bIsShow"]:
            if e["ChildCount"] > 0 or e["StartNPCs"] or e["MapTriggers"] or e["IncomingQuestEdges"]:
                mt_short = [f"{m['Source']}{m['Reqs']}" for m in e["MapTriggers"][:2]]
                in_short = [f"{x['FromQuest']}->{x['TargetState']}" for x in e["IncomingQuestEdges"][:2]]
                report_lines.append(
                    f"[H:{qid}] {e['Name'] or '(无名隐藏事件)'} (Steps={e['ChildCount']}) | StartNPC={e['StartNPCs']} | Cities={e['Cities']}\n"
                    f"    Reqs={e['ExternalReqs']} | Cutoffs={e['ExternalCutoffs']}\n"
                    f"    MapTriggers={mt_short} | FromQuests={in_short} | Rewards={e['Rewards'][:8]}"
                )

    with open(OUT_GRAPH, "w", encoding="utf-8") as wf:
        json.dump({"npc_cities": {str(k): sorted(v) for k, v in npc_cities.items()}, "catalog": catalog}, wf, ensure_ascii=False, indent=2)

    with open(OUT_REPORT, "w", encoding="utf-8") as wf:
        wf.write("\n".join(report_lines))

    print(f"Saved {OUT_GRAPH} and {OUT_REPORT} ({len(report_lines)} entries)!", flush=True)


if __name__ == "__main__":
    main()

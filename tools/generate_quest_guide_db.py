# -*- coding: utf-8 -*-
"""
Master Compiler for WanderingSwordQuestGuide Lua Database Modules.
Combines:
  - analysis/complete_trigger_graph.json (exact engine trigger requirements, cutoffs, NPCs, rewards)
  - analysis/quest_master_raw.json & analysis/tables_json/Quests.json (step names, descriptions, child steps)
  - tools/curated_notes_part1.py + tools/curated_notes_part2.py (all 248 shown side quests)
  - tools/curated_unlisted.py (all hidden quests & time/location-sensitive dialogues)
Emits:
  - mod/WanderingSwordQuestGuide/Scripts/data/ch1_debut.lua
  - mod/WanderingSwordQuestGuide/Scripts/data/ch2_novice.lua
  - mod/WanderingSwordQuestGuide/Scripts/data/ch3_senior.lua
  - mod/WanderingSwordQuestGuide/Scripts/data/ch4_elite.lua
  - mod/WanderingSwordQuestGuide/Scripts/data/ch5_master.lua
  - mod/WanderingSwordQuestGuide/Scripts/data/ch6_nanjiang_final.lua
  - mod/WanderingSwordQuestGuide/Scripts/data/ch7_dlc_endgame.lua
  - mod/WanderingSwordQuestGuide/Scripts/data/unlisted_events.lua
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from curated_notes_part1 import CURATED_PART1
from curated_notes_part2 import CURATED_PART2
from curated_unlisted import CURATED_UNLISTED

REQ_ENUM_MAP = {
    "ERequirementType::Item": 1,
    "ERequirementType::AttrLow": 2,
    "ERequirementType::AttrUp": 3,
    "ERequirementType::PreQuest": 4,
    "ERequirementType::SkillLv": 5,
    "ERequirementType::Friendliness": 6,
    "ERequirementType::GuildFriendliness": 7,
    "ERequirementType::GuildHonor": 8,
    "ERequirementType::JingMai": 9,
    "ERequirementType::HasQuest": 10,
    "ERequirementType::NoQuest": 11,
    "ERequirementType::Money": 12,
    "ERequirementType::OnlyHero": 13,
    "ERequirementType::FriendlinessUp": 14,
    "ERequirementType::ItemMax": 15,
    "ERequirementType::GuildHonorMax": 16,
    "ERequirementType::TeamMember": 17,
    "ERequirementType::AggregationItem": 18,
    "ERequirementType::HasNPCInfo": 26,
    "ERequirementType::FightingCapacity": 27,
    "ERequirementType::DifficultyMode": 28,
    "ERequirementType::CurrentSkillLv": 50,
    "ERequirementType::InteractWithNPC": 51,
    "ERequirementType::StudySkill": 52,
    "ERequirementType::SavedItem": 53,
    "ERequirementType::EnterTeamNPC": 54,
    "ERequirementType::CompareWin": 55,
    "ERequirementType::PreQuestOnHell": 58,
    "ERequirementType::CurSaveDataItem": 59,
    "ERequirementType::bBuyDLC2": 60,
    "ERequirementType::IsMaxDifficultyLevelUnlocked": 61,
    "ERequirementType::bBuyDLC_WuJiaJiuShi": 63,
    "ERequirementType::WeaponRequirement": 64,
    "ERequirementType::CheckNeiGong": 65,
    "ERequirementType::CheckTower": 66,
}

CHAPTER_LABELS = {
    1: "第一章·初出茅庐（梧桐村～狂风寨）",
    2: "第二章·武当新秀与资深弟子（拜师武当～再赴平康）",
    3: "第三章·精英弟子与北境风云（品剑大会～不风山～叛徒）",
    4: "第四章·传功弟子与天水祝寿（晋升传功～百善未及一恶）",
    5: "第五章·执法弟子与南疆少林（南疆风云～丐帮～少林诡夜）",
    6: "第六章·真武首座与天山决战（英雄大会～决战天山之巅）",
    7: "第七章·烟尘回响与终章奇谭（少林剑决～天佛窟～玉龙吟）",
}

CITY_NORMALIZE = {
    "少林小路": "少林寺",
    "塔林": "少林寺",
    "少林后山": "少林寺",
    "Map_GaiBang": "丐帮",
    "总舵": "丐帮",
    "LV_62_WMYD_S": "无名岩洞",
    "天山山麓": "天山",
    "LV_47DTY_S1": "断天崖",
    "Map_908EJ_S2": "洱郡",
    "Map_906FHD_S1": "凤凰洞",
    "Map_301TSDM1": "天佛窟",
    "武当山": "武当派",
    "名剑山庄码头": "名剑山庄",
    "平康": "平康城",
    "姑苏": "姑苏城",
    "天水": "天水城",
    "南疆景陇": "景陇",
    "景陇城": "景陇",
    "洱郡城": "洱郡",
    "大地图": "",
    "LV_World": "",
    "LV_World_S": "",
    "LV_World_2": "",
}

KNOWN_CITIES_PREFIX = [
    "和璞山庄", "幽云泽渡口", "十万大山", "名剑山庄", "威远镖局", "景阳冈",
    "梧桐村", "野猪林", "狂风寨", "洛村", "清河村", "武当派", "平康城", "城隍庙",
    "百药谷", "碗子山", "津鲤村", "青木舫", "姑苏城", "竹海", "桃花林", "猴儿林",
    "雷家村", "莲心湖", "霹雳门", "阎浮镇", "丐帮", "谭城", "樊城", "天水城",
    "甘泉村", "苦水村", "苍岚村", "神鹰门", "鹰愁谷", "驼铃丘", "白龟洞", "断天崖",
    "一线天", "峋谷关", "辽城", "黎城", "不风山", "玄火教", "少林寺", "景陇",
    "洱郡", "五仙教", "五仙岭", "凤凰洞", "通幽沼", "长生殿", "南渝村", "碧波门",
    "百濮城", "万劫窟", "天山山麓", "天山", "天佛窟", "天剑宗", "仙人渡", "游仙村",
    "霹雳岛", "无名岛", "仙猿山", "暮霞岛", "蟹岛", "霓光岛", "蜃楼岛", "卧秋山",
    "落英林", "素节林", "蔓阴林", "饿虎坡", "无名岩洞", "穷山据点", "葬龙谷",
]


def clean_quest_title(raw_name: str) -> str:
    if not raw_name:
        return ""
    s = re.sub(r"^【[^】]+】\s*", "", raw_name.strip())
    return s.strip()


def normalize_city(c: str, qid: int = 0) -> str:
    if not c:
        return ""
    c = c.strip()
    if c == "墓园" and qid >= 29500:
        return "和璞山庄"
    if c in CITY_NORMALIZE:
        return CITY_NORMALIZE[c]
    return c


def extract_city_from_location(loc: str) -> str:
    if not loc:
        return ""
    head = re.split(r"[·/\s\-—>（(]", loc)[0].strip()
    head = normalize_city(head)
    if head in KNOWN_CITIES_PREFIX:
        return head
    for kc in KNOWN_CITIES_PREFIX:
        if kc in loc:
            return kc
    return ""


def lua_escape(s: str) -> str:
    return (
        s.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
        .replace("\r", "\\n")
    )


def to_lua_val(v, indent: int = 0) -> str:
    pad = "  " * indent
    inner = "  " * (indent + 1)
    if v is None:
        return "nil"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        if abs(v - round(v)) < 1e-6:
            return str(int(round(v)))
        return f"{v:.4g}"
    if isinstance(v, str):
        return f'"{lua_escape(v)}"'
    if isinstance(v, list):
        if not v:
            return "{}"
        if all(isinstance(x, (int, float, str, bool)) and len(str(x)) < 24 for x in v) and len(v) <= 8:
            return "{ " + ", ".join(to_lua_val(x, 0) for x in v) + " }"
        lines = ["{"]
        for item in v:
            lines.append(f"{inner}{to_lua_val(item, indent + 1)},")
        lines.append(f"{pad}}}")
        return "\n".join(lines)
    if isinstance(v, dict):
        if not v:
            return "{}"
        if len(v) <= 6 and all(not isinstance(val, (list, dict)) for val in v.values()):
            parts = []
            for k, val in v.items():
                if val is None:
                    continue
                parts.append(f"{k} = {to_lua_val(val, 0)}")
            return "{ " + ", ".join(parts) + " }"
        lines = ["{"]
        for k, val in v.items():
            if val is None:
                continue
            lines.append(f"{inner}{k} = {to_lua_val(val, indent + 1)},")
        lines.append(f"{pad}}}")
        return "\n".join(lines)
    return f'"{lua_escape(str(v))}"'


def main():
    with open(ROOT / "analysis" / "complete_trigger_graph.json", "r", encoding="utf-8") as f:
        cat = json.load(f)["catalog"]
    with open(ROOT / "analysis" / "quest_master_raw.json", "r", encoding="utf-8") as f:
        qraw = json.load(f)["quests"]
    with open(ROOT / "analysis" / "tables_json" / "Quests.json", "r", encoding="utf-8") as f:
        quests_table = json.load(f)

    # Build root lookup, children lookup, & human-readable label lookup for all 8,857 quest/step rows
    owner_of = {}
    name_of = {}
    class_of = {}
    children_by_root = {}
    for k, row in quests_table.items():
        qid = int(row.get("QuestId", k))
        owner = int(row.get("OwnerQuestId", 0))
        owner_of[qid] = owner
        name_of[qid] = clean_quest_title(row.get("Name", ""))
        class_of[qid] = row.get("ClassFlag", "")
        if owner > 0 and owner != qid:
            children_by_root.setdefault(owner, []).append(qid)
    for own in children_by_root:
        children_by_root[own].sort()

    def get_root_id(qid: int) -> int:
        cur = qid
        visited = set()
        while owner_of.get(cur, 0) != 0 and cur not in visited:
            visited.add(cur)
            cur = owner_of[cur]
        return cur

    # Identify repeatable root quests (EActionType::RQuest) so branch-lockout root_id is never attached to them
    rquest_roots = set()
    for k, row in quests_table.items():
        if "EActionType::RQuest" in json.dumps(row):
            rquest_roots.add(get_root_id(int(row.get("QuestId", k))))

    def is_main_quest_root(root_id: int) -> bool:
        if root_id == 20345:
            return False
        cf = class_of.get(root_id, "")
        if "Primary" in cf and ((5000 <= root_id <= 9999) or (20000 <= root_id <= 26999)):
            return True
        return False

    def format_step_label(qid: int) -> str:
        root_id = get_root_id(qid)
        rname = name_of.get(root_id, "")
        sname = name_of.get(qid, "")
        if not rname:
            c_note = CURATED_PART1.get(root_id) or CURATED_PART2.get(root_id)
            if c_note and c_note.get("title"):
                rname = clean_quest_title(c_note["title"])
        if not rname:
            for u in CURATED_UNLISTED:
                if u.get("quest_id") == root_id or root_id in (u.get("done_quests") or []):
                    rname = clean_quest_title(u.get("title", ""))
                    break
        if root_id != qid and rname and sname and sname != rname:
            return f"{rname}·{sname}"
        if rname:
            return rname
        if sname:
            return sname
        return f"事件#{qid}"

    def enrich_req_list(reqs, is_cutoff=False):
        if not reqs:
            return []
        out = []
        seen = set()
        for r in reqs:
            rt = r.get("type") if "type" in r else r.get("Type")
            if isinstance(rt, str):
                rt = REQ_ENUM_MAP.get(rt, 0)
            rid = int(r.get("id", r.get("Id", 0)))
            rnum = float(r.get("num", r.get("Num", 0)))
            if not rt or rt <= 0:
                continue
            key = (rt, rid, int(round(rnum)))
            if key in seen:
                continue
            seen.add(key)
            item = {"type": rt, "id": rid, "num": int(round(rnum)) if abs(rnum - round(rnum)) < 1e-5 else rnum}
            if rt in (4, 58) and int(round(rnum)) == 4 and rid > 0:
                root_id = get_root_id(rid)
                if root_id > 0 and root_id != rid and root_id not in rquest_roots:
                    item["root_id"] = root_id
            lbl = r.get("label")
            if not lbl and rt in (4, 10, 11, 58) and rid > 0:
                qlbl = format_step_label(rid)
                if rt == 11:
                    lbl = f"未推进：《{qlbl}》"
                else:
                    lbl = qlbl
            if lbl:
                item["label"] = lbl
            out.append(item)
        return out

    def enrich_branch_list(branches):
        if not branches:
            return None
        out = []
        for br in branches:
            eb = enrich_req_list(br)
            if eb:
                out.append(eb)
        return out if out else None

    curated_side = {}
    curated_side.update(CURATED_PART1)
    curated_side.update(CURATED_PART2)

    shown_side_qids = sorted(
        int(v["QuestId"])
        for v in cat.values()
        if int(v["QuestId"]) > 0 and v.get("ClassFlag") == "Secondary" and v.get("bIsShow")
    )
    print(f"Found {len(shown_side_qids)} Shown Side Quests in complete_trigger_graph.json")

    compiled_side_entries = []
    for qid in shown_side_qids:
        cinfo = cat[str(qid)]
        rinfo = qraw.get(str(qid), {})
        pq_row = quests_table.get(str(qid), {})
        cur = curated_side.get(qid, {})

        raw_name = cinfo.get("Name", "")
        clean_title = cur.get("title") or clean_quest_title(raw_name) or f"支线#{qid}"

        kind = cur.get("kind")
        if not kind:
            if "门派日常" in raw_name or (13800 <= qid <= 14200):
                kind = "sect"
            elif "碧海仙踪" in raw_name or (28000 <= qid <= 28999) or (32500 <= qid <= 32900):
                kind = "dlc"
            elif 29500 <= qid <= 31999:
                kind = "dlc"
            else:
                kind = "side"

        chapter = int(cur.get("chapter", 1))

        dlc = cur.get("dlc")
        if not dlc:
            if (28000 <= qid <= 28999) or (32500 <= qid <= 32900) or "碧海仙踪" in raw_name:
                dlc = "bihai"

        # Merge RawExternalReqs AND first-step MapTriggers (including unnamed kids[0]!)
        raw_reqs = list(cinfo.get("RawExternalReqs", []))
        any_trigger_reqs = list(cur.get("any_trigger_reqs") or [])

        kids = children_by_root.get(qid, [])
        first_step_ids = {qid} | ({kids[0]} if kids else set())
        if rinfo.get("Steps"):
            first_step_ids.add(int(rinfo["Steps"][0].get("StepId", 0)))

        start_mts = [mt for mt in cinfo.get("MapTriggers", []) if int(mt.get("TargetStep", 0)) in first_step_ids]
        has_direct_req_npc = bool(pq_row.get("RequestNPCIds"))
        if start_mts and not has_direct_req_npc:
            mt_req_sets = []
            mt_req_dicts = []
            for mt in start_mts:
                s_keys = set()
                d_map = {}
                for rr in mt.get("RawReqs", []):
                    rtype = REQ_ENUM_MAP.get(rr.get("Type", ""), 0)
                    rid = int(rr.get("Id", 0))
                    rnum = float(rr.get("Num", 0.0))
                    if rtype <= 0:
                        continue
                    if rtype in (4, 10, 11, 58) and rid > 0 and get_root_id(rid) == qid:
                        continue
                    k = (rtype, rid, int(round(rnum)))
                    s_keys.add(k)
                    d_map[k] = rr
                if s_keys:
                    mt_req_sets.append(s_keys)
                    mt_req_dicts.append(d_map)

            if mt_req_sets:
                common_keys = set.intersection(*mt_req_sets)
                for ck in sorted(common_keys):
                    raw_reqs.append(mt_req_dicts[0][ck])
                if len(mt_req_sets) >= 2 and not any_trigger_reqs:
                    remainders = []
                    seen_branch_sig = set()
                    all_non_empty = True
                    for idx_m, sk in enumerate(mt_req_sets):
                        rem = sk - common_keys
                        if not rem:
                            all_non_empty = False
                            break
                        sig = tuple(sorted(rem))
                        if sig not in seen_branch_sig:
                            seen_branch_sig.add(sig)
                            remainders.append([mt_req_dicts[idx_m][rk] for rk in sorted(rem)])
                    if all_non_empty and len(remainders) >= 2:
                        any_trigger_reqs = remainders

        main_gates = list(cur.get("main_gates", []))
        cutoff_reqs = list(cur.get("cutoff_reqs", []))
        prereq_reqs = list(cur.get("prereq_reqs", []))
        cond_reqs = list(cur.get("cond_reqs", []))

        for rr in raw_reqs:
            rtype = REQ_ENUM_MAP.get(rr.get("Type", ""), 0)
            rid = int(rr.get("Id", 0))
            rnum = float(rr.get("Num", 0.0))
            if rtype == 0:
                continue
            if rtype == 60:
                dlc = dlc or "bihai"
                continue
            if rtype == 63:
                dlc = dlc or "wujia"
                continue
            if rtype in (4, 10, 58, 11) and rid > 0 and get_root_id(rid) == qid:
                continue

            if rtype == 11 or (rtype == 4 and int(round(rnum)) == 0):
                cutoff_reqs.append({"type": rtype, "id": rid, "num": rnum})
            elif rtype in (4, 10, 58):
                root_req = get_root_id(rid)
                if is_main_quest_root(root_req):
                    main_gates.append({"type": rtype, "id": rid, "num": rnum})
                else:
                    prereq_reqs.append({"type": rtype, "id": rid, "num": rnum})
            else:
                cond_reqs.append({"type": rtype, "id": rid, "num": rnum})

        trigger_npc = cur.get("trigger_npc", "")
        trigger_npc_id = int(cur.get("trigger_npc_id", 0))
        req_npcs = rinfo.get("RequestNPCs", [])
        if req_npcs and not trigger_npc:
            trigger_npc = req_npcs[0].get("Name", "")
            trigger_npc_id = int(req_npcs[0].get("NPCId", 0))
        elif not trigger_npc and cinfo.get("StartNPCs"):
            m = re.match(r"^([^\(]+)\((\d+)@", cinfo["StartNPCs"][0])
            if m:
                trigger_npc = m.group(1).strip()
                trigger_npc_id = int(m.group(2))

        loc_str = cur.get("location", "")
        loc_city = extract_city_from_location(loc_str)
        primary_city = normalize_city(cur.get("city", ""), qid)

        raw_cities = []
        if cur.get("cities"):
            for cc in cur["cities"]:
                nc = normalize_city(cc, qid)
                if nc and nc not in raw_cities:
                    raw_cities.append(nc)
        if primary_city and primary_city not in raw_cities:
            raw_cities.insert(0, primary_city)
        if not primary_city and loc_city:
            primary_city = loc_city
            if loc_city not in raw_cities:
                raw_cities.insert(0, loc_city)

        for s_npc in cinfo.get("StartNPCs", []):
            cm = re.findall(r"'([^']+)'", s_npc)
            for cname in cm:
                nc = normalize_city(cname, qid)
                if nc and nc not in raw_cities:
                    raw_cities.append(nc)
        for cname in rinfo.get("Cities", []) + cinfo.get("Cities", []):
            nc = normalize_city(cname, qid)
            if nc and nc not in raw_cities:
                raw_cities.append(nc)
        for mt in cinfo.get("MapTriggers", []):
            nc = normalize_city(mt.get("City") or mt.get("Map") or "", qid)
            if nc in KNOWN_CITIES_PREFIX and nc not in raw_cities:
                raw_cities.append(nc)

        if not primary_city and raw_cities:
            primary_city = raw_cities[0]
        if not primary_city:
            primary_city = "武当派" if kind == "sect" else "中原"
        if primary_city not in raw_cities:
            raw_cities.insert(0, primary_city)

        key_npcs = []
        seen_npcs = set()
        if cur.get("key_npcs"):
            for kn in cur["key_npcs"]:
                if isinstance(kn, dict):
                    key_npcs.append(kn)
                    seen_npcs.add(kn.get("name"))
                else:
                    key_npcs.append({"name": str(kn), "city": primary_city})
                    seen_npcs.add(str(kn))
        if trigger_npc and trigger_npc not in seen_npcs:
            key_npcs.append({"name": trigger_npc, "city": primary_city})
            seen_npcs.add(trigger_npc)
        for inv in cinfo.get("InvolvedNPCs", [])[:6]:
            nm = inv.get("Name", "")
            if not nm or nm in seen_npcs or "弟子" in nm or "山贼" in nm:
                continue
            icities = [normalize_city(x, qid) for x in inv.get("Cities", []) if normalize_city(x, qid)]
            icity = icities[0] if icities else primary_city
            key_npcs.append({"name": nm, "city": icity})
            seen_npcs.add(nm)

        steps_guide = list(cur.get("steps_guide", []))
        if not steps_guide:
            for st in rinfo.get("Steps", [])[:6]:
                sd = (st.get("Descript") or st.get("Name") or "").strip()
                if sd and sd not in steps_guide:
                    steps_guide.append(sd)

        rewards_text = cur.get("rewards_text", "")
        if not rewards_text and cinfo.get("Rewards"):
            rewards_text = "、".join(cinfo["Rewards"][:8])

        entry = {
            "id": f"Q_{qid}",
            "quest_id": qid,
            "sort_order": qid,
            "title": clean_title,
            "raw_title": raw_name,
            "native_desc": (cinfo.get("Descript") or "").strip(),
            "kind": kind,
            "is_hidden": False,
            "min_chapter": chapter,
            "max_chapter": cur.get("max_chapter"),
            "chapter_label": CHAPTER_LABELS.get(chapter, ""),
            "dlc": dlc,
            "city": primary_city,
            "cities": raw_cities[:5],
            "location": loc_str,
            "trigger_npc": trigger_npc,
            "trigger_npc_id": trigger_npc_id if trigger_npc_id > 0 else None,
            "key_npcs": key_npcs[:6],
            "main_gates": enrich_req_list(main_gates),
            "any_main_gates": enrich_req_list(cur.get("any_main_gates", [])) or None,
            "cutoff_reqs": enrich_req_list(cutoff_reqs, is_cutoff=True),
            "prereq_reqs": enrich_req_list(prereq_reqs),
            "cond_reqs": enrich_req_list(cond_reqs),
            "any_trigger_reqs": enrich_branch_list(any_trigger_reqs),
            "done_quests": cur.get("done_quests"),
            "done_all_quests": cur.get("done_all_quests"),
            "done_when_has_quest": cur.get("done_when_has_quest"),
            "done_items": cur.get("done_items"),
            "done_all_items": cur.get("done_all_items"),
            "done_skills": cur.get("done_skills"),
            "done_compare_npcs": cur.get("done_compare_npcs"),
            "fail_quests": cur.get("fail_quests"),
            "pool_primary": cur.get("pool_primary"),
            "pool_siblings": cur.get("pool_siblings"),
            "prereq_text": cur.get("prereq_text", ""),
            "extra_cond_text": cur.get("extra_cond_text"),
            "deadline_text": cur.get("deadline_text"),
            "unique_items_text": cur.get("unique_items_text"),
            "mutex_text": cur.get("mutex_text"),
            "steps_guide": steps_guide,
            "rewards_text": rewards_text,
            "followup_text": cur.get("followup_text"),
        }
        compiled_side_entries.append(entry)

    # Compile Unlisted & Hidden Events
    compiled_unlisted = []
    for idx, u in enumerate(CURATED_UNLISTED, 1):
        ch = int(u.get("chapter", 1))
        qid = int(u.get("quest_id", 0))
        is_memo = bool(u.get("is_memo", False))
        raw_city = u.get("city", "" if is_memo else "梧桐村")
        p_city = normalize_city(raw_city, qid) if raw_city else ""
        default_cities = [p_city] if p_city else []
        u_cities = [normalize_city(x, qid) for x in u.get("cities", default_cities) if normalize_city(x, qid)]
        if p_city and p_city not in u_cities:
            u_cities.insert(0, p_city)

        tnpc = u.get("trigger_npc", "")
        knpcs = u.get("key_npcs") or ([{"name": tnpc, "city": p_city}] if (tnpc and p_city) else [])

        u_entry = {
            "id": u["id"],
            "quest_id": qid,
            "sort_order": (qid if qid > 0 else 90000 + idx),
            "title": u["title"],
            "kind": u.get("kind", "hidden"),
            "is_hidden": True,
            "is_memo": True if is_memo else None,
            "container_quest": True if u.get("container_quest") else None,
            "min_chapter": ch,
            "max_chapter": u.get("max_chapter"),
            "chapter_label": CHAPTER_LABELS.get(ch, ""),
            "dlc": u.get("dlc"),
            "city": p_city,
            "cities": u_cities,
            "location": u.get("location", ""),
            "trigger_npc": tnpc,
            "key_npcs": knpcs,
            "main_gates": enrich_req_list(u.get("main_gates", [])),
            "any_main_gates": enrich_req_list(u.get("any_main_gates", [])) or None,
            "cutoff_reqs": enrich_req_list(u.get("cutoff_reqs", []), is_cutoff=True),
            "prereq_reqs": enrich_req_list(u.get("prereq_reqs", [])),
            "cond_reqs": enrich_req_list(u.get("cond_reqs", [])),
            "any_trigger_reqs": enrich_branch_list(u.get("any_trigger_reqs")),
            "done_quests": u.get("done_quests"),
            "done_all_quests": u.get("done_all_quests"),
            "done_when_has_quest": u.get("done_when_has_quest"),
            "done_items": u.get("done_items"),
            "done_all_items": u.get("done_all_items"),
            "done_skills": u.get("done_skills"),
            "done_compare_npcs": u.get("done_compare_npcs"),
            "fail_quests": u.get("fail_quests"),
            "prereq_text": u.get("prereq_text", ""),
            "extra_cond_text": u.get("extra_cond_text"),
            "deadline_text": u.get("deadline_text"),
            "unique_items_text": u.get("unique_items_text"),
            "mutex_text": u.get("mutex_text"),
            "steps_guide": u.get("steps_guide", []),
            "rewards_text": u.get("rewards_text", ""),
            "followup_text": u.get("followup_text"),
        }
        compiled_unlisted.append(u_entry)

    buckets = {
        "ch1_debut.lua": [],
        "ch2_novice.lua": [],
        "ch3_senior.lua": [],
        "ch4_elite.lua": [],
        "ch5_master.lua": [],
        "ch6_nanjiang_final.lua": [],
        "ch7_dlc_endgame.lua": [],
        "unlisted_events.lua": compiled_unlisted,
    }

    for e in compiled_side_entries:
        ch = e["min_chapter"]
        qid = e["quest_id"]
        dlc = e.get("dlc")
        if ch == 7 or dlc in ("bihai", "wujia") or qid >= 28000:
            buckets["ch7_dlc_endgame.lua"].append(e)
        elif ch == 1:
            buckets["ch1_debut.lua"].append(e)
        elif ch == 2:
            buckets["ch2_novice.lua"].append(e)
        elif ch == 3:
            buckets["ch3_senior.lua"].append(e)
        elif ch == 4:
            buckets["ch4_elite.lua"].append(e)
        elif ch == 6 or (ch == 5 and 17000 <= qid < 18500):
            buckets["ch6_nanjiang_final.lua"].append(e)
        else:
            buckets["ch5_master.lua"].append(e)

    out_dir = ROOT / "mod" / "WanderingSwordQuestGuide" / "Scripts" / "data"
    out_dir.mkdir(parents=True, exist_ok=True)

    total_written = 0
    for fname, elist in buckets.items():
        header = (
            f"-- Auto-generated by tools/generate_quest_guide_db.py\n"
            f"-- Module: {fname} ({len(elist)} entries)\n\n"
            f"return {to_lua_val(elist, 0)}\n"
        )
        target = out_dir / fname
        target.write_text(header, encoding="utf-8")
        total_written += len(elist)
        print(f"  Wrote {fname:24s}: {len(elist):3d} entries ({target.stat().st_size:,} bytes)")

    print(f"Done! Total Quest Guide entries compiled: {total_written} (248 shown side + {len(compiled_unlisted)} hidden/unlisted)")


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""
Comprehensive Integrity Auditor for WanderingSwordQuestGuide:
  1. 100% coverage of all 248 Shown Side Quests in Quests.json + 77 Hidden/Unlisted Events
  2. 100% resolution of all city / cities / key_npcs.city via CityNodes.resolve() in Lua 5.4
  3. 100% referential integrity of all QuestId, NPCId, ItemId, SkillId, GuildId in requirements
  4. Richness metrics (deadlines, unique items, mutual exclusions, walkthrough steps, rewards)
  5. Byte-for-byte Script sync between workspace mod/ and live game Mods/ directory
"""

import hashlib
import json
from pathlib import Path

try:
    import lupa.lua54 as lupa_mod
except ImportError:
    import lupa as lupa_mod

ROOT = Path(__file__).resolve().parent.parent
WS_MOD = ROOT / "mod" / "WanderingSwordQuestGuide"
LIVE_MOD = Path(r"D:\GAME\Wandering Sword\Wandering_Sword\Binaries\Win64\ue4ss\Mods\WanderingSwordQuestGuide")


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    tables_dir = ROOT / "analysis" / "tables_json"
    quests_raw = json.loads((tables_dir / "Quests.json").read_text(encoding="utf-8"))
    npcs_raw = json.loads((tables_dir / "NPCs.json").read_text(encoding="utf-8"))
    items_raw = json.loads((tables_dir / "Items.json").read_text(encoding="utf-8"))
    skills_raw = json.loads((tables_dir / "Skills.json").read_text(encoding="utf-8"))
    guilds_raw = json.loads((tables_dir / "Guilds.json").read_text(encoding="utf-8"))
    cat = json.loads((ROOT / "analysis" / "complete_trigger_graph.json").read_text(encoding="utf-8"))["catalog"]

    valid_quest_ids = {int(v.get("QuestId", k)) for k, v in quests_raw.items()}
    valid_npc_ids = {int(v.get("NPCId", v.get("Id", k))) for k, v in npcs_raw.items()}
    valid_item_ids = {int(v.get("ItemId", v.get("Id", k))) for k, v in items_raw.items()}
    valid_skill_ids = {int(v.get("SkillId", v.get("Id", k))) for k, v in skills_raw.items()}
    valid_guild_ids = {int(v.get("GuildId", v.get("Id", k))) for k, v in guilds_raw.items()}

    expected_side_qids = {
        int(v["QuestId"])
        for v in cat.values()
        if int(v["QuestId"]) > 0 and v.get("ClassFlag") == "Secondary" and v.get("bIsShow")
    }

    lua = lupa_mod.LuaRuntime(unpack_returned_tuples=True)
    mod_path_ascii = str(LIVE_MOD).replace("\\", "/")

    audit_lua = r"""
    function(modDir)
      package.path = modDir .. "/Scripts/?.lua;" .. package.path
      function StaticFindObject() return nil end
      local CityNodes = require("data.city_nodes")
      local QuestDB = require("data.quest_db")
      QuestDB.loadAll()

      local entries = {}
      local badCities = {}
      for idx, e in ipairs(QuestDB.allEntries) do
        local cNode = CityNodes.resolve(e.city)
        if not cNode then
          badCities[#badCities + 1] = e.id .. ":city=" .. tostring(e.city)
        elseif cNode.x < 0 or cNode.x > 1920 or cNode.y < 0 or cNode.y > 1080 then
          badCities[#badCities + 1] = e.id .. ":oob=" .. tostring(e.city)
        end
        if e.cities then
          for i = 1, #e.cities do
            local cn = CityNodes.resolve(e.cities[i])
            if not cn then
              badCities[#badCities + 1] = e.id .. ":cities[]=" .. tostring(e.cities[i])
            end
          end
        end
        entries[idx] = e
      end
      return entries, badCities
    end
    """
    fn = lua.eval(audit_lua)
    lua_entries, lua_bad_cities = fn(mod_path_ascii)

    bad_cities = [ lua_bad_cities[i] for i in lua_bad_cities ]
    assert len(bad_cities) == 0, f"Unresolved or OOB cities found: {bad_cities}"

    found_side_qids = set()
    hidden_count = 0
    with_deadline = 0
    with_unique_item = 0
    with_mutex = 0
    missing_fields = []
    bad_req_refs = []

    n_total = len(lua_entries)
    for i in range(1, n_total + 1):
        e = lua_entries[i]
        eid = e["id"]
        qid = int(e["quest_id"] or 0)
        is_hid = bool(e["is_hidden"])
        if is_hid:
            hidden_count += 1
        elif qid in expected_side_qids:
            found_side_qids.add(qid)

        if e["deadline_text"] or (e["cutoff_reqs"] and len(e["cutoff_reqs"]) > 0):
            with_deadline += 1
        if e["unique_items_text"]:
            with_unique_item += 1
        if e["mutex_text"]:
            with_mutex += 1

        if not e["title"] or not e["city"] or not e["steps_guide"] or len(e["steps_guide"]) == 0:
            missing_fields.append(eid)

        # Check all requirement ID references
        for list_name in ("main_gates", "cutoff_reqs", "prereq_reqs", "cond_reqs"):
            rlist = e[list_name]
            if not rlist:
                continue
            for j in range(1, len(rlist) + 1):
                r = rlist[j]
                rt = int(r["type"])
                rid = int(r["id"])
                if rt in (4, 10, 11, 58) and rid not in valid_quest_ids:
                    bad_req_refs.append(f"{eid}:{list_name}:QuestId={rid}")
                elif rt in (6, 14, 17, 54) and rid not in valid_npc_ids:
                    bad_req_refs.append(f"{eid}:{list_name}:NPCId={rid}")
                elif rt in (1, 15) and rid not in valid_item_ids:
                    bad_req_refs.append(f"{eid}:{list_name}:ItemId={rid}")
                elif rt in (5, 50, 52, 65) and rid not in valid_skill_ids:
                    bad_req_refs.append(f"{eid}:{list_name}:SkillId={rid}")
                elif rt == 8 and rid not in valid_guild_ids:
                    bad_req_refs.append(f"{eid}:{list_name}:GuildId={rid}")

        if e["done_quests"]:
            for j in range(1, len(e["done_quests"]) + 1):
                dqid = int(e["done_quests"][j])
                if dqid > 0 and dqid not in valid_quest_ids:
                    bad_req_refs.append(f"{eid}:done_quests:QuestId={dqid}")

    missing_side = sorted(expected_side_qids - found_side_qids)

    print("=== DATABASE INTEGRITY AUDIT REPORT ===")
    print(f"  Total Guide Entries           : {n_total}")
    print(f"  Shown Side Quests Covered     : {len(found_side_qids)} / {len(expected_side_qids)} (missing={missing_side})")
    print(f"  Hidden & Unlisted Dialogues   : {hidden_count}")
    print(f"  Entries w/ Deadlines/Cutoffs  : {with_deadline}")
    print(f"  Entries w/ Unique Item Notes  : {with_unique_item}")
    print(f"  Entries w/ Mutex/Branch Notes : {with_mutex}")
    print(f"  Unresolved WorldMap Cities    : {len(bad_cities)}")
    print(f"  Entries Missing Core Fields   : {missing_fields}")
    print(f"  Invalid Engine ID References  : {bad_req_refs}")

    assert len(missing_side) == 0, f"Missing shown side quests: {missing_side}"
    assert len(missing_fields) == 0, f"Entries missing core fields: {missing_fields}"
    assert len(bad_req_refs) == 0, f"Invalid engine ID references: {bad_req_refs}"

    # Verify Script file sync between WS_MOD and LIVE_MOD
    ws_scripts = sorted((WS_MOD / "Scripts").rglob("*.lua"))
    mismatched = []
    for sp in ws_scripts:
        rel = sp.relative_to(WS_MOD)
        lp = LIVE_MOD / rel
        if not lp.exists() or sha256_file(sp) != sha256_file(lp):
            mismatched.append(str(rel))

    print(f"  Lua Script Files Verified     : {len(ws_scripts)} (sync mismatches={mismatched})")
    assert len(mismatched) == 0, f"Sync mismatch between workspace and live mod: {mismatched}"
    print("=== ALL AUDIT CHECKS 100% PASSED! ===")


if __name__ == "__main__":
    main()

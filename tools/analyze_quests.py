import json
import os

base = r"D:\GAME\DST\项目资料\临时项目\风云决任务模组\analysis\tables_json"
with open(os.path.join(base, "Quests.json"), encoding="utf-8") as f:
    quests = json.load(f)
with open(os.path.join(base, "NPCs.json"), encoding="utf-8") as f:
    npcs = json.load(f)
with open(os.path.join(base, "FixNPC.json"), encoding="utf-8") as f:
    fixnpc = json.load(f)
with open(os.path.join(base, "Maps.json"), encoding="utf-8") as f:
    maps = json.load(f)
with open(os.path.join(base, "TriggerDlgs.json"), encoding="utf-8") as f:
    trig_dlgs = json.load(f)
with open(os.path.join(base, "NPCTalks.json"), encoding="utf-8") as f:
    npc_talks = json.load(f)

top_primary = [q for q in quests.values() if q.get("OwnerQuestId") == 0 and "Primary" in str(q.get("ClassFlag")) and q.get("bIsShow")]
top_secondary = [q for q in quests.values() if q.get("OwnerQuestId") == 0 and "Secondary" in str(q.get("ClassFlag")) and q.get("bIsShow")]
top_hidden_pri = [q for q in quests.values() if q.get("OwnerQuestId") == 0 and "Primary" in str(q.get("ClassFlag")) and not q.get("bIsShow")]
top_hidden_sec = [q for q in quests.values() if q.get("OwnerQuestId") == 0 and "Secondary" in str(q.get("ClassFlag")) and not q.get("bIsShow")]

print(f"Top-level Shown Primary (Main Chapters/Arcs): {len(top_primary)}")
print(f"Top-level Shown Secondary (Side Quests): {len(top_secondary)}")
print(f"Top-level Hidden Primary: {len(top_hidden_pri)}")
print(f"Top-level Hidden Secondary: {len(top_hidden_sec)}")

print("\n--- All Top-Level Main Quests ---")
for q in sorted(top_primary, key=lambda x: x["QuestId"]):
    children = sorted([c for c in quests.values() if c.get("OwnerQuestId") == q["QuestId"]], key=lambda x: x["QuestId"])
    shown_children = [c for c in children if c.get("bIsShow")]
    print(f"  [{q['QuestId']}] {q['Name']} (steps={len(children)}, shown_steps={len(shown_children)}) | {q['Descript'][:45]}")

print("\n--- First 30 Top-Level Side Quests ---")
for q in sorted(top_secondary, key=lambda x: x["QuestId"])[:30]:
    children = sorted([c for c in quests.values() if c.get("OwnerQuestId") == q["QuestId"]], key=lambda x: x["QuestId"])
    c0_reqs = children[0].get("RequestRequirements", []) if children else []
    c0_npcs = children[0].get("RequestNPCIds", []) if children else []
    print(f"  [{q['QuestId']}] {q['Name']} (steps={len(children)}) | reqs={q.get('RequestRequirements')} | npcs={q.get('RequestNPCIds')} | c0_npcs={c0_npcs} | c0_reqs={c0_reqs}")

print("\n--- Sample Top-Level Hidden Secondary Quests ---")
for q in sorted(top_hidden_sec, key=lambda x: x["QuestId"])[:20]:
    children = sorted([c for c in quests.values() if c.get("OwnerQuestId") == q["QuestId"]], key=lambda x: x["QuestId"])
    print(f"  [{q['QuestId']}] {q['Name']} (steps={len(children)}) | npcs={q.get('RequestNPCIds')} | reqs={q.get('RequestRequirements')} | dlg0={q.get('RequestDlgs')[:1]}")

print("\n--- Sample FixNPC / NPCs / TriggerDlgs / NPCTalks ---")
for k in list(fixnpc.keys())[:3]:
    print("FixNPC:", k, fixnpc[k])
for k in list(npcs.keys())[:2]:
    print("NPC:", k, json.dumps(npcs[k], ensure_ascii=False)[:350])
for k in list(trig_dlgs.keys())[:3]:
    print("TriggerDlgs:", k, json.dumps(trig_dlgs[k], ensure_ascii=False)[:300])
for k in list(npc_talks.keys())[:3]:
    print("NPCTalks:", k, json.dumps(npc_talks[k], ensure_ascii=False)[:300])

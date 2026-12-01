import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

with open(ROOT / "analysis" / "complete_trigger_graph.json", "r", encoding="utf-8") as f:
    cat = json.load(f)["catalog"]
with open(ROOT / "analysis" / "quest_master_raw.json", "r", encoding="utf-8") as f:
    qraw = json.load(f)["quests"]

shown_sides = []
hidden_quests = []

for k, v in cat.items():
    qid = int(v["QuestId"])
    if qid == 0:
        continue
    if v.get("ClassFlag") == "Secondary" and v.get("bIsShow"):
        shown_sides.append(v)
    elif not v.get("bIsShow"):
        hidden_quests.append(v)

shown_sides.sort(key=lambda x: x["QuestId"])
hidden_quests.sort(key=lambda x: x["QuestId"])

out_lines = [f"=== SHOWN SIDE QUESTS ({len(shown_sides)}) ==="]
for q in shown_sides:
    qid = q["QuestId"]
    mtriggers = [f"{mt.get('City') or mt.get('Map')}:{mt.get('Reqs')}" for mt in q.get("MapTriggers", [])[:2]]
    edges = [f"{e.get('FromQuest')}->{e.get('TargetStep')}" for e in q.get("IncomingQuestEdges", [])[:2]]
    out_lines.append(
        f"[{qid}] {q['Name']} | cities={q['Cities']} | start={q['StartNPCs'][:2]} | "
        f"reqs={q['ExternalReqs'][:4]} | cutoffs={q['ExternalCutoffs']} | "
        f"mt={mtriggers} | edges={edges} | rewards={q['Rewards'][:4]}"
    )

out_lines.append(f"\n=== HIDDEN QUESTS ({len(hidden_quests)}) ===")
for q in hidden_quests:
    qid = q["QuestId"]
    mtriggers = [f"{mt.get('City') or mt.get('Map')}:{mt.get('Reqs')}" for mt in q.get("MapTriggers", [])[:2]]
    edges = [f"{e.get('FromQuest')}->{e.get('TargetStep')}" for e in q.get("IncomingQuestEdges", [])[:2]]
    raw_q = qraw.get(str(qid), {})
    children = raw_q.get("children", []) if isinstance(raw_q, dict) else []
    step_descs = []
    for ch in children[:4]:
        if isinstance(ch, dict):
            sd = ch.get("Name") or ch.get("Descript") or ""
            if sd:
                step_descs.append(f"{ch.get('QuestId')}:{sd[:30]}")
    out_lines.append(
        f"[{qid}] ({q['ClassFlag']}, children={q['ChildCount']}) {q['Name']} | cities={q['Cities']} | "
        f"start={q['StartNPCs'][:2]} | reqs={q['ExternalReqs'][:4]} | cutoffs={q['ExternalCutoffs']} | "
        f"mt={mtriggers} | edges={edges} | steps={step_descs} | rewards={q['Rewards'][:4]}"
    )

out_file = ROOT / "analysis" / "side_and_hidden_index.txt"
out_file.write_text("\n".join(out_lines), encoding="utf-8")
print(f"Wrote {out_file}: {len(shown_sides)} shown side quests, {len(hidden_quests)} hidden quests")

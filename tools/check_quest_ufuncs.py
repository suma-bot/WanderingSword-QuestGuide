import json
import re

with open(r"analysis\ufunc_clusters.json", "r", encoding="utf-8") as f:
    clusters = json.load(f)

keywords = ("Quest", "Requirement", "Friendliness", "TeamMember", "DLC", "WorldMap", "Detail", "Tab", "Track", "List", "Canvas", "RichText")
for c in clusters:
    fnames = [x[0] for x in c["funcs"]]
    joined = " ".join(fnames)
    if any(k in joined for k in ("Quest", "WorldMap", "GetItemManager", "GetFriendliness", "HasTeamMember", "CheckRequirement")):
        print(f"\n=== Cluster {c['table_va']} ({len(fnames)} funcs) ===")
        for nm, s, e in c["funcs"]:
            print(f"  {nm} ({s})")

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TABLES = ROOT / "analysis" / "tables_json"
OUT_DIR = ROOT / "mod" / "WanderingSwordQuestGuide" / "Scripts" / "data"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def lua_str(s: str) -> str:
    if s is None:
        return '""'
    s = str(s).replace("\\", "\\\\").replace('"', '\\"').replace("\r", "").replace("\n", "\\n")
    return f'"{s}"'


def build_city_nodes():
    with open(ROOT / "analysis" / "city_worldmap_nodes.json", "r", encoding="utf-8") as f:
        raw_nodes = json.load(f)
    with open(TABLES / "Maps.json", "r", encoding="utf-8") as f:
        maps_rows = json.load(f)

    nodes = {}
    map_to_city = {}

    for key, info in raw_nodes.items():
        wtype = int(info.get("WorldMapType", 0))
        if wtype not in (0, 1):
            continue
        cx = int(info.get("CanvasX", 0))
        cy = int(info.get("CanvasY", 0))
        if cx <= 0 and cy <= 0:
            continue
        nodes[key] = {
            "key": key,
            "name": key,
            "world_type": wtype,
            "x": cx,
            "y": cy,
            "maps": list(info.get("MapNames", [])),
        }
        for m in info.get("MapNames", []):
            map_to_city[m] = key

    # Important dynamic / alias locations on BPMV_JHNeoUIWorldMap3_C and sub-areas
    extra_nodes = {
        "和璞山庄": {"name": "和璞山庄", "world_type": 0, "x": 931, "y": 784, "maps": ["LVL_HePuShanZhuang", "LV_HPSZ_S", "LV_HPSZ"]},
        "桃花林": {"name": "桃花林", "world_type": 0, "x": 927, "y": 787, "maps": ["LVL_TaoHuaLin", "LVL_TaoYuanXiaoJing"]},
        "少林寺": {"name": "少林寺", "world_type": 0, "x": 1234, "y": 407, "maps": ["LVL_ShaoLinSi", "LVL_SLHouShan", "LV_ShaoLin"]},
        "不风山": {"name": "不风山", "world_type": 0, "x": 1002, "y": 187, "maps": ["LVL_BuFengShan", "LVL_TianLongBang"]},
        "长生殿": {"name": "长生殿", "world_type": 0, "x": 479, "y": 1032, "maps": ["LVL_ChangShengDian", "LVL_TongYouZhao"]},
        "通幽沼": {"name": "通幽沼", "world_type": 0, "x": 479, "y": 1032, "maps": ["LVL_TongYouZhao"]},
        "碧波门": {"name": "碧波门", "world_type": 0, "x": 543, "y": 900, "maps": ["LVL_BiBoMen"]},
        "神鹰门": {"name": "神鹰门", "world_type": 0, "x": 574, "y": 669, "maps": ["LVL_ShenYingMen", "LVL_YingChouGu", "Map411_Shenyingmen"]},
        "天佛窟": {"name": "天佛窟", "world_type": 0, "x": 1079, "y": 351, "maps": ["LVL_TianFoKu", "LVL_FoKuDingCeng"]},
        "幻林": {"name": "幻林", "world_type": 0, "x": 1363, "y": 667, "maps": ["LVL_HuanLin"]},
        "蜃楼岛": {"name": "蜃楼岛", "world_type": 1, "x": 1363, "y": 667, "maps": ["LVL_ShenLouDao", "LVL_ShenLouHuanJing"]},
        "十万大山": {"name": "十万大山", "world_type": 0, "x": 510, "y": 965, "maps": ["LVL_ShiWanDaShan"]},
        "玄火教": {"name": "玄火教", "world_type": 0, "x": 430, "y": 360, "maps": ["LVL_XuanHuoJiao", "Map_XuanHuoJiao4"]},
        "天山": {"name": "天山", "world_type": 0, "x": 385, "y": 165, "maps": ["LVL_TianShan", "LVL_TianShanShanLu", "LVL_TianShanShanDing", "Map_301TSDM1"]},
        "无名岩洞": {"name": "无名岩洞", "world_type": 0, "x": 740, "y": 820, "maps": ["LV_62_P", "LV_62_WMYD_S"]},
    }
    # Check if any of extra_nodes already exist in nodes; only add if missing or enrich maps
    for k, ex in extra_nodes.items():
        if k not in nodes:
            nodes[k] = {
                "key": k,
                "name": ex["name"],
                "world_type": ex["world_type"],
                "x": ex["x"],
                "y": ex["y"],
                "maps": ex["maps"],
            }
        for m in ex["maps"]:
            map_to_city.setdefault(m, k)

    # Map sub-levels from Maps.json (by DisplayName /SubViewName prefix) to City keys
    aliases = {
        "武当": "武当派",
        "武当山": "武当派",
        "武当后山": "武当派",
        "少林": "少林寺",
        "少林小路": "少林寺",
        "佛窟顶层": "天佛窟",
        "平康": "平康城",
        "姑苏": "姑苏城",
        "天水": "天水城",
        "临昌": "临昌",
        "樊城": "樊城",
        "名剑山庄": "名剑山庄",
        "丐帮总舵": "丐帮",
        "谭城": "谭城",
        "南渝村": "南渝村",
        "景陇城": "景陇",
        "蔓阴林": "蔓阴林",
        "五仙岭": "五仙岭",
        "五仙教": "五仙教",
        "百药谷": "百药谷",
        "凤凰洞": "凤凰洞",
        "白帝湖": "白帝湖",
        "阎浮镇": "阎浮镇",
        "无名岛": "无名岛",
        "蟹岛": "蟹岛",
        "灵龟岛": "灵龟岛",
        "霹雳岛": "霹雳岛",
        "霹雳门": "霹雳门",
        "青木舫": "青木舫",
        "蓬莱岛": "霹雳岛",
        "天山山麓": "天山",
        "天山之巅": "天山",
        "仙猿山": "游仙村",
        "狂风寨": "碗子山",
    }

    for row_name, row in (maps_rows.items() if isinstance(maps_rows, dict) else enumerate(maps_rows)):
        if not isinstance(row, dict):
            continue
        mname = str(row.get("MapName") or row.get("Name") or "")
        disp = str(row.get("DisplayName") or row.get("SubViewName") or "")
        if not mname:
            continue
        if mname in map_to_city:
            continue
        if disp in nodes:
            map_to_city[mname] = disp
            continue
        for prefix, target in aliases.items():
            if disp.startswith(prefix) and target in nodes:
                map_to_city[mname] = target
                break

    lines = [
        "-- Auto-generated from Pak WorldMap & Maps DataTables (sub_14113CB50 exact projection)",
        "local CityNodes = {}",
        "",
        "CityNodes.nodes = {",
    ]
    for k in sorted(nodes.keys()):
        n = nodes[k]
        lines.append(
            f"  [{lua_str(k)}] = {{ key = {lua_str(n['key'])}, name = {lua_str(n['name'])}, "
            f"world_type = {n['world_type']}, x = {n['x']}, y = {n['y']} }},"
        )
    lines.append("}")
    lines.append("")
    lines.append("CityNodes.aliases = {")
    for a, target in sorted(aliases.items()):
        if target in nodes and a != target:
            lines.append(f"  [{lua_str(a)}] = {lua_str(target)},")
    lines.append("}")
    lines.append("")
    lines.append("CityNodes.mapToCity = {")
    for m, c in sorted(map_to_city.items()):
        if c in nodes:
            lines.append(f"  [{lua_str(m)}] = {lua_str(c)},")
    lines.append("}")
    lines.append("")
    lines.append(r"""
function CityNodes.resolve(cityOrMap)
  if not cityOrMap or cityOrMap == "" then return nil end
  if CityNodes.nodes[cityOrMap] then return CityNodes.nodes[cityOrMap] end
  local alias = CityNodes.aliases[cityOrMap]
  if alias and CityNodes.nodes[alias] then return CityNodes.nodes[alias] end
  local byMap = CityNodes.mapToCity[cityOrMap]
  if byMap and CityNodes.nodes[byMap] then return CityNodes.nodes[byMap] end
  -- Strip sub-map suffix like "平康城·客栈" or "LVL_PingKang_Sub"
  local prefix = tostring(cityOrMap):match("^([^·%-_（%(%s]+)")
  if prefix then
    if CityNodes.nodes[prefix] then return CityNodes.nodes[prefix] end
    local pa = CityNodes.aliases[prefix]
    if pa and CityNodes.nodes[pa] then return CityNodes.nodes[pa] end
  end
  return nil
end

return CityNodes
""")

    out_path = OUT_DIR / "city_nodes.lua"
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {out_path} ({len(nodes)} nodes, {len(map_to_city)} map mappings)")


def iter_rows(data):
    if isinstance(data, dict):
        for k, v in data.items():
            if isinstance(v, dict):
                yield k, v
    elif isinstance(data, list):
        for i, v in enumerate(data):
            if isinstance(v, dict):
                yield str(i), v


def clean_text(val) -> str:
    if val is None:
        return ""
    if isinstance(val, dict):
        return str(val.get("SourceString") or val.get("LocalizedString") or val.get("CultureInvariantString") or "")
    return str(val).strip()


def build_lookups():
    npcs = {}
    with open(TABLES / "NPCs.json", "r", encoding="utf-8") as f:
        for k, row in iter_rows(json.load(f)):
            nid = row.get("ID")
            if nid is None:
                try:
                    nid = int(k)
                except ValueError:
                    continue
            name = clean_text(row.get("Name") or row.get("NPCName") or row.get("DisplayName"))
            if name:
                npcs[int(nid)] = name

    items = {}
    with open(TABLES / "Items.json", "r", encoding="utf-8") as f:
        for k, row in iter_rows(json.load(f)):
            iid = row.get("ID")
            if iid is None:
                try:
                    iid = int(k)
                except ValueError:
                    continue
            name = clean_text(row.get("Name") or row.get("ItemName"))
            if name:
                items[int(iid)] = name

    skills = {}
    with open(TABLES / "Skills.json", "r", encoding="utf-8") as f:
        for k, row in iter_rows(json.load(f)):
            sid = row.get("ID") if row.get("ID") is not None else row.get("Id")
            if sid is None:
                try:
                    sid = int(k)
                except ValueError:
                    continue
            name = clean_text(row.get("ViewName") or row.get("Name") or row.get("SkillName"))
            if name:
                skills[int(sid)] = name

    guilds = {}
    with open(TABLES / "Guilds.json", "r", encoding="utf-8") as f:
        for k, row in iter_rows(json.load(f)):
            gid = row.get("ID")
            if gid is None:
                try:
                    gid = int(k)
                except ValueError:
                    continue
            name = clean_text(row.get("Name") or row.get("GuildName"))
            if name:
                guilds[int(gid)] = name

    quests = {}
    with open(ROOT / "analysis" / "quest_master_raw.json", "r", encoding="utf-8") as f:
        qraw = json.load(f)
    qdict = qraw.get("quests", qraw)
    for k, row in iter_rows(qdict):
        qid = row.get("QuestId") or row.get("ID")
        if qid is None:
            try:
                qid = int(k)
            except ValueError:
                continue
        parent = int(row.get("ParentId") or 0)
        name = clean_text(row.get("QuestName") or row.get("Name") or row.get("Title"))
        if parent == 0 and name:
            quests[int(qid)] = name

    lines = [
        "-- Auto-generated game entity ID -> Display Name lookup tables",
        "local Lookup = {}",
        "",
        "Lookup.npcs = {",
    ]
    for nid in sorted(npcs.keys()):
        lines.append(f"  [{nid}] = {lua_str(npcs[nid])},")
    lines.append("}")
    lines.append("")
    lines.append("Lookup.items = {")
    for iid in sorted(items.keys()):
        lines.append(f"  [{iid}] = {lua_str(items[iid])},")
    lines.append("}")
    lines.append("")
    lines.append("Lookup.skills = {")
    for sid in sorted(skills.keys()):
        lines.append(f"  [{sid}] = {lua_str(skills[sid])},")
    lines.append("}")
    lines.append("")
    lines.append("Lookup.guilds = {")
    for gid in sorted(guilds.keys()):
        lines.append(f"  [{gid}] = {lua_str(guilds[gid])},")
    lines.append("}")
    lines.append("")
    lines.append("Lookup.quests = {")
    for qid in sorted(quests.keys()):
        lines.append(f"  [{qid}] = {lua_str(quests[qid])},")
    lines.append("}")
    lines.append("")
    lines.append(r"""
Lookup.attrs = {
  [1] = "气血上限", [2] = "真气上限", [3] = "攻击", [4] = "防御",
  [7] = "暴击", [8] = "闪避", [9] = "移动力", [10] = "集气速率",
  [14] = "剑法精通", [15] = "刀法精通", [17] = "枪棍精通", [19] = "拳掌精通", [21] = "暗器精通",
  [50] = "力道", [51] = "根骨", [52] = "身法", [53] = "内功",
  [58] = "武学点", [59] = "经脉点",
  [70] = "采矿", [71] = "采集", [72] = "钓鱼", [73] = "锻造", [74] = "制衣", [75] = "炼丹", [76] = "烹饪", [77] = "医术", [78] = "毒术",
}

function Lookup.npcName(id)
  return Lookup.npcs[tonumber(id) or -1] or ("NPC#" .. tostring(id))
end

function Lookup.itemName(id)
  return Lookup.items[tonumber(id) or -1] or ("物品#" .. tostring(id))
end

function Lookup.skillName(id)
  return Lookup.skills[tonumber(id) or -1] or ("武学#" .. tostring(id))
end

function Lookup.guildName(id)
  return Lookup.guilds[tonumber(id) or -1] or ("门派#" .. tostring(id))
end

function Lookup.questName(id)
  return Lookup.quests[tonumber(id) or -1] or ("任务#" .. tostring(id))
end

function Lookup.attrName(id)
  return Lookup.attrs[tonumber(id) or -1] or ("属性#" .. tostring(id))
end

return Lookup
""")

    out_path = OUT_DIR / "lookup_names.lua"
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(
        f"Wrote {out_path} ({len(npcs)} NPCs, {len(items)} items, "
        f"{len(skills)} skills, {len(guilds)} guilds, {len(quests)} root quests)"
    )


if __name__ == "__main__":
    build_city_nodes()
    build_lookups()

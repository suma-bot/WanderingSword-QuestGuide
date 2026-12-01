-- Safe UE4SS Lua bridge to Wandering Sword (JH) C++ Managers & Function Libraries

local Utils = require("utils")
local Lookup = require("data.lookup_names")
local CityNodes = require("data.city_nodes")

local Bridge = {
  managerLib = nil,
  questLib = nil,
  npcLib = nil,
  widgetLib = nil,
  snap = nil,
}

local function ensureLibs()
  if not (Bridge.managerLib and Bridge.managerLib:IsValid()) then
    Bridge.managerLib = StaticFindObject("/Script/JH.Default__ManagerFuncLib")
  end
  if not (Bridge.questLib and Bridge.questLib:IsValid()) then
    Bridge.questLib = StaticFindObject("/Script/JH.Default__QuestFuncLib")
  end
  if not (Bridge.npcLib and Bridge.npcLib:IsValid()) then
    Bridge.npcLib = StaticFindObject("/Script/JH.Default__NPCFuncLib")
  end
  if not (Bridge.widgetLib and Bridge.widgetLib:IsValid()) then
    Bridge.widgetLib = StaticFindObject("/Script/UMG.Default__WidgetBlueprintLibrary")
  end
  return Bridge.managerLib and Bridge.managerLib:IsValid()
end

function Bridge.getWorldAndPlayer()
  local engine = FindFirstOf("GameEngine")
  if not Utils.live(engine) then return nil end
  local vp = engine.GameViewport
  if not Utils.live(vp) then return nil end
  local world = vp.World
  if not Utils.live(world) then return nil end
  local worldName = ""
  pcall(function() worldName = world:GetFName():ToString() end)
  if worldName == "" or worldName == "LV_NewGame" then return nil end

  local gi = vp.GameInstance
  if not Utils.live(gi) then return nil end
  local level = world.PersistentLevel
  if not Utils.live(level) then return nil end

  local players = gi.LocalPlayers
  if not players or #players == 0 then return nil end
  local lp = players[1]
  local pc = Utils.live(lp) and lp.PlayerController
  if not Utils.live(pc) then return nil end
  local okDestroy, destroying = pcall(function() return pc:IsActorBeingDestroyed() end)
  if okDestroy and destroying then return nil end

  return pc, world, gi, level, worldName
end

function Bridge.getCurrentCityKey()
  local _, _, _, _, worldName = Bridge.getWorldAndPlayer()
  if not worldName then return nil, nil end
  local node = CityNodes.resolve(worldName)
  return node and node.key or nil, worldName
end

function Bridge.beginSnapshot()
  ensureLibs()
  local qm, nm, im, tm = nil, nil, nil, nil
  if Bridge.managerLib and Bridge.managerLib:IsValid() then
    pcall(function() qm = Bridge.managerLib:GetQuestManager() end)
    pcall(function() nm = Bridge.managerLib:GetNPCManager() end)
    pcall(function() im = Bridge.managerLib:GetItemManager() end)
    pcall(function() tm = Bridge.managerLib:GetTeamManager() end)
  end
  if not Utils.live(qm) then pcall(function() qm = FindFirstOf("QuestManager") end) end
  if not Utils.live(nm) then pcall(function() nm = FindFirstOf("NPCManager") end) end
  if not Utils.live(im) then pcall(function() im = FindFirstOf("ItemManager") end) end
  if not Utils.live(tm) then pcall(function() tm = FindFirstOf("TeamManager") end) end

  local heroTeamInfo = nil
  if Bridge.questLib and Bridge.questLib:IsValid() then
    pcall(function()
      local ti = Bridge.questLib:GetTeamInfoById(0)
      if Utils.live(ti) then heroTeamInfo = ti end
    end)
  end

  local snap = {
    qm = Utils.live(qm) and qm or nil,
    nm = Utils.live(nm) and nm or nil,
    im = Utils.live(im) and im or nil,
    tm = Utils.live(tm) and tm or nil,
    heroTeamInfo = heroTeamInfo,
    questStep = {},
    hasQuest = {},
    childFinCount = {},
    favor = {},
    inTeam = {},
    everItem = {},
    learnedSkill = {},
    defeatedNpc = {},
    interactedNpc = {},
    recruitedNpc = {},
    nativeReq = {},
    itemCounts = nil,
    attr = {},
    dlc = {},
  }
  Bridge.snap = snap
  return (snap.qm ~= nil) or (Bridge.questLib ~= nil and Bridge.questLib:IsValid())
end

function Bridge.getHeroTeamInfo()
  local s = Bridge.snap
  if s and s.heroTeamInfo ~= nil then return s.heroTeamInfo end
  if Bridge.questLib and Bridge.questLib:IsValid() then
    local ok, ti = pcall(function() return Bridge.questLib:GetTeamInfoById(0) end)
    if ok and Utils.live(ti) then
      if s then s.heroTeamInfo = ti end
      return ti
    end
  end
  return nil
end

function Bridge.getQuestStep(qid)
  qid = tonumber(qid)
  if not qid or qid <= 0 then return 0 end
  local s = Bridge.snap
  if s and s.questStep[qid] ~= nil then return s.questStep[qid] end
  local step = 0
  if s and s.qm then
    local ok, v = pcall(function() return s.qm:GetQuestStep(qid) end)
    if ok and type(v) == "number" then step = v end
  elseif Bridge.questLib and Bridge.questLib:IsValid() then
    local ok, v = pcall(function() return Bridge.questLib:GetQuestStep(qid) end)
    if ok and type(v) == "number" then step = v end
  end
  if s then s.questStep[qid] = step end
  return step
end

function Bridge.hasQuest(qid)
  qid = tonumber(qid)
  if not qid or qid <= 0 then return false end
  local s = Bridge.snap
  if s and s.hasQuest[qid] ~= nil then return s.hasQuest[qid] end
  local has = false
  if s and s.qm then
    local ok, v = pcall(function() return s.qm:HasQuest(qid) end)
    if ok and type(v) == "boolean" then
      has = v
    else
      local st = Bridge.getQuestStep(qid)
      has = (st == 1 or st == 4 or st == 2)
    end
  else
    local st = Bridge.getQuestStep(qid)
    has = (st == 1 or st == 4 or st == 2)
  end
  if s then s.hasQuest[qid] = has end
  return has
end

function Bridge.getChildFinishCount(qid)
  qid = tonumber(qid)
  if not qid or qid <= 0 then return 0 end
  local s = Bridge.snap
  if s and s.childFinCount[qid] ~= nil then return s.childFinCount[qid] end
  local cnt = 0
  if s and s.qm and s.qm.GetChildQuestFinishCount then
    local ok, v = pcall(function() return s.qm:GetChildQuestFinishCount(qid) end)
    if ok and type(v) == "number" then cnt = v end
  end
  if s then s.childFinCount[qid] = cnt end
  return cnt
end

function Bridge.getFriendliness(npcId)
  npcId = tonumber(npcId)
  if not npcId or npcId < 0 then return 0 end
  local s = Bridge.snap
  if s and s.favor[npcId] ~= nil then return s.favor[npcId] end
  local val = 0
  if Bridge.npcLib and Bridge.npcLib:IsValid() then
    local ok, v = pcall(function() return Bridge.npcLib:GetFriendliness(npcId) end)
    if ok and type(v) == "number" then val = math.floor(v + 0.001) end
  elseif s and s.nm then
    local ok, v = pcall(function() return s.nm:GetFriendliness(npcId) end)
    if ok and type(v) == "number" then val = math.floor(v + 0.001) end
  end
  if s then s.favor[npcId] = val end
  return val
end

-- Calls UQuestFuncLib::CheckRequirement(FRequirementSetting Setting, FActionStateSetting InStateObject)
-- Both struct arguments are mandatory in C++ (0x14136f2e0 -> 0x140f7d5b0); InStateObject.ObjectState supplies hero UTeamInfo.
function Bridge.checkNativeRequirement(reqType, id, num)
  if not (Bridge.questLib and Bridge.questLib:IsValid()) then return nil end
  local rt = tonumber(reqType) or 0
  local rid = tonumber(id) or 0
  local rnum = tonumber(num) or 0.0
  local s = Bridge.snap
  local cacheKey = string.format("%d:%d:%.4f", rt, rid, rnum)
  if s and s.nativeReq[cacheKey] ~= nil then
    local cached = s.nativeReq[cacheKey]
    if cached == "nil" then return nil end
    return cached
  end

  local setting = {
    Type = rt,
    ID = rid,
    Id = rid,
    Num = rnum,
  }
  local heroTI = Bridge.getHeroTeamInfo()
  local stateObj = heroTI and { ObjectState = heroTI, IntState = 0 } or { IntState = 0 }

  local ok, res = pcall(function()
    return Bridge.questLib:CheckRequirement(setting, stateObj)
  end)
  if not ok and heroTI then
    ok, res = pcall(function()
      return Bridge.questLib:CheckRequirement(setting, { IntState = 0 })
    end)
  end

  local out = (ok and type(res) == "boolean") and res or nil
  if s then
    s.nativeReq[cacheKey] = (out == nil) and "nil" or out
  end
  return out
end

function Bridge.isInTeam(npcId)
  npcId = tonumber(npcId)
  if not npcId or npcId <= 0 then return true end
  local s = Bridge.snap
  if s and s.inTeam[npcId] ~= nil then return s.inTeam[npcId] end
  local inTeam = Bridge.checkNativeRequirement(17, npcId, 0)
  if inTeam == nil and s and s.tm then
    local ok, v = pcall(function() return s.tm:IsInFightTeam(npcId) end)
    if ok and type(v) == "boolean" then inTeam = v end
  end
  if inTeam == nil and Bridge.questLib and Bridge.questLib:IsValid() then
    local ok, ti = pcall(function() return Bridge.questLib:GetTeamInfoById(npcId) end)
    if ok and Utils.live(ti) then inTeam = true end
  end
  inTeam = (inTeam == true)
  if s then s.inTeam[npcId] = inTeam end
  return inTeam
end

local function buildItemCountsMap()
  local s = Bridge.snap
  if not s then return {} end
  if s.itemCounts then return s.itemCounts end
  local counts = {}
  if s.im then
    pcall(function()
      local specs = s.im.ItemSpecs
      if specs and specs.ForEach then
        specs:ForEach(function(_, elem)
          local sp = elem:get()
          if Utils.live(sp) then
            local defId = tonumber(sp.ItemDefId)
            local num = tonumber(sp.Num) or 0
            if defId and defId > 0 and num > 0 then
              counts[defId] = (counts[defId] or 0) + num
            end
          end
        end)
      end
    end)
  end
  s.itemCounts = counts
  return counts
end

function Bridge.getItemCount(itemId)
  itemId = tonumber(itemId)
  if not itemId or itemId <= 0 then return 0 end
  local map = buildItemCountsMap()
  if map[itemId] ~= nil then return map[itemId] end
  return 0
end

-- Queries ItemManager.CurSaveItems (ERequirementType::CurSaveDataItem == 59):
-- Returns true if itemId has EVER been obtained in the current save (even if sold, gifted, equipped, or consumed).
function Bridge.hasEverObtainedItem(itemId)
  itemId = tonumber(itemId)
  if not itemId or itemId <= 0 then return false end
  local s = Bridge.snap
  if s and s.everItem[itemId] ~= nil then return s.everItem[itemId] end
  local got = Bridge.checkNativeRequirement(59, itemId, 1)
  if got == nil then
    got = (Bridge.getItemCount(itemId) > 0)
  elseif not got and Bridge.getItemCount(itemId) > 0 then
    got = true
  end
  got = (got == true)
  if s then s.everItem[itemId] = got end
  return got
end

-- Queries ERequirementType::StudySkill (52) / Hero TeamInfo:HasSkillById(skillId)
function Bridge.hasLearnedSkill(skillId)
  skillId = tonumber(skillId)
  if not skillId or skillId <= 0 then return false end
  local s = Bridge.snap
  if s and s.learnedSkill[skillId] ~= nil then return s.learnedSkill[skillId] end
  local learned = Bridge.checkNativeRequirement(52, skillId, 1)
  if learned == nil then
    local ti = Bridge.getHeroTeamInfo()
    if ti and ti.HasSkillById then
      local ok, v = pcall(function() return ti:HasSkillById(skillId) end)
      if ok and type(v) == "boolean" then learned = v end
    end
  end
  learned = (learned == true)
  if s then s.learnedSkill[skillId] = learned end
  return learned
end

-- Queries NPCManager.NPCComparedIds (ERequirementType::CompareWin == 55)
function Bridge.hasDefeatedNPC(npcId)
  npcId = tonumber(npcId)
  if not npcId or npcId <= 0 then return false end
  local s = Bridge.snap
  if s and s.defeatedNpc[npcId] ~= nil then return s.defeatedNpc[npcId] end
  local won = (Bridge.checkNativeRequirement(55, npcId, 1) == true)
  if s then s.defeatedNpc[npcId] = won end
  return won
end

-- Queries ERequirementType::InteractWithNPC (51)
function Bridge.hasInteractedNPC(npcId)
  npcId = tonumber(npcId)
  if not npcId or npcId <= 0 then return false end
  local s = Bridge.snap
  if s and s.interactedNpc[npcId] ~= nil then return s.interactedNpc[npcId] end
  local hit = (Bridge.checkNativeRequirement(51, npcId, 1) == true)
  if s then s.interactedNpc[npcId] = hit end
  return hit
end

-- Queries ERequirementType::EnterTeamNPC (54)
function Bridge.hasEverRecruitedNPC(npcId)
  npcId = tonumber(npcId)
  if not npcId or npcId <= 0 then return false end
  local s = Bridge.snap
  if s and s.recruitedNpc[npcId] ~= nil then return s.recruitedNpc[npcId] end
  local rec = (Bridge.checkNativeRequirement(54, npcId, 1) == true) or Bridge.isInTeam(npcId)
  if s then s.recruitedNpc[npcId] = rec end
  return rec
end

function Bridge.getHeroAttr(attrId)
  attrId = tonumber(attrId)
  if not attrId then return nil end
  local s = Bridge.snap
  if s and s.attr[attrId] ~= nil then return s.attr[attrId] end
  local val = nil
  if Bridge.npcLib and Bridge.npcLib:IsValid() then
    local ok, v = pcall(function() return Bridge.npcLib:GetFloatAttribute(0, attrId) end)
    if ok and type(v) == "number" then val = math.floor(v + 0.001) end
  end
  if s and val ~= nil then s.attr[attrId] = val end
  return val
end

function Bridge.hasDLC(dlcReqType)
  dlcReqType = tonumber(dlcReqType) or 60
  local s = Bridge.snap
  if s and s.dlc[dlcReqType] ~= nil then return s.dlc[dlcReqType] end
  local owned = Bridge.checkNativeRequirement(dlcReqType, 0, 0)
  if owned == nil then owned = true end
  if s then s.dlc[dlcReqType] = owned end
  return owned
end

function Bridge.getNPCDynamicLocation(npcId)
  npcId = tonumber(npcId)
  if not npcId or npcId <= 0 then return nil end
  if not (Bridge.npcLib and Bridge.npcLib:IsValid()) then return nil end
  local ok, txt = pcall(function()
    local r = Bridge.npcLib:GetNPCLocationMapName(npcId)
    if r and r.ToString then return r:ToString() end
    return tostring(r or "")
  end)
  if ok and type(txt) == "string" and txt ~= "" and txt ~= "None" then
    return txt
  end
  return nil
end

-- Evaluate a single structured requirement { type = <int|str>, id = <int>, num = <number>, label = <optional>, root_id = <optional> }
-- Returns: passed (bool), richLine (string), kind ("prereq"|"cutoff"|"cond"|"dlc")
local REQ_NAME_TO_CODE = {
  Item = 1, AttrLow = 2, AttrUp = 3, PreQuest = 4, SkillLv = 5,
  Friendliness = 6, GuildFriendliness = 7, GuildHonor = 8, JingMai = 9,
  HasQuest = 10, NoQuest = 11, Money = 12, OnlyHero = 13, FriendlinessUp = 14,
  ItemMax = 15, GuildHonorMax = 16, TeamMember = 17, AggregationItem = 18,
  HasNPCInfo = 26, FightingCapacity = 27, DifficultyMode = 28,
  CurrentSkillLv = 50, InteractWithNPC = 51, StudySkill = 52, SavedItem = 53,
  EnterTeamNPC = 54, CompareWin = 55, PreQuestOnHell = 58, CurSaveDataItem = 59,
  bBuyDLC2 = 60, IsMaxDifficultyLevelUnlocked = 61, bBuyDLC_WuJiaJiuShi = 63,
  WeaponRequirement = 64, CheckNeiGong = 65, CheckTower = 66,
}

function Bridge.evalRequirement(req, questTitleLookup)
  if not req then return true, "", "cond" end
  local rtype = req.type
  if type(rtype) == "string" then
    rtype = REQ_NAME_TO_CODE[rtype] or tonumber(rtype) or 0
  end
  local id = tonumber(req.id) or 0
  local num = tonumber(req.num) or 0
  local customLabel = req.label
  local rootId = tonumber(req.root_id) or 0

  local function qTitle(qid)
    if questTitleLookup and questTitleLookup[qid] then return questTitleLookup[qid] end
    return Lookup.questName(qid)
  end

  if rtype == 4 or rtype == 58 then
    -- PreQuest: step == math.floor(num)
    local targetStep = math.floor(num + 0.001)
    local curStep = Bridge.getQuestStep(id)
    local passed = (curStep == targetStep)
    local native = Bridge.checkNativeRequirement(rtype, id, num)
    if native ~= nil then passed = native end
    local qn = Utils.escapeRich(customLabel or qTitle(id))
    if targetStep == 4 then
      -- If id itself failed (step==2), OR id is a sub-step of a non-repeatable root quest that ALREADY finished (rootStep==4)
      -- without completing sub-step id, then another mutually exclusive branch was chosen -> permanently unreachable!
      if not passed then
        if curStep == 2 then
          local line = string.format("前置《%s》(已失败)", qn)
          return false, Utils.rtR("✘ " .. line), "cutoff"
        end
        if rootId > 0 and rootId ~= id then
          local rStep = Bridge.getQuestStep(rootId)
          if rStep == 4 or rStep == 2 then
            local line = string.format("分支不符：《%s》", qn)
            return false, Utils.rtR("✘ " .. line), "cutoff"
          end
        end
      end
      local stateTxt = (curStep == 4) and "完成" or ((curStep == 1) and "进行中" or ((curStep == 2) and "失败" or "未做"))
      local line = string.format("前置《%s》(%s)", qn, stateTxt)
      return passed, passed and Utils.rtG("✔ " .. line) or Utils.rtY("✘ " .. line), "prereq"
    elseif targetStep == 1 then
      -- If the step already advanced to 4 (Finished) or 2 (Failed), its 'step == 1 only' window has passed!
      if not passed and (curStep == 4 or curStep == 2) then
        local line = string.format("限时节点《%s》(已过)", qn)
        return false, Utils.rtR("✘ " .. line), "cutoff"
      end
      local line = string.format("进行中《%s》", qn)
      return passed, passed and Utils.rtG("✔ " .. line) or Utils.rtY("✘ " .. line), "prereq"
    elseif targetStep == 0 then
      local line = string.format("限《%s》前", qn)
      return passed, passed and Utils.rtG("✔ " .. line) or Utils.rtR("✘ 逾期：" .. line), "cutoff"
    else
      local line = string.format("推进《%s》", qn)
      return passed, passed and Utils.rtG("✔ " .. line) or Utils.rtY("✘ " .. line), "prereq"
    end

  elseif rtype == 10 then
    local passed = Bridge.hasQuest(id)
    local qn = Utils.escapeRich(customLabel or qTitle(id))
    local line = string.format("已接《%s》", qn)
    return passed, passed and Utils.rtG("✔ " .. line) or Utils.rtY("✘ " .. line), "prereq"

  elseif rtype == 11 then
    local targetStep = math.floor(num + 0.001)
    local passed
    if targetStep > 0 then
      passed = (Bridge.getQuestStep(id) ~= targetStep)
    else
      local native = Bridge.checkNativeRequirement(11, id, num)
      if native ~= nil then
        passed = native
      else
        passed = not Bridge.hasQuest(id)
      end
    end
    local qn = Utils.escapeRich(customLabel or qTitle(id))
    local rawLine = customLabel and Utils.escapeRich(customLabel) or string.format("未触发《%s》", qn)
    return passed, passed and Utils.rtG("✔ " .. rawLine) or Utils.rtR("✘ 互斥/逾期：" .. rawLine), "cutoff"

  elseif rtype == 6 then
    local cur = Bridge.getFriendliness(id)
    local need = math.floor(num + 0.001)
    local passed = (cur >= need)
    local npc = Utils.escapeRich(Lookup.npcName(id))
    local line = string.format("%s好感 %d/≥%d", npc, cur, need)
    return passed, passed and Utils.rtG("✔ " .. line) or Utils.rtR("✘ " .. line), "cond"

  elseif rtype == 14 then
    local cur = Bridge.getFriendliness(id)
    local cap = math.floor(num + 0.001)
    local passed = (cur < cap)
    local npc = Utils.escapeRich(Lookup.npcName(id))
    local line = string.format("%s好感 %d/＜%d", npc, cur, cap)
    return passed, passed and Utils.rtG("✔ " .. line) or Utils.rtR("✘ " .. line), "cond"

  elseif rtype == 17 or rtype == 54 then
    local passed = (rtype == 17) and Bridge.isInTeam(id) or Bridge.hasEverRecruitedNPC(id)
    local npc = Utils.escapeRich(Lookup.npcName(id))
    local label = (rtype == 17) and string.format("%s在队 (%s)", npc, passed and "在队" or "不在队")
      or string.format("曾招募%s (%s)", npc, passed and "已满足" or "未满足")
    return passed, passed and Utils.rtG("✔ " .. label) or Utils.rtR("✘ " .. label), "cond"

  elseif rtype == 1 or rtype == 18 then
    local need = math.max(1, math.floor(num + 0.001))
    local cur = Bridge.getItemCount(id)
    local native = Bridge.checkNativeRequirement(rtype, id, need)
    local passed = (native ~= nil) and native or (cur >= need)
    if passed and cur < need then cur = need end
    local iname = Utils.escapeRich(Lookup.itemName(id))
    local line = string.format("【%s】 %d/%d", iname, cur, need)
    return passed, passed and Utils.rtG("✔ " .. line) or Utils.rtR("✘ " .. line), "cond"

  elseif rtype == 59 then
    local passed = Bridge.hasEverObtainedItem(id)
    local iname = Utils.escapeRich(Lookup.itemName(id))
    local line = string.format("曾获得【%s】", iname)
    return passed, passed and Utils.rtG("✔ " .. line) or Utils.rtR("✘ " .. line), "cond"

  elseif rtype == 15 then
    local cap = math.floor(num + 0.001)
    local cur = Bridge.getItemCount(id)
    local native = Bridge.checkNativeRequirement(15, id, cap)
    local passed = (native ~= nil) and native or (cur < cap)
    local iname = Utils.escapeRich(Lookup.itemName(id))
    local line = string.format("未持有【%s】", iname)
    return passed, passed and Utils.rtG("✔ " .. line) or Utils.rtY("✘ " .. line), "cond"

  elseif rtype == 12 then
    local need = math.floor(num + 0.001)
    local native = Bridge.checkNativeRequirement(12, 0, need)
    local passed = (native ~= nil) and native or true
    local line = string.format("铜钱 ＞ %d", need)
    return passed, passed and Utils.rtG("✔ " .. line) or Utils.rtR("✘ " .. line), "cond"

  elseif rtype == 2 or rtype == 3 then
    local need = math.floor(num + 0.001)
    local cur = Bridge.getHeroAttr(id)
    local native = Bridge.checkNativeRequirement(rtype, id, num)
    local passed = (native ~= nil) and native or (cur ~= nil and ((rtype == 2 and cur >= need) or (rtype == 3 and cur < need)) or false)
    local aname = Utils.escapeRich(Lookup.attrName(id))
    local curStr = (cur ~= nil) and (tostring(cur) .. "/") or ""
    local op = (rtype == 2) and "≥" or "＜"
    local line = string.format("%s %s%s%d", aname, curStr, op, need)
    return passed, passed and Utils.rtG("✔ " .. line) or Utils.rtR("✘ " .. line), "cond"

  elseif rtype == 5 or rtype == 50 or rtype == 52 or rtype == 65 then
    local need = math.max(1, math.floor(num + 0.001))
    local passed
    if rtype == 52 then
      passed = Bridge.hasLearnedSkill(id)
    else
      local native = Bridge.checkNativeRequirement(rtype, id, num)
      passed = (native ~= nil) and native or Bridge.hasLearnedSkill(id)
    end
    local sname = Utils.escapeRich(Lookup.skillName(id))
    local line = (rtype == 52) and string.format("已习得《%s》", sname)
      or string.format("《%s》≥%d级", sname, need)
    return passed, passed and Utils.rtG("✔ " .. line) or Utils.rtR("✘ " .. line), "cond"

  elseif rtype == 55 then
    local passed = Bridge.hasDefeatedNPC(id)
    local npc = Utils.escapeRich(Lookup.npcName(id))
    local line = string.format("已切磋战胜%s", npc)
    return passed, passed and Utils.rtG("✔ " .. line) or Utils.rtR("✘ " .. line), "cond"

  elseif rtype == 8 or rtype == 7 then
    local need = math.floor(num + 0.001)
    local native = Bridge.checkNativeRequirement(rtype, id, num)
    local passed = (native == true)
    local gname = Utils.escapeRich(Lookup.guildName(id))
    local kindLbl = (rtype == 8) and "贡献" or "好感"
    local line = string.format("%s%s ≥%d", gname, kindLbl, need)
    return passed, passed and Utils.rtG("✔ " .. line) or Utils.rtR("✘ " .. line), "cond"

  elseif rtype == 60 then
    local passed = Bridge.hasDLC(60)
    local line = "DLC《碧海仙踪》"
    return passed, passed and Utils.rtG("✔ " .. line) or Utils.rtR("✘ " .. line), "dlc"

  elseif rtype == 61 then
    local native = Bridge.checkNativeRequirement(61, id, num)
    local passed = (native == true)
    local line = "解锁极难难度（二周目传承）"
    return passed, passed and Utils.rtG("✔ " .. line) or Utils.rtY("✘ " .. line), "dlc"

  elseif rtype == 63 then
    local passed = Bridge.hasDLC(63)
    local line = "DLC《武家旧事》"
    return passed, passed and Utils.rtG("✔ " .. line) or Utils.rtR("✘ " .. line), "dlc"
  end

  -- Generic fallback via native CheckRequirement
  local native = Bridge.checkNativeRequirement(rtype, id, num)
  local passed = (native ~= false)
  if customLabel and customLabel ~= "" then
    return passed, passed and Utils.rtG("✔ " .. Utils.escapeRich(customLabel)) or Utils.rtR("✘ " .. Utils.escapeRich(customLabel)), "cond"
  end
  return passed, "", "cond"
end

-- Controls JHPlayerController +0x573 via Default__ManagerFuncLib:EnableBagUI:
-- When false (pc[0x573] = 1), AJHPlayerController::InputKey close-on-B/Esc (0x140fe2090 / 0x140fdf360)
-- returns early BEFORE calling vm:Hide().
function Bridge.setBagUIEnabled(enabled)
  if not ensureLibs() then return false end
  local lib = Bridge.managerLib
  -- Bridge.managerLib is the CDO Default__ManagerFuncLib, so use IsValid() rather than Utils.live().
  if not lib or not lib:IsValid() or not lib.EnableBagUI then return false end
  local ok = pcall(function() lib:EnableBagUI(enabled and true or false) end)
  return ok
end

-- Diverts Slate focus to SGameViewport via Default__WidgetBlueprintLibrary:SetFocusToGameViewport(),
-- removing WorldMapView from FWidgetPath so NativeOnPreviewKeyDown (0x1411355f0 -> 0x14113e120) does not fire.
function Bridge.focusGameViewport()
  ensureLibs()
  local wlib = Bridge.widgetLib
  if not wlib or not wlib:IsValid() or not wlib.SetFocusToGameViewport then return false end
  local ok = pcall(function() wlib:SetFocusToGameViewport() end)
  return ok
end

-- Creates a standalone UUserWidget instance outside WorldMapView's widget subtree.
function Bridge.createStandaloneWidget(classPath)
  ensureLibs()
  local wlib = Bridge.widgetLib
  if not wlib or not wlib:IsValid() or not wlib.Create then return nil end
  local pc = Bridge.getWorldAndPlayer()
  if not Utils.live(pc) then return nil end
  local cls = Utils.findClass(classPath)
  if not cls or not cls:IsValid() then return nil end
  local ok, w = pcall(function() return wlib:Create(pc, cls, pc) end)
  if ok and Utils.live(w) then return w end
  return nil
end

return Bridge

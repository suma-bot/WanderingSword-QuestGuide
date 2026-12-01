-- Evaluates current Main Story Chapter, Quest Triggerability, Live Save Flags, and Per-City Badges

local Utils = require("utils")
local Bridge = require("game_bridge")
local ConfigState = require("config_state")
local CityNodes = require("data.city_nodes")
local Lookup = require("data.lookup_names")

local Evaluator = {
  lastSnapshotAt = 0,
  lastConfigRev = -1,
  cachedResult = nil,
}

-- Ordered Main Story Chapters & Exact Main Quest IDs (verified from Quests.json)
Evaluator.CHAPTERS = {
  { id = 1, name = "第一章·初出茅庐（梧桐村～狂风寨）", min_q = 0 },
  { id = 2, name = "第二章·武当新秀与资深弟子（拜师武当～再赴平康）", min_q = 5200 },
  { id = 3, name = "第三章·精英弟子与北境风云（品剑大会～不风山～叛徒）", min_q = 5304 },
  { id = 4, name = "第四章·传功弟子与天水祝寿（晋升传功～百善未及一恶）", min_q = 5750 },
  { id = 5, name = "第五章·执法弟子与南疆少林（南疆风云～丐帮～少林诡夜）", min_q = 5850 },
  { id = 6, name = "第六章·真武首座与天山决战（英雄大会～决战天山之巅）", min_q = 5980 },
  { id = 7, name = "第七章·烟尘回响与终章奇谭（少林剑决～天佛窟～玉龙吟）", min_q = 20000 },
}

-- Exact 60 Shown Main Quest IDs in narrative order
local MAIN_QUEST_ANCHORS = {
  -- Ch1
  5000, 5020, 5053, 5062, 5074, 5110, 5150, 5176,
  -- Ch2
  5200, 5213, 5231, 5242, 5246, 5275,
  -- Ch3
  5304, 5330, 5346, 5368, 5454, 5500, 5550, 5580, 5600, 5680, 5700, 5749,
  -- Ch4
  5750, 5755, 5780, 5820,
  -- Ch5 + Nanjiang
  5850, 5860, 7005, 7140, 7250, 7280, 7300, 8000, 8030, 8080, 8499, 8800, 8830, 5920, 5940, 9254, 9140,
  -- Ch6
  5980, 5990, 6050, 6080, 6110, 6150,
  -- Ch7 (Yanchen)
  20000, 22000, 22100, 22170, 24000, 24020,
}

function Evaluator.detectMainProgress(questDB)
  local highestBaseMain = 0 -- within 5000..6150
  local activeMainId = nil
  local activeMainTitle = nil
  local inYanchen = false

  for _, qid in ipairs(MAIN_QUEST_ANCHORS) do
    local st = Bridge.getQuestStep(qid)
    if st == 1 or st == 4 then
      if qid >= 5000 and qid <= 6150 and qid > highestBaseMain then
        highestBaseMain = qid
      end
      if qid >= 20000 then
        inYanchen = true
      end
      if st == 1 then
        activeMainId = qid
        activeMainTitle = Lookup.questName(qid)
      end
    end
  end

  local chapter = 1
  if inYanchen or Bridge.getQuestStep(6150) == 4 then
    chapter = 7
  elseif highestBaseMain >= 5980 then
    chapter = 6
  elseif highestBaseMain >= 5850 or Bridge.hasQuest(7005) then
    chapter = 5
  elseif highestBaseMain >= 5750 then
    chapter = 4
  elseif highestBaseMain >= 5304 then
    chapter = 3
  elseif highestBaseMain >= 5200 then
    chapter = 2
  else
    chapter = 1
  end

  local chObj = Evaluator.CHAPTERS[chapter] or Evaluator.CHAPTERS[1]
  local summary = chObj.name
  if activeMainTitle and activeMainTitle ~= "" then
    summary = string.format("%s ｜ 当前主线：《%s》", chObj.name, activeMainTitle)
  end

  return {
    chapter = chapter,
    highestMain = highestBaseMain,
    activeMainId = activeMainId,
    activeMainTitle = activeMainTitle,
    summary = summary,
  }
end

-- Status Priority for sorting in "可触发":
-- 1 = ready ([可接])
-- 2 = active_hidden ([进行中·隐藏])
-- 3 = unmet_cond ([条件未满])
-- 4 = need_prereq ([需前置])
-- 5 = memo ([常驻备忘])
-- 6 = read_marked ([已阅])
local STATUS_ORDER = {
  ready = 1,
  active_hidden = 2,
  unmet_cond = 3,
  need_prereq = 4,
  memo = 5,
  read_marked = 6,
}

function Evaluator.evaluateEntry(entry, mainProg, questDB)
  local qid = tonumber(entry.quest_id) or 0
  local isHiddenType = (entry.is_hidden == true) or (entry.kind == "hidden") or (entry.kind == "dialogue")
  local isContainer = (entry.container_quest == true)
  local isReadManual = ConfigState.isRead(entry.id)

  -- 1. Check completion via primary QuestId, sub-steps, ever-obtained items, learned skills, or NPC sparring wins
  local curStep = (qid > 0) and Bridge.getQuestStep(qid) or 0
  if curStep == 4 and not isContainer then
    return { status = "done", entry = entry }
  end
  if entry.done_quests then
    for _, dqid in ipairs(entry.done_quests) do
      if Bridge.getQuestStep(dqid) == 4 then
        return { status = "done", entry = entry }
      end
    end
  end
  if entry.done_all_quests and #entry.done_all_quests > 0 then
    local allDone = true
    for _, dqid in ipairs(entry.done_all_quests) do
      if Bridge.getQuestStep(dqid) ~= 4 then allDone = false; break end
    end
    if allDone then
      return { status = "done", entry = entry }
    end
  end
  if entry.done_when_has_quest then
    for _, hqid in ipairs(entry.done_when_has_quest) do
      if Bridge.hasQuest(hqid) then
        return { status = "done", entry = entry }
      end
    end
  end
  if entry.done_items then
    for _, iid in ipairs(entry.done_items) do
      if Bridge.hasEverObtainedItem(iid) then
        return { status = "done", entry = entry }
      end
    end
  end
  if entry.done_all_items and #entry.done_all_items > 0 then
    local allGot = true
    for _, iid in ipairs(entry.done_all_items) do
      if not Bridge.hasEverObtainedItem(iid) then allGot = false; break end
    end
    if allGot then
      return { status = "done", entry = entry }
    end
  end
  if entry.done_skills then
    for _, sid in ipairs(entry.done_skills) do
      if Bridge.hasLearnedSkill(sid) then
        return { status = "done", entry = entry }
      end
    end
  end
  if entry.done_compare_npcs then
    for _, nid in ipairs(entry.done_compare_npcs) do
      if Bridge.hasDefeatedNPC(nid) then
        return { status = "done", entry = entry }
      end
    end
  end

  -- 2. Check failure of QuestId or explicit fail_quests
  if curStep == 2 and not isContainer then
    return { status = "expired", entry = entry }
  end
  if entry.fail_quests then
    for _, fqid in ipairs(entry.fail_quests) do
      if Bridge.getQuestStep(fqid) == 2 then
        return { status = "expired", entry = entry }
      end
    end
  end

  -- 3. Check if native shown quest is already active (in "未完成" tab)
  if curStep == 1 and not isHiddenType then
    return {
      status = "active_native",
      entry = entry,
      hasDeadline = (entry.deadline_text ~= nil and entry.deadline_text ~= ""),
      hasMutex = (entry.mutex_text ~= nil and entry.mutex_text ~= ""),
    }
  end

  -- 3b. Deduplicate repeatable random-pool quests (e.g. 民以食为天 4 dishes) when unstarted (curStep == 0):
  -- Once any sibling in the pool has been started or completed, or if this is a non-primary pool variant, collapse it
  -- while preserving full lookup/enrichment when the engine actually rolls curStep == 1 or 4.
  if curStep == 0 and entry.pool_siblings then
    for _, sqid in ipairs(entry.pool_siblings) do
      local sst = Bridge.getQuestStep(sqid)
      if sst == 1 or sst == 4 then
        return { status = "done", entry = entry }
      end
    end
    if entry.pool_primary and entry.pool_primary ~= qid then
      return { status = "done", entry = entry }
    end
  end

  -- 4. Check DLC ownership first (don't clutter if player doesn't own that DLC)
  if entry.dlc == "bihai" and not Bridge.hasDLC(60) then
    return { status = "locked_dlc", entry = entry }
  elseif entry.dlc == "wujia" and not Bridge.hasDLC(63) then
    return { status = "locked_dlc", entry = entry }
  end

  local canExpire = (curStep == 0) or isContainer

  -- 5. Evaluate cutoffs / expiration gates (NoQuest / cutoff_reqs) & max_chapter ceiling first
  local cutoffLines = {}
  if canExpire and entry.cutoff_reqs then
    for _, cr in ipairs(entry.cutoff_reqs) do
      local ok, line = Bridge.evalRequirement(cr, questDB and questDB.titleByQuestId)
      if line ~= "" then cutoffLines[#cutoffLines + 1] = line end
      if not ok then
        return { status = "expired", entry = entry, cutoffLines = cutoffLines }
      end
    end
  end

  if canExpire and entry.max_chapter and mainProg.chapter > entry.max_chapter then
    return { status = "expired", entry = entry }
  end

  -- 6. Evaluate main_gates & min_chapter conjunctive window
  local mainUnlocked = true
  local mainReqLines = {}
  if entry.min_chapter and entry.min_chapter > mainProg.chapter then
    mainUnlocked = false
  end
  if entry.main_gates and #entry.main_gates > 0 then
    for _, mg in ipairs(entry.main_gates) do
      local ok, line, kind = Bridge.evalRequirement(mg, questDB and questDB.titleByQuestId)
      if line ~= "" then mainReqLines[#mainReqLines + 1] = line end
      if not ok then
        if kind == "cutoff" and canExpire then
          return { status = "expired", entry = entry }
        end
        mainUnlocked = false
      end
    end
  elseif entry.any_main_gates and #entry.any_main_gates > 0 then
    local anyGateOk = false
    local allGateCutoff = true
    for _, mg in ipairs(entry.any_main_gates) do
      local ok, line, kind = Bridge.evalRequirement(mg, questDB and questDB.titleByQuestId)
      if line ~= "" then mainReqLines[#mainReqLines + 1] = line end
      if ok then
        anyGateOk = true
        allGateCutoff = false
      elseif kind ~= "cutoff" then
        allGateCutoff = false
      end
    end
    if allGateCutoff and canExpire then
      return { status = "expired", entry = entry }
    end
    if not anyGateOk then mainUnlocked = false end
  end

  if not mainUnlocked and (curStep ~= 1 or isContainer) then
    return { status = "future_main", entry = entry }
  end

  -- 7. Evaluate side-quest prerequisites, live trigger conditions, & alternative trigger paths
  local prereqOk = true
  local condOk = true
  local reqLines = {}
  for _, ml in ipairs(mainReqLines) do
    reqLines[#reqLines + 1] = ml
  end

  if entry.prereq_reqs then
    for _, pr in ipairs(entry.prereq_reqs) do
      local ok, line, kind = Bridge.evalRequirement(pr, questDB and questDB.titleByQuestId)
      if line ~= "" then reqLines[#reqLines + 1] = line end
      if not ok then
        if kind == "cutoff" and canExpire then
          return { status = "expired", entry = entry }
        end
        prereqOk = false
      end
    end
  end

  if entry.cond_reqs then
    for _, cd in ipairs(entry.cond_reqs) do
      local ok, line, kind = Bridge.evalRequirement(cd, questDB and questDB.titleByQuestId)
      if line ~= "" then reqLines[#reqLines + 1] = line end
      if not ok then
        if kind == "dlc" then
          return { status = "locked_dlc", entry = entry }
        elseif kind == "cutoff" and canExpire then
          return { status = "expired", entry = entry }
        elseif kind == "prereq" then
          prereqOk = false
        else
          condOk = false
        end
      end
    end
  end

  -- Support disjunctive alternative start triggers (OR of conjunctive trigger requirement lists)
  if entry.any_trigger_reqs and #entry.any_trigger_reqs > 0 then
    local bestBranch = nil
    local bestScore = -1
    for _, branch in ipairs(entry.any_trigger_reqs) do
      local bExpired = false
      local bDlcLocked = false
      local bPrereqOk = true
      local bCondOk = true
      local bLines = {}
      for _, br in ipairs(branch) do
        local ok, line, kind = Bridge.evalRequirement(br, questDB and questDB.titleByQuestId)
        if line ~= "" then bLines[#bLines + 1] = line end
        if not ok then
          if kind == "dlc" then
            bDlcLocked = true
          elseif kind == "cutoff" and canExpire then
            bExpired = true
          elseif kind == "prereq" then
            bPrereqOk = false
          else
            bCondOk = false
          end
        end
      end
      if not bExpired and not bDlcLocked then
        local score = (bPrereqOk and bCondOk) and 3 or (bPrereqOk and 2 or 1)
        if score > bestScore then
          bestScore = score
          bestBranch = { prereqOk = bPrereqOk, condOk = bCondOk, lines = bLines }
        end
      end
    end
    if not bestBranch then
      if canExpire then
        return { status = "expired", entry = entry }
      end
      prereqOk = false
    else
      if not bestBranch.prereqOk then prereqOk = false end
      if not bestBranch.condOk then condOk = false end
      for _, bl in ipairs(bestBranch.lines) do
        reqLines[#reqLines + 1] = bl
      end
    end
  end

  for _, cl in ipairs(cutoffLines) do
    reqLines[#reqLines + 1] = cl
  end

  -- Determine final triggerable status
  local status = "ready"
  if isReadManual then
    if ConfigState.state.hide_read then
      return { status = "done_read_hidden", entry = entry, reqLines = reqLines }
    else
      status = "read_marked"
    end
  elseif entry.is_memo then
    status = "memo"
  elseif not prereqOk then
    status = "need_prereq"
  elseif not condOk then
    status = "unmet_cond"
  elseif curStep == 1 and isHiddenType and not isContainer then
    status = "active_hidden"
  else
    status = "ready"
  end

  local hasDeadline = (not entry.is_memo) and ((entry.deadline_text ~= nil and entry.deadline_text ~= "") or (entry.cutoff_reqs and #entry.cutoff_reqs > 0) or false)
  local hasMutex = (entry.mutex_text ~= nil and entry.mutex_text ~= "") or (entry.unique_items_text ~= nil and entry.unique_items_text ~= "")

  return {
    status = status,
    sortRank = STATUS_ORDER[status] or 9,
    entry = entry,
    reqLines = reqLines,
    prereqOk = prereqOk,
    condOk = condOk,
    isReadManual = isReadManual,
    hasDeadline = hasDeadline,
    hasMutex = hasMutex,
  }
end

-- Helper for Pass 2 transitive prerequisite expiration check
local function isReqPrereqDead(req, byQuestId)
  local rt = tonumber(req.type) or 0
  if rt ~= 4 and rt ~= 58 then return false end
  local targetStep = math.floor((tonumber(req.num) or 0) + 0.001)
  if targetStep ~= 4 and targetStep ~= 1 then return false end
  local rid = tonumber(req.id) or 0
  if rid <= 0 then return false end
  local cur = Bridge.getQuestStep(rid)
  if cur == targetStep then return false end
  if cur == 2 then return true end
  local rootId = tonumber(req.root_id) or rid
  if rootId > 0 and Bridge.getQuestStep(rootId) == 2 then return true end
  local preEv = byQuestId[rid] or byQuestId[rootId]
  if preEv and preEv.status == "expired" then
    return true
  end
  return false
end

function Evaluator.refresh(questDB, force)
  local now = os.clock()
  if not force and Evaluator.cachedResult
    and (now - Evaluator.lastSnapshotAt) < 0.40
    and Evaluator.lastConfigRev == ConfigState.revision then
    return Evaluator.cachedResult
  end

  if not Bridge.beginSnapshot() then
    return Evaluator.cachedResult
  end

  Evaluator.lastSnapshotAt = now
  Evaluator.lastConfigRev = ConfigState.revision

  local mainProg = Evaluator.detectMainProgress(questDB)
  local playerCityKey, playerMapName = Bridge.getCurrentCityKey()

  local byEntryId = {}
  local byQuestId = {}
  local orderedEvals = {}

  -- Pass 1: Evaluate each entry independently against live save flags
  for _, entry in ipairs(questDB.allEntries) do
    local ev = Evaluator.evaluateEntry(entry, mainProg, questDB)
    orderedEvals[#orderedEvals + 1] = ev
    byEntryId[entry.id] = ev
    if entry.quest_id and entry.quest_id > 0 and not byQuestId[entry.quest_id] then
      byQuestId[entry.quest_id] = ev
    end
  end

  -- Pass 2: Propagate transitive prerequisite expiration (up to 3 hops for multi-part side quest chains)
  for _ = 1, 3 do
    local changed = false
    for _, ev in ipairs(orderedEvals) do
      if ev.status == "need_prereq" or ev.status == "ready" or ev.status == "unmet_cond" then
        local e = ev.entry
        local dead = false
        if ev.status == "need_prereq" and e.prereq_reqs then
          for _, pr in ipairs(e.prereq_reqs) do
            if isReqPrereqDead(pr, byQuestId) then
              dead = true
              break
            end
          end
        end
        if not dead and e.any_trigger_reqs and #e.any_trigger_reqs > 0 then
          local anyAlive = false
          for _, branch in ipairs(e.any_trigger_reqs) do
            local branchDead = false
            for _, br in ipairs(branch) do
              local ok, _, kind = Bridge.evalRequirement(br, questDB.titleByQuestId)
              if not ok and (kind == "cutoff" or kind == "dlc" or isReqPrereqDead(br, byQuestId)) then
                branchDead = true
                break
              end
            end
            if not branchDead then
              anyAlive = true
              break
            end
          end
          if not anyAlive then dead = true end
        end
        if dead then
          ev.status = "expired"
          changed = true
        end
      end
    end
    if not changed then break end
  end

  -- Pass 3: Aggregate filtered lists, badge counts, and per-city World Map pins
  local triggerableAll = {}
  local triggerableFiltered = {}
  local cityStats = {}

  local counts = {
    totalTriggerable = 0,
    ready = 0,
    activeHidden = 0,
    unmetCond = 0,
    needPrereq = 0,
    urgent = 0,
  }

  local function ensureCityStat(cityKey)
    local node = CityNodes.resolve(cityKey)
    if not node then return nil end
    local k = node.key
    local cs = cityStats[k]
    if not cs then
      cs = {
        key = k,
        node = node,
        readyCount = 0,
        unmetCount = 0,
        prereqCount = 0,
        activeCount = 0,
        urgentCount = 0,
        isTrackedTarget = false,
        isPlayerHere = (playerCityKey == k),
        keyNPCMap = {},
        keyNPCList = {},
        entries = {},
      }
      cityStats[k] = cs
    end
    return cs
  end

  if playerCityKey then
    ensureCityStat(playerCityKey)
  end

  local trackedId = ConfigState.state.tracked_id

  for _, ev in ipairs(orderedEvals) do
    local entry = ev.entry
    local st = ev.status
    local isTriggerableTab = (st == "ready" or st == "active_hidden" or st == "unmet_cond" or st == "need_prereq" or st == "memo" or st == "read_marked")

    if isTriggerableTab then
      triggerableAll[#triggerableAll + 1] = ev
      if st ~= "read_marked" and st ~= "memo" then
        counts.totalTriggerable = counts.totalTriggerable + 1
      end
      if st == "ready" then counts.ready = counts.ready + 1
      elseif st == "active_hidden" then counts.activeHidden = counts.activeHidden + 1
      elseif st == "unmet_cond" then counts.unmetCond = counts.unmetCond + 1
      elseif st == "need_prereq" then counts.needPrereq = counts.needPrereq + 1 end
      if ev.hasDeadline and st ~= "read_marked" and st ~= "memo" then
        counts.urgent = counts.urgent + 1
      end

      if ConfigState.state.filter_mode == "all" or st == "ready" or st == "active_hidden" then
        triggerableFiltered[#triggerableFiltered + 1] = ev
      end
    end

    -- Aggregate city markers for real Triggerable + Active Native quests (exclude static memos so World Map stays 100% accurate).
    -- Always anchor each quest strictly to its primary city (cities[1]) so toggling tracking never inflates pending city counts.
    if (isTriggerableTab and st ~= "memo" and st ~= "read_marked") or st == "active_native" then
      local cities = entry.cities or (entry.city and { entry.city } or {})
      local isThisTracked = (trackedId ~= "" and entry.id == trackedId)
      local primaryCity = cities[1]
      if primaryCity and primaryCity ~= "" then
        local cs = ensureCityStat(primaryCity)
        if cs then
          if st == "ready" or st == "active_hidden" then
            cs.readyCount = cs.readyCount + 1
          elseif st == "unmet_cond" then
            cs.unmetCount = cs.unmetCount + 1
          elseif st == "need_prereq" then
            cs.prereqCount = cs.prereqCount + 1
          elseif st == "active_native" then
            cs.activeCount = cs.activeCount + 1
          end
          if ev.hasDeadline then
            cs.urgentCount = cs.urgentCount + 1
          end
          if isThisTracked then
            cs.isTrackedTarget = true
          end
          cs.entries[#cs.entries + 1] = ev
          if entry.key_npcs then
            for _, npcItem in ipairs(entry.key_npcs) do
              local nName = type(npcItem) == "table" and npcItem.name or tostring(npcItem)
              local nCity = type(npcItem) == "table" and npcItem.city or nil
              if nName and nName ~= "" and (not nCity or CityNodes.resolve(nCity) == cs.node) then
                if not cs.keyNPCMap[nName] then
                  cs.keyNPCMap[nName] = true
                  cs.keyNPCList[#cs.keyNPCList + 1] = nName
                end
              end
            end
          elseif entry.trigger_npc and entry.trigger_npc ~= "" then
            if not cs.keyNPCMap[entry.trigger_npc] then
              cs.keyNPCMap[entry.trigger_npc] = true
              cs.keyNPCList[#cs.keyNPCList + 1] = entry.trigger_npc
            end
          end
        end
      end
    end
  end

  local function sortTriggerable(a, b)
    if a.sortRank ~= b.sortRank then return a.sortRank < b.sortRank end
    local aHere = (playerCityKey and a.entry.city and CityNodes.resolve(a.entry.city) and CityNodes.resolve(a.entry.city).key == playerCityKey) and 1 or 0
    local bHere = (playerCityKey and b.entry.city and CityNodes.resolve(b.entry.city) and CityNodes.resolve(b.entry.city).key == playerCityKey) and 1 or 0
    if aHere ~= bHere then return aHere > bHere end
    if a.hasDeadline ~= b.hasDeadline then return a.hasDeadline end
    local ao = a.entry.sort_order or a.entry.quest_id or 999999
    local bo = b.entry.sort_order or b.entry.quest_id or 999999
    if ao ~= bo then return ao < bo end
    return tostring(a.entry.id) < tostring(b.entry.id)
  end

  table.sort(triggerableAll, sortTriggerable)
  table.sort(triggerableFiltered, sortTriggerable)

  local sortedCities = {}
  for _, cs in pairs(cityStats) do
    table.sort(cs.entries, function(a, b)
      local ra = a.sortRank or (a.status == "active_native" and 0 or 9)
      local rb = b.sortRank or (b.status == "active_native" and 0 or 9)
      if ra ~= rb then return ra < rb end
      if a.hasDeadline ~= b.hasDeadline then return a.hasDeadline end
      return tostring(a.entry.id) < tostring(b.entry.id)
    end)
    if cs.isTrackedTarget or cs.readyCount > 0 or cs.unmetCount > 0 or cs.activeCount > 0 then
      sortedCities[#sortedCities + 1] = cs
    end
  end

  table.sort(sortedCities, function(a, b)
    if a.isTrackedTarget ~= b.isTrackedTarget then return a.isTrackedTarget end
    if a.isPlayerHere ~= b.isPlayerHere then return a.isPlayerHere end
    if a.urgentCount ~= b.urgentCount then return a.urgentCount > b.urgentCount end
    if a.readyCount ~= b.readyCount then return a.readyCount > b.readyCount end
    local ta = a.readyCount + a.unmetCount + a.activeCount + a.prereqCount
    local tb = b.readyCount + b.unmetCount + b.activeCount + b.prereqCount
    if ta ~= tb then return ta > tb end
    return a.key < b.key
  end)

  local trackedEval = (trackedId ~= "") and byEntryId[trackedId] or nil
  if not trackedEval and trackedId ~= "" then
    local rawE = questDB.byId[trackedId]
    if rawE then
      trackedEval = Evaluator.evaluateEntry(rawE, mainProg, questDB)
    end
  end

  local res = {
    mainProg = mainProg,
    playerCityKey = playerCityKey,
    playerMapName = playerMapName,
    counts = counts,
    triggerableAll = triggerableAll,
    triggerableFiltered = triggerableFiltered,
    byEntryId = byEntryId,
    byQuestId = byQuestId,
    cityStats = cityStats,
    sortedCities = sortedCities,
    trackedEval = trackedEval,
  }

  Evaluator.cachedResult = res
  return res
end

local function shortChapterName(label)
  if not label or label == "" then return "" end
  if label:sub(1, 3) == "第" then
    local sepIdx = nil
    for _, sep in ipairs({ "·", "（", "(" }) do
      local idx = label:find(sep, 4, true)
      if idx and (not sepIdx or idx < sepIdx) then
        sepIdx = idx
      end
    end
    if sepIdx and sepIdx > 4 then
      return label:sub(1, sepIdx - 1)
    end
  end
  return Utils.stripParenthetical(label)
end

-- Build concise, uncluttered RichText blocks (used both in "可触发" detail cards and compact native RTXT_DESC)
function Evaluator.buildRichSections(entry, ev, questDB, compact)
  ev = ev or Evaluator.evaluateEntry(entry, Evaluator.detectMainProgress(questDB), questDB)

  -- 1. Metadata & Warnings (compact hierarchy: Chapter · Location · NPC)
  local headerParts = {}
  local metaPieces = {}
  local chStr = compact and shortChapterName(entry.chapter_label) or Utils.stripParenthetical(entry.chapter_label)
  if chStr ~= "" then metaPieces[#metaPieces + 1] = Utils.escapeRich(chStr) end

  local city = Utils.escapeRich(entry.city or "")
  local loc = Utils.escapeRich(entry.location or "")
  if loc ~= "" then
    if city ~= "" and not loc:find(city, 1, true) then
      metaPieces[#metaPieces + 1] = city .. "·" .. loc
    else
      metaPieces[#metaPieces + 1] = loc
    end
  elseif city ~= "" then
    metaPieces[#metaPieces + 1] = city
  end

  local npc = Utils.escapeRich(entry.trigger_npc or "")
  if npc ~= "" and not (loc ~= "" and loc:find(npc, 1, true)) then
    metaPieces[#metaPieces + 1] = npc
  end

  if (not compact) and (entry.kind == "dialogue" or entry.kind == "hidden" or entry.is_hidden) then
    metaPieces[#metaPieces + 1] = entry.is_memo and "常驻备忘" or "原生未收录剧情"
  end

  if #metaPieces > 0 then
    headerParts[#headerParts + 1] = Utils.rtY(table.concat(metaPieces, " · "))
  end

  local isFinishedOrDead = (ev.status == "done" or ev.status == "expired")
  if entry.deadline_text and entry.deadline_text ~= "" then
    local dlClean = Utils.escapeRich(entry.deadline_text)
    if dlClean ~= "" then
      local lbl = isFinishedOrDead and Utils.rtY("限时：") or Utils.rtR("限时：")
      headerParts[#headerParts + 1] = lbl .. dlClean
    end
  end

  if entry.unique_items_text and entry.unique_items_text ~= "" then
    local uClean = Utils.escapeRich(entry.unique_items_text)
    if uClean ~= "" then
      headerParts[#headerParts + 1] = Utils.rtY("唯一道具：") .. uClean
    end
  end

  if entry.mutex_text and entry.mutex_text ~= "" then
    local mClean = Utils.escapeRich(entry.mutex_text)
    if mClean ~= "" then
      headerParts[#headerParts + 1] = Utils.rtY("互斥分支：") .. mClean
    end
  end

  -- 2. Conditions (live checks + non-redundant prereq text)
  local condLines = {}
  if ev.reqLines and #ev.reqLines > 0 then
    for _, l in ipairs(ev.reqLines) do
      condLines[#condLines + 1] = l
    end
  end
  if entry.prereq_text and entry.prereq_text ~= "" then
    local pClean = Utils.escapeRich(entry.prereq_text)
    if pClean ~= "" and (not compact or #condLines == 0) then
      condLines[#condLines + 1] = ((#condLines > 0) and Utils.rtY("说明：") or "") .. pClean
    end
  end
  if entry.extra_cond_text and entry.extra_cond_text ~= "" then
    local exClean = Utils.escapeRich(entry.extra_cond_text)
    if exClean ~= "" then
      condLines[#condLines + 1] = exClean
    end
  end

  -- 3. Walkthrough & Key NPCs
  local stepLines = {}
  if entry.steps_guide and #entry.steps_guide > 0 then
    for idx, stLine in ipairs(entry.steps_guide) do
      local sc = Utils.escapeRich(stLine)
      if sc ~= "" then
        stepLines[#stepLines + 1] = string.format("<Y>%d.</> %s", idx, sc)
      end
    end
  elseif (not compact) and entry.summary and entry.summary ~= "" then
    stepLines[#stepLines + 1] = Utils.escapeRich(entry.summary)
  end

  if entry.key_npcs and #entry.key_npcs > 1 then
    local npcParts = {}
    for _, kn in ipairs(entry.key_npcs) do
      if type(kn) == "table" then
        local seg = Utils.escapeRich(kn.name or "")
        if kn.city and kn.city ~= "" then
          seg = seg .. "(" .. Utils.escapeRich(kn.city) .. ")"
        end
        if seg ~= "" then npcParts[#npcParts + 1] = seg end
      else
        local seg = Utils.escapeRich(tostring(kn))
        if seg ~= "" then npcParts[#npcParts + 1] = seg end
      end
    end
    if #npcParts > 0 then
      stepLines[#stepLines + 1] = Utils.rtY("关键NPC：") .. table.concat(npcParts, "、")
    end
  end

  -- 4. Rewards & Follow-ups
  local rewardLines = {}
  if entry.rewards_text and entry.rewards_text ~= "" then
    local rClean = Utils.escapeRich(entry.rewards_text)
    if rClean ~= "" then
      rewardLines[#rewardLines + 1] = Utils.rtY("奖励：") .. rClean
    end
  end
  if entry.followup_text and entry.followup_text ~= "" then
    local fClean = Utils.escapeRich(entry.followup_text)
    if fClean ~= "" then
      rewardLines[#rewardLines + 1] = Utils.rtY("后续：") .. fClean
    end
  end

  return {
    overviewBlock = table.concat(headerParts, "\n"),
    condBlock = table.concat(condLines, "\n"),
    stepBlock = table.concat(stepLines, "\n"),
    rewardBlock = table.concat(rewardLines, "\n"),
  }
end

return Evaluator

-- ============================================================================
-- 《逸剑风云决》全支线·限时隐藏剧情·互斥道具·世界地图NPC指引模组 (WanderingSwordQuestGuide)
-- Engine: UE 4.27 + UE4SS 4.0 (Single Game-Thread Loop Architecture)
-- ============================================================================

local source = debug.getinfo(1, "S").source:gsub("^@", ""):gsub("\\", "/")
local modDir = source:match("^(.*)/Scripts/main%.lua$")
if not modDir then
  print("[QuestGuide] ERROR: Could not resolve modDir from " .. tostring(source) .. "\n")
  return
end

-- Ensure module resolution inside our Scripts folder
local scriptsPattern = modDir .. "/Scripts/?.lua;"
if not package.path:find(scriptsPattern, 1, true) then
  package.path = scriptsPattern .. package.path
end

-- Clear cached sub-modules so UE4SS Ctrl+R hot-reload picks up all file edits cleanly
for _, m in ipairs({
  "utils", "config_state", "game_bridge", "state_evaluator",
  "gamepad", "ui_quest_panel", "ui_world_map",
  "data.city_nodes", "data.lookup_names", "data.quest_db",
}) do
  package.loaded[m] = nil
end

local Utils = require("utils")
local ConfigState = require("config_state")
local Bridge = require("game_bridge")
local Evaluator = require("state_evaluator")
local QuestDB = require("data.quest_db")
local QuestPanelUI = require("ui_quest_panel")
local WorldMapUI = require("ui_world_map")

-- Initialize persistent user configuration & Data folder
ConfigState.init(modDir)
QuestDB.loadAll()

-- Hot-reload instance fencing: retires any earlier LoopInGameThreadWithDelay loop on Ctrl+R
local INSTANCE_TOKEN = string.format("%x_%x", os.time(), math.random(100000, 999999))
local tokenPath = modDir .. "/Data/instance_token.txt"
Utils.writeFile(tokenPath, INSTANCE_TOKEN)

local isOwner = true
local nextTokenCheckAt = 0
local isMapLoading = false
local lastLevelAddr = 0

local function checkOwnership(nowClock)
  if not isOwner then return false end
  if nowClock >= nextTokenCheckAt then
    nextTokenCheckAt = nowClock + 0.75
    local cur = Utils.readFile(tokenPath)
    if cur and cur ~= "" and cur ~= INSTANCE_TOKEN then
      isOwner = false
      QuestPanelUI.retire()
      WorldMapUI.retire()
      Utils.log("Retired previous hot-reload instance " .. INSTANCE_TOKEN)
      return false
    end
  end
  return true
end

-- Map Transition Safety Hooks
if RegisterLoadMapPreHook and RegisterLoadMapPostHook then
  pcall(RegisterLoadMapPreHook, function()
    if not isOwner then return end
    isMapLoading = true
    lastLevelAddr = 0
    QuestPanelUI.reset()
    WorldMapUI.reset()
  end)
  pcall(RegisterLoadMapPostHook, function()
    if not isOwner then return end
    isMapLoading = false
  end)
end

-- Convenience Hotkeys (queued as plain flags & consumed on the single game-thread loop; avoids UE4SS 4.0 ExecuteInGameThread callback GC)
local pendingF6 = false
local pendingF7 = false
local pendingF8 = false

if RegisterKeyBind and Key then
  -- F6: Open/Switch Filter in Quest Panel ("全部可做" <-> "仅立即可接")
  pcall(RegisterKeyBind, Key.F6, function()
    if not isOwner or isMapLoading then return end
    pendingF6 = true
  end)

  -- F7: Toggle World Map City & NPC Markers
  pcall(RegisterKeyBind, Key.F7, function()
    if not isOwner or isMapLoading then return end
    pendingF7 = true
  end)

  -- F8: Mark/Unmark selected hidden dialogue as [已阅]
  pcall(RegisterKeyBind, Key.F8, function()
    if not isOwner or isMapLoading then return end
    pendingF8 = true
  end)
end

-- Single 20ms Game-Thread Loop (50 Hz - matches GamepadTweaks so 48ms View pulses & rapid gamepad edges are never missed)
local errBudget = 0
LoopInGameThreadWithDelay(20, function()
  local nowClock = os.clock()
  if not checkOwnership(nowClock) then return end
  if isMapLoading then
    pendingF6, pendingF7, pendingF8 = false, false, false
    return
  end

  local pc, _, _, level = Bridge.getWorldAndPlayer()
  if not pc or not level then
    pendingF6, pendingF7, pendingF8 = false, false, false
    if lastLevelAddr ~= 0 then
      lastLevelAddr = 0
      QuestPanelUI.reset()
      WorldMapUI.reset()
    end
    return
  end

  local lvAddr = level:GetAddress()
  if lastLevelAddr ~= 0 and lastLevelAddr ~= lvAddr then
    QuestPanelUI.reset()
    WorldMapUI.reset()
  end
  lastLevelAddr = lvAddr

  if pendingF6 then
    pendingF6 = false
    pcall(QuestPanelUI.onHotkeyFilter, QuestDB)
  end
  if pendingF7 then
    pendingF7 = false
    pcall(WorldMapUI.onHotkeyToggle, QuestDB)
  end
  if pendingF8 then
    pendingF8 = false
    pcall(QuestPanelUI.onHotkeyMarkRead, QuestDB)
  end

  local ok1, err1 = pcall(QuestPanelUI.tick, QuestDB)
  if not ok1 and errBudget < 8 then
    errBudget = errBudget + 1
    Utils.log("QuestPanelUI.tick error: " .. tostring(err1))
  end

  local ok2, err2 = pcall(WorldMapUI.tick, QuestDB)
  if not ok2 and errBudget < 8 then
    errBudget = errBudget + 1
    Utils.log("WorldMapUI.tick error: " .. tostring(err2))
  end
end)

Utils.log(string.format("v1.1.0 initialized (token=%s, entries=%d)", INSTANCE_TOKEN, #QuestDB.allEntries))

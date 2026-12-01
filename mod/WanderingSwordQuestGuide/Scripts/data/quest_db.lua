-- Master Quest & Hidden Dialogue Database Loader
-- Loads modular per-chapter files (ch1..ch7 + unlisted_events) and builds fast O(1) lookup indices

local Utils = require("utils")

local QuestDB = {
  allEntries = {},
  byId = {},
  byQuestId = {},
  byTitle = {},
  titleByQuestId = {},
}

local CHAPTER_MODULES = {
  "data.ch1_debut",
  "data.ch2_novice",
  "data.ch3_senior",
  "data.ch4_elite",
  "data.ch5_master",
  "data.ch6_nanjiang_final",
  "data.ch7_dlc_endgame",
  "data.unlisted_events",
}

function QuestDB.loadAll()
  QuestDB.allEntries = {}
  QuestDB.byId = {}
  QuestDB.byQuestId = {}
  QuestDB.byTitle = {}
  QuestDB.titleByQuestId = {}

  local loadedModules = 0
  for _, modName in ipairs(CHAPTER_MODULES) do
    package.loaded[modName] = nil
    local ok, list = pcall(require, modName)
    if ok and type(list) == "table" then
      loadedModules = loadedModules + 1
      for _, entry in ipairs(list) do
        if type(entry) == "table" and entry.id and not QuestDB.byId[entry.id] then
          QuestDB.allEntries[#QuestDB.allEntries + 1] = entry
          QuestDB.byId[entry.id] = entry
          local qid = tonumber(entry.quest_id)
          if qid and qid > 0 then
            if not QuestDB.byQuestId[qid] or not entry.is_branch_sub then
              QuestDB.byQuestId[qid] = entry
            end
            if entry.title and entry.title ~= "" and not QuestDB.titleByQuestId[qid] then
              QuestDB.titleByQuestId[qid] = entry.title
            end
          end
          if entry.title and entry.title ~= "" and not QuestDB.byTitle[entry.title] then
            QuestDB.byTitle[entry.title] = entry
          end
        end
      end
    elseif not ok then
      -- Only log if it's an actual syntax/runtime error rather than an uncreated module
      local errStr = tostring(list)
      if not errStr:find("module '" .. modName .. "' not found", 1, true) then
        Utils.log("Error loading " .. modName .. ": " .. errStr)
      end
    end
  end

  Utils.log(string.format("QuestDB loaded %d guide entries from %d chapter modules", #QuestDB.allEntries, loadedModules))
  return QuestDB
end

return QuestDB

-- Persistent user configuration & per-event manual read state

local Utils = require("utils")

local ConfigState = {
  dataDir = "",
  stateFile = "",
  state = {
    filter_mode = "all",          -- "all" (全部可做) | "ready" (仅立即可接)
    hide_read = true,             -- hide manually marked [已阅] unlisted events from 可触发
    tracked_id = "",              -- guide entry ID tracked on World Map
    map_markers_on = true,        -- show city badges & NPC highlights on World Map
    map_filter_mode = "all",      -- "all" (全城可做概览) | "tracked" (仅追踪目标)
    selected_city_key = "",       -- inspected city key on World Map
    read_marks = {},              -- { [entry_id] = true }
  },
  revision = 1,
}

function ConfigState.init(modDir)
  ConfigState.dataDir = modDir .. "/Data/"
  ConfigState.stateFile = ConfigState.dataDir .. "user_state.lua"
  local loaded = Utils.loadLuaTable(ConfigState.stateFile)
  if type(loaded) == "table" then
    for k, v in pairs(loaded) do
      if ConfigState.state[k] ~= nil then
        if type(ConfigState.state[k]) == "table" and type(v) == "table" then
          ConfigState.state[k] = v
        elseif type(ConfigState.state[k]) == type(v) then
          ConfigState.state[k] = v
        end
      end
    end
  end
  ConfigState.revision = ConfigState.revision + 1
end

function ConfigState.save()
  ConfigState.revision = ConfigState.revision + 1
  if ConfigState.stateFile ~= "" then
    Utils.saveLuaTable(ConfigState.stateFile, ConfigState.state)
  end
end

function ConfigState.toggleFilterMode()
  if ConfigState.state.filter_mode == "all" then
    ConfigState.state.filter_mode = "ready"
  else
    ConfigState.state.filter_mode = "all"
  end
  ConfigState.save()
  return ConfigState.state.filter_mode
end

function ConfigState.toggleHideRead()
  ConfigState.state.hide_read = not ConfigState.state.hide_read
  ConfigState.save()
  return ConfigState.state.hide_read
end

function ConfigState.setTracked(entryId)
  entryId = tostring(entryId or "")
  if ConfigState.state.tracked_id == entryId then
    ConfigState.state.tracked_id = ""
  else
    ConfigState.state.tracked_id = entryId
  end
  ConfigState.save()
  return ConfigState.state.tracked_id
end

function ConfigState.isTracked(entryId)
  return entryId ~= nil and entryId ~= "" and ConfigState.state.tracked_id == tostring(entryId)
end

function ConfigState.isRead(entryId)
  return ConfigState.state.read_marks[tostring(entryId or "")] == true
end

function ConfigState.toggleRead(entryId)
  local k = tostring(entryId or "")
  if k == "" then return false end
  if ConfigState.state.read_marks[k] then
    ConfigState.state.read_marks[k] = nil
  else
    ConfigState.state.read_marks[k] = true
  end
  ConfigState.save()
  return ConfigState.state.read_marks[k] == true
end

function ConfigState.toggleMapMarkers()
  ConfigState.state.map_markers_on = not ConfigState.state.map_markers_on
  ConfigState.save()
  return ConfigState.state.map_markers_on
end

function ConfigState.toggleMapFilterMode()
  if ConfigState.state.map_filter_mode == "all" then
    ConfigState.state.map_filter_mode = "tracked"
  else
    ConfigState.state.map_filter_mode = "all"
  end
  ConfigState.save()
  return ConfigState.state.map_filter_mode
end

function ConfigState.setSelectedCity(cityKey)
  cityKey = tostring(cityKey or "")
  if ConfigState.state.selected_city_key ~= cityKey then
    ConfigState.state.selected_city_key = cityKey
    ConfigState.revision = ConfigState.revision + 1
  end
end

return ConfigState

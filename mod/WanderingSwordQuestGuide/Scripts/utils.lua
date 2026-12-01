-- Core utilities, UE4SS 4.0 safe object checks, RichText helpers, and UMG widget factory

local Utils = {}

Utils.MOD_TAG = "[QuestGuide]"

function Utils.log(msg)
  print(string.format("%s %s\n", Utils.MOD_TAG, tostring(msg)))
end

function Utils.live(obj)
  if not obj then return false end
  local okValid, isValid = pcall(function() return obj:IsValid() end)
  if not okValid or not isValid then return false end
  local okName, name = pcall(function() return obj:GetFName():ToString() end)
  if not okName or type(name) ~= "string" then return false end
  if name:find("^Default__") then return false end
  return true
end

local uwClass = nil
function Utils.getUserWidgetClass()
  if not Utils.live(uwClass) then
    uwClass = StaticFindObject("/Script/UMG.UserWidget")
  end
  return uwClass
end

-- Safely checks whether a UWidget and its entire parent chain up to Viewport are visible
-- Mirrors the exact proven traversal for JH NeoUI UserWidget trees
function Utils.shownChain(widget, memo, depth)
  depth = depth or 0
  if not widget or depth > 40 then return false end
  if not Utils.live(widget) then return false end
  local addr = widget:GetAddress()
  memo = memo or {}
  if memo[addr] ~= nil then return memo[addr] end
  memo[addr] = false

  local res = false
  local visOk, isVis = pcall(function() return widget:IsVisible() end)
  if visOk and isVis then
    local p = nil
    pcall(function() p = widget:GetParent() end)
    if p and p:IsValid() then
      res = Utils.shownChain(p, memo, depth + 1)
    else
      local ucls = Utils.getUserWidgetClass()
      local wt = nil
      pcall(function() wt = widget:GetOuter() end)
      local owner = nil
      if wt and wt:IsValid() then
        pcall(function() owner = wt:GetOuter() end)
      end
      local isOwnerUW = false
      if owner and owner:IsValid() and owner:GetAddress() ~= addr and ucls and ucls:IsValid() then
        pcall(function() isOwnerUW = owner:IsA(ucls) end)
      end
      if isOwnerUW then
        res = Utils.shownChain(owner, memo, depth + 1)
      elseif ucls and ucls:IsValid() then
        local okUW, isUW = pcall(function() return widget:IsA(ucls) end)
        if okUW and isUW then
          local vpOk, inVp = pcall(function() return widget:IsInViewport() end)
          res = (vpOk and inVp == true)
        end
      end
    end
  end

  memo[addr] = res
  return res
end

-- Recursively search a widget hierarchy by exact UObject FName (finds non-bIsVariable UMG widgets like CANVAS_Left / CANVAS_RIGHT / CT_UI!)
local function walkWidgetTreeForName(node, targetName, depth, visited)
  if not node or depth > 24 then return nil end
  if not Utils.live(node) then return nil end
  local addr = node:GetAddress()
  if visited[addr] then return nil end
  visited[addr] = true

  local okNm, nm = pcall(function() return node:GetFName():ToString() end)
  if okNm and nm == targetName then
    return node
  end

  local cnt = 0
  pcall(function() cnt = node:GetChildrenCount() or 0 end)
  for i = 0, cnt - 1 do
    local child = nil
    pcall(function() child = node:GetChildAt(i) end)
    if child then
      local hit = walkWidgetTreeForName(child, targetName, depth + 1, visited)
      if hit then return hit end
    end
  end

  local content = nil
  pcall(function() content = node:GetContent() end)
  if content then
    local hit = walkWidgetTreeForName(content, targetName, depth + 1, visited)
    if hit then return hit end
  end

  return nil
end

function Utils.findWidgetByName(userWidget, targetName)
  if not Utils.live(userWidget) or not targetName or targetName == "" then return nil end

  -- 1. Direct UProperty / BindWidget lookup
  local direct = nil
  pcall(function() direct = userWidget[targetName] end)
  if Utils.live(direct) then return direct end

  -- 2. UWidgetTree:FindWidget(FName) lookup
  local wt = nil
  pcall(function() wt = userWidget.WidgetTree end)
  if wt and wt:IsValid() then
    local found = nil
    if FName then
      pcall(function() found = wt:FindWidget(FName(targetName)) end)
    end
    if Utils.live(found) then return found end

    -- 3. Recursive RootWidget walk
    local root = nil
    pcall(function() root = wt.RootWidget end)
    if Utils.live(root) then
      local hit = walkWidgetTreeForName(root, targetName, 0, {})
      if Utils.live(hit) then return hit end
    end
  end

  return nil
end

-- UMG ESlateVisibility constants (UE 4.27)
Utils.VIS_VISIBLE = 0
Utils.VIS_COLLAPSED = 1
Utils.VIS_HIDDEN = 2
Utils.VIS_HIT_INVISIBLE = 3
Utils.VIS_SELF_HIT_INVISIBLE = 4

-- Cached UClasses, UTextures, and RichTextStyle DataTables
local classCache = {}
local assetCache = {}

function Utils.findClass(classPath)
  local c = classCache[classPath]
  if c and c:IsValid() then return c end
  c = StaticFindObject(classPath)
  if (not c or not c:IsValid()) and LoadAsset then
    pcall(LoadAsset, classPath)
    c = StaticFindObject(classPath)
  end
  if c and c:IsValid() then
    classCache[classPath] = c
    return c
  end
  return nil
end

function Utils.clearAssetCache()
  assetCache = {}
end

function Utils.findAsset(assetPath)
  local a = assetCache[assetPath]
  if a and a:IsValid() then return a end
  a = StaticFindObject(assetPath)
  if (not a or not a:IsValid()) and LoadAsset then
    local ok, loaded = pcall(LoadAsset, assetPath)
    if ok and loaded and loaded:IsValid() then
      a = loaded
    else
      a = StaticFindObject(assetPath)
    end
  end
  if a and a:IsValid() then
    assetCache[assetPath] = a
    return a
  end
  return nil
end

-- Construct a pure /Script/UMG.* widget owned by ownerView.WidgetTree
function Utils.constructWidget(ownerView, classPath, customName)
  if not Utils.live(ownerView) then return nil end
  local cls = Utils.findClass(classPath)
  if not cls then
    Utils.log("constructWidget: missing class " .. tostring(classPath))
    return nil
  end
  local outer = ownerView
  pcall(function()
    if ownerView.WidgetTree and ownerView.WidgetTree:IsValid() then
      outer = ownerView.WidgetTree
    end
  end)
  local nameArg = 0
  if customName and FName then
    pcall(function() nameArg = FName(customName) end)
  end
  local ok, obj = pcall(function()
    return StaticConstructObject(cls, outer, nameArg, 0, 0, false, false, nil, nil, nil)
  end)
  if (not ok or not obj or not obj:IsValid()) and nameArg ~= 0 then
    ok, obj = pcall(function()
      return StaticConstructObject(cls, outer, 0, 0, 0, false, false, nil, nil, nil)
    end)
  end
  if ok and obj and obj:IsValid() then
    return obj
  end
  Utils.log("constructWidget failed for " .. tostring(classPath) .. ": " .. tostring(obj))
  return nil
end

function Utils.isNamedModWidget(widget)
  if not Utils.live(widget) then return false end
  local ok, nm = pcall(function() return widget:GetFName():ToString() end)
  return ok and type(nm) == "string" and nm:find("^WSQG_") ~= nil
end

-- Create a RichTextBlock pre-configured with native Chinese Wuxia RichTextStyle DataTable
function Utils.createRichText(ownerView, styleName, wrapWidth, hitInvisible, minDesiredWidth, justify)
  local rtxt = Utils.constructWidget(ownerView, "/Script/UMG.RichTextBlock")
  if not rtxt then return nil end
  local stylePath = string.format("/Game/JH/Tables/%s.%s", styleName or "RichTextStyle-16", styleName or "RichTextStyle-16")
  local styleDT = Utils.findAsset(stylePath)
  if styleDT then
    pcall(function() rtxt:SetTextStyleSet(styleDT) end)
  end
  if wrapWidth and wrapWidth > 0 then
    pcall(function()
      -- Set WrapTextAt before SetAutoWrapText(true) and support MinDesiredWidth so
      -- Slate/Overlay containers allocate full box width instead of collapsing to a few chars.
      rtxt.WrapTextAt = wrapWidth
      rtxt:SetAutoWrapText(true)
    end)
  elseif wrapWidth == 0 or wrapWidth == false then
    pcall(function()
      rtxt.WrapTextAt = 0
      rtxt:SetAutoWrapText(false)
    end)
  end
  if minDesiredWidth and minDesiredWidth > 0 then
    pcall(function() rtxt.MinDesiredWidth = minDesiredWidth end)
    pcall(function() rtxt:SetMinDesiredWidth(minDesiredWidth) end)
  end
  if justify ~= nil then
    pcall(function() rtxt.Justification = justify end)
    pcall(function() rtxt:SetJustification(justify) end)
  end
  local vis = (hitInvisible == false) and Utils.VIS_SELF_HIT_INVISIBLE or Utils.VIS_HIT_INVISIBLE
  pcall(function() rtxt:SetVisibility(vis) end)
  return rtxt
end

function Utils.clipBounds(widget)
  if not widget or not widget:IsValid() then return end
  pcall(function() widget:SetClipping(1) end)
  pcall(function() widget.Clipping = 1 end)
end

local lastTextByAddr = {}

function Utils.clearTextCache()
  lastTextByAddr = {}
end

function Utils.setRichText(widget, text)
  if not widget or not widget:IsValid() then return end
  local s = tostring(text or "")
  local addr = 0
  pcall(function() addr = widget:GetAddress() end)
  if addr ~= 0 and lastTextByAddr[addr] == s then return end
  local ok = pcall(function()
    widget:SetText(FText(s))
  end)
  if ok and addr ~= 0 then
    lastTextByAddr[addr] = s
  end
end

-- RichText formatting helpers (supported in all RichTextStyle-* tables: R, G, B, Y, DY, P, A)
function Utils.rtR(s) return "<R>" .. tostring(s) .. "</>" end
function Utils.rtG(s) return "<G>" .. tostring(s) .. "</>" end
function Utils.rtB(s) return "<B>" .. tostring(s) .. "</>" end
function Utils.rtY(s) return "<Y>" .. tostring(s) .. "</>" end
function Utils.rtDY(s) return "<DY>" .. tostring(s) .. "</>" end
function Utils.rtP(s) return "<P>" .. tostring(s) .. "</>" end
function Utils.rtA(s) return "<A>" .. tostring(s) .. "</>" end

local TRAILING_CJK_PUNCT = { "，", "。", "、", "：", "；", "！", "？", "）", "》" }
local LEADING_CJK_PUNCT  = { "（", "《" }

-- UTF-8 safe removal of parenthetical remarks like "（...）" and "(...)" without Lua byte-class corruption
function Utils.stripParenthetical(s)
  if not s or s == "" then return "" end
  local out = tostring(s)
  out = out:gsub("（.-）", "")
  out = out:gsub("%b()", "")
  out = out:gsub("%s+$", "")
  return out
end

-- Strip internal numeric quest/NPC codes (e.g. [16107], #14051) and redundant warning punctuation for clean player display
function Utils.stripCodes(s)
  if not s then return "" end
  local clean = tostring(s)
  clean = clean:gsub("Q?#%d+", "")
  clean = clean:gsub("%[%s*%d[%d%s/,~%-]*%]", "")
  clean = clean:gsub("[ \t]+", " ")
  for _, p in ipairs(TRAILING_CJK_PUNCT) do
    clean = clean:gsub(" +" .. p, p)
  end
  for _, p in ipairs(LEADING_CJK_PUNCT) do
    clean = clean:gsub(p .. " +", p)
  end
  clean = clean:gsub("【(.-)】(%s*)", function(inner, ws)
    if inner:find("限时", 1, true) or inner:find("互斥", 1, true) or inner:find("前置", 1, true) then
      return ""
    end
    return "【" .. inner .. "】" .. ws
  end)
  clean = clean:gsub("^%s+", ""):gsub("%s+$", "")
  return clean
end

-- Escape '<' and '>' inside dynamic text so UMG RichTextBlock never misparses tags
function Utils.escapeRich(s)
  if not s then return "" end
  return (Utils.stripCodes(s):gsub("<", "＜"):gsub(">", "＞"))
end

-- Clean quest/event display titles: strip internal IDs, promotional prefixes like 【隐藏绝学！】 and redundant leading city name
function Utils.cleanTitle(title, city)
  local clean = Utils.stripCodes(title or "")
  -- Strip leading editorial tags like 【隐藏绝学！】 / 【隐藏夜话】 / 【防坑备忘】
  for _ = 1, 2 do
    local stripped = clean:gsub("^【.-】%s*", "", 1)
    if stripped == "" or stripped == clean then break end
    clean = stripped
  end
  -- Strip redundant leading city name if city is already displayed as 【city】 prefix
  if city and city ~= "" then
    local escaped = city:gsub("[%(%)%.%%%+%-%*%?%[%]%^%$]", "%%%1")
    local tail = clean:match("^" .. escaped .. "(.*)$")
    if tail and tail ~= "" then
      while true do
        local nextTail = tail:gsub("^%s+", ""):gsub("^·", ""):gsub("^：", ""):gsub("^:", ""):gsub("^%-", "")
        if nextTail == tail then break end
        tail = nextTail
      end
      if tail ~= "" then clean = tail end
    end
  end
  return clean
end

function Utils.utf8Len(s)
  if not s then return 0 end
  s = tostring(s)
  local count = 0
  local bytePos = 1
  local len = #s
  while bytePos <= len do
    count = count + 1
    local c = s:byte(bytePos)
    if c < 0x80 then bytePos = bytePos + 1
    elseif c < 0xE0 then bytePos = bytePos + 2
    elseif c < 0xF0 then bytePos = bytePos + 3
    else bytePos = bytePos + 4 end
  end
  return count
end

-- UTF-8 safe truncation by character count
function Utils.utf8Trunc(s, maxChars)
  if not s then return "" end
  s = tostring(s)
  local count = 0
  local bytePos = 1
  local len = #s
  while bytePos <= len do
    count = count + 1
    if count > maxChars then
      return s:sub(1, bytePos - 1) .. "…"
    end
    local c = s:byte(bytePos)
    if c < 0x80 then bytePos = bytePos + 1
    elseif c < 0xE0 then bytePos = bytePos + 2
    elseif c < 0xF0 then bytePos = bytePos + 3
    else bytePos = bytePos + 4 end
  end
  return s
end

-- Simple button click detector for game-thread polling (immune to UE4SS multicast delegate issues)
function Utils.pollButtonClick(btn, stateTable, key)
  if not btn or not btn:IsValid() then
    stateTable[key] = false
    return false
  end
  local visOk, vis = pcall(function() return btn:IsVisible() end)
  if not visOk or not vis then
    stateTable[key] = false
    return false
  end
  local pOk, pressed = pcall(function() return btn:IsPressed() end)
  pressed = pOk and pressed == true
  local wasPressed = stateTable[key] == true
  stateTable[key] = pressed
  if wasPressed and not pressed then
    local hOk, hovered = pcall(function() return btn:IsHovered() end)
    if hOk and hovered then
      return true
    end
  end
  return false
end

-- File IO helpers
function Utils.readFile(path)
  local f = io.open(path, "r")
  if not f then return nil end
  local content = f:read("*a")
  f:close()
  return content
end

function Utils.writeFile(path, content)
  local f = io.open(path, "w")
  if not f then return false end
  local ok = f:write(content)
  f:close()
  return ok ~= nil
end

local function serializeVal(v, indent)
  local t = type(v)
  if t == "number" or t == "boolean" then
    return tostring(v)
  elseif t == "string" then
    return string.format("%q", v)
  elseif t == "table" then
    local nextIndent = indent .. "  "
    local parts = { "{\n" }
    local keys = {}
    for k in pairs(v) do keys[#keys + 1] = k end
    table.sort(keys, function(a, b) return tostring(a) < tostring(b) end)
    for _, k in ipairs(keys) do
      local kStr = (type(k) == "number") and ("[" .. k .. "]") or ("[" .. string.format("%q", tostring(k)) .. "]")
      parts[#parts + 1] = nextIndent .. kStr .. " = " .. serializeVal(v[k], nextIndent) .. ",\n"
    end
    parts[#parts + 1] = indent .. "}"
    return table.concat(parts)
  end
  return "nil"
end

function Utils.saveLuaTable(path, tbl)
  return Utils.writeFile(path, "return " .. serializeVal(tbl, "") .. "\n")
end

function Utils.loadLuaTable(path)
  local content = Utils.readFile(path)
  if not content or content == "" then return nil end
  local fn = load(content, "user_state", "t", {})
  if not fn then return nil end
  local ok, res = pcall(fn)
  if ok and type(res) == "table" then return res end
  return nil
end

return Utils

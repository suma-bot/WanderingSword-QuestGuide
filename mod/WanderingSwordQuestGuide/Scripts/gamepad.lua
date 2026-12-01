-- Native Gamepad Adapter for WanderingSwordQuestGuide
-- Reads JH NeoUISubsystem.InputManager.KeyDownStatus (ENeoUIGamepadButtonType) + PlayerController analog sticks
-- Zero keyboard events injected -> preserves native controller mode & focus frames without mouse cursor flash

local Utils = require("utils")

local Gamepad = {
  KEY = {
    LEFT  = 1,  -- DPad_Left
    UP    = 2,  -- DPad_Top
    RIGHT = 3,  -- DPad_Right
    DOWN  = 4,  -- DPad_Bottom
    X     = 5,  -- Face_X
    Y     = 6,  -- Face_Y
    B     = 7,  -- Face_B
    A     = 8,  -- Face_A
    LB    = 9,  -- LeftShoulder
    RB    = 10, -- RightShoulder
    LT    = 11, -- LeftTrigger
    RT    = 12, -- RightTrigger
    LS    = 13, -- LeftThumbstickClick
    RS    = 14, -- RightThumbstickClick
    MENU  = 15, -- Gamepad_Special_Right (Start / Options)
    VIEW  = 16, -- Gamepad_Special_Left  (View / Back / Touchpad)
  },
  _im = nil,
  _channels = {},
  _activeCh = "default",
}

local REPEAT_INITIAL_DELAY = 0.32
local REPEAT_INTERVAL      = 0.095
local STICK_THRESHOLD      = 0.55

local function getChan(name)
  local key = name or "default"
  local ch = Gamepad._channels[key]
  if not ch then
    ch = {
      held = {},
      pressAt = {},
      repeatAt = {},
      justPressed = {},
      repeated = {},
      rightX = 0,
      rightY = 0,
    }
    Gamepad._channels[key] = ch
  end
  return ch
end

local function findInputManager()
  if Gamepad._im and Gamepad._im:IsValid() then return Gamepad._im end
  Gamepad._im = nil
  for _, sub in ipairs(FindAllOf("NeoUISubsystem") or {}) do
    if sub and sub:IsValid() then
      local ok, im = pcall(function() return sub.InputManager end)
      if ok and im and im:IsValid() then
        Gamepad._im = im
        return im
      end
    end
  end
  return nil
end

function Gamepad.isGamepadMode(view)
  local im = findInputManager()
  if im then
    local ok, isPad = pcall(function() return im:IsGamepadMode() end)
    if ok and isPad == true then return true end
    if im.KeyDownStatus then
      local anyDown = false
      pcall(function()
        im.KeyDownStatus:ForEach(function(k, v)
          if v:get() == true then anyDown = true end
        end)
      end)
      if anyDown then return true end
    end
  end
  if Utils.live(view) then
    local ok, isPad = pcall(function() return view:BP_IsGamepadMode() end)
    if ok and isPad == true then return true end
  end
  return false
end

function Gamepad.reset(channelName)
  if channelName then
    Gamepad._channels[channelName] = nil
  else
    Gamepad._channels = {}
  end
end

local cachedPC = nil
local cachedFKeys = nil
local cachedWBL = nil
local cachedKIL = nil
local stickOutLX, stickOutLY = {}, {}
local stickOutRX, stickOutRY = {}, {}
local hookAnalog = {}
local analogHooked = false

function Gamepad.clearCache()
  cachedPC = nil
  cachedWBL = nil
  cachedKIL = nil
  hookAnalog = {}
end

local function ensureAnalogHook()
  if analogHooked then return end
  analogHooked = true
  if not RegisterHook then return end
  pcall(RegisterHook, "/Script/UMG.UserWidget:OnAnalogValueChanged", function(_, _, analogParam)
    if not analogParam then return end
    pcall(function()
      local ev = (analogParam.get and analogParam:get()) or analogParam
      if not ev then return end
      if not (cachedWBL and cachedWBL:IsValid()) then
        cachedWBL = StaticFindObject and StaticFindObject("/Script/UMG.Default__WidgetBlueprintLibrary") or nil
      end
      if not (cachedKIL and cachedKIL:IsValid()) then
        cachedKIL = StaticFindObject and StaticFindObject("/Script/Engine.Default__KismetInputLibrary") or nil
      end
      local kname, val = nil, nil
      if cachedWBL and cachedWBL:IsValid() and cachedKIL and cachedKIL:IsValid() then
        local keyEvt = cachedWBL:GetKeyEventFromAnalogInputEvent(ev)
        local fkey = keyEvt and cachedKIL:GetKey(keyEvt) or nil
        if fkey and fkey.KeyName and fkey.KeyName.ToString then
          kname = fkey.KeyName:ToString()
        end
        val = cachedKIL:GetAnalogValue(ev)
      end
      if type(val) == "number" and (kname == "Gamepad_LeftX" or kname == "Gamepad_LeftY" or kname == "Gamepad_RightX" or kname == "Gamepad_RightY") then
        hookAnalog[kname] = (math.abs(val) < 0.08) and 0 or val
      end
    end)
  end)
end

local function findLivePlayerController()
  if Utils.live(cachedPC) then return cachedPC end
  cachedPC = nil

  local eOk, engines = pcall(FindAllOf, "Engine")
  if eOk and engines then
    for _, eng in ipairs(engines) do
      if Utils.live(eng) then
        local found = nil
        pcall(function()
          local vp = eng.GameViewport
          if Utils.live(vp) then
            local gi = vp.GameInstance
            if Utils.live(gi) and gi.LocalPlayers then
              local lp = gi.LocalPlayers[1]
              if Utils.live(lp) and Utils.live(lp.PlayerController) then
                found = lp.PlayerController
              end
            end
          end
        end)
        if Utils.live(found) then
          cachedPC = found
          return cachedPC
        end
      end
    end
  end

  local pOk, pcs = pcall(FindAllOf, "PlayerController")
  if pOk and pcs then
    for _, c in ipairs(pcs) do
      if Utils.live(c) then
        local isLocal = true
        local okLP, lvLP = pcall(function() return c:IsLocalPlayerController() end)
        if okLP then
          isLocal = (lvLP == true)
        else
          local okLC, lvLC = pcall(function() return c:IsLocalController() end)
          if okLC then isLocal = (lvLC == true) end
        end
        if isLocal then
          cachedPC = c
          return cachedPC
        end
      end
    end
  end
  return nil
end

local function readStickPair(pc, stickIdx, outX, outY)
  local sx, sy = 0, 0
  if not pc then return false, sx, sy end
  -- UE4SS 4.0 requires Lua {} tables for float& Out params (populated as outX.StickX / outY.StickY);
  -- also accept positional [1] / direct return values for test harnesses. Reuse out tables to avoid 100Hz GC churn.
  outX.StickX = nil; outX[1] = nil
  outY.StickY = nil; outY[1] = nil
  local ok, a, b = pcall(function()
    if not pc.GetInputAnalogStickState then return nil, nil end
    return pc:GetInputAnalogStickState(stickIdx, outX, outY)
  end)
  if ok and (outX.StickX ~= nil or outX[1] ~= nil or type(a) == "number" or outY.StickY ~= nil or outY[1] ~= nil or type(b) == "number") then
    if type(outX.StickX) == "number" then sx = outX.StickX
    elseif type(outX[1]) == "number" then sx = outX[1]
    elseif type(a) == "number" then sx = a end

    if type(outY.StickY) == "number" then sy = outY.StickY
    elseif type(outY[1]) == "number" then sy = outY[1]
    elseif type(b) == "number" then sy = b end
    return true, sx, sy
  end
  return false, sx, sy
end

local function getAnalogFKeys()
  if cachedFKeys then return cachedFKeys end
  if FName == nil then return nil end
  local t = {}
  local ok = pcall(function()
    t.LX = { KeyName = FName("Gamepad_LeftX") }
    t.LY = { KeyName = FName("Gamepad_LeftY") }
    t.RX = { KeyName = FName("Gamepad_RightX") }
    t.RY = { KeyName = FName("Gamepad_RightY") }
  end)
  if ok then
    cachedFKeys = t
    return cachedFKeys
  end
  return nil
end

local function readPlayerControllerSticks()
  local lx, ly, rx, ry = 0, 0, 0, 0
  local pc = findLivePlayerController()
  if not Utils.live(pc) then return lx, ly, rx, ry end

  local okL, lvx, lvy = readStickPair(pc, 0, stickOutLX, stickOutLY) -- 0 = CAS_LeftStick
  local okR, rvx, rvy = readStickPair(pc, 1, stickOutRX, stickOutRY) -- 1 = CAS_RightStick
  lx, ly = lvx, lvy
  rx, ry = rvx, rvy

  -- Fall back to GetInputAnalogKeyState when GetInputAnalogStickState failed or returned 0,0,
  -- and prefer any live Slate UserWidget:OnAnalogValueChanged value when UI focus consumes PlayerInput.
  if (not okL or not okR) then
    local ks = getAnalogFKeys()
    if ks then
      local function keyVal(fkey)
        local ok, v = pcall(function()
          if not pc.GetInputAnalogKeyState then return 0 end
          return pc:GetInputAnalogKeyState(fkey)
        end)
        return (ok and type(v) == "number") and v or 0
      end
      if not okL then lx, ly = keyVal(ks.LX), keyVal(ks.LY) end
      if not okR then rx, ry = keyVal(ks.RX), keyVal(ks.RY) end
    end
  end
  local hlx = hookAnalog["Gamepad_LeftX"] or 0
  local hly = hookAnalog["Gamepad_LeftY"] or 0
  local hrx = hookAnalog["Gamepad_RightX"] or 0
  local hry = hookAnalog["Gamepad_RightY"] or 0
  if math.abs(hlx) > math.abs(lx) then lx = hlx end
  if math.abs(hly) > math.abs(ly) then ly = hly end
  if math.abs(hrx) > math.abs(rx) then rx = hrx end
  if math.abs(hry) > math.abs(ry) then ry = hry end
  return lx, ly, rx, ry
end

-- Sample gamepad state once per tick; opts.channel isolates views, opts.noLeftStickNav frees Left Stick for map/detail scroll
function Gamepad.poll(nowClock, activeView, opts)
  ensureAnalogHook()
  nowClock = nowClock or os.clock()
  local chName = (opts and opts.channel) or "default"
  Gamepad._activeCh = chName
  local ch = getChan(chName)

  if not Gamepad.isGamepadMode(activeView) then
    Gamepad.reset(chName)
    hookAnalog = {}
    return false
  end

  local rawDown = {}
  local im = findInputManager()
  if im and im.KeyDownStatus then
    pcall(function()
      im.KeyDownStatus:ForEach(function(k, v)
        local key = k:get()
        local val = v:get()
        if type(key) == "number" and val == true then
          rawDown[key] = true
        end
      end)
    end)
  end

  -- Map Left Analog Stick onto directional navigation unless suppressed (e.g. World Map panning)
  local lx, ly, rx, ry = readPlayerControllerSticks()
  if not (opts and opts.noLeftStickNav) then
    if not rawDown[Gamepad.KEY.LEFT]  and lx <= -STICK_THRESHOLD then rawDown[Gamepad.KEY.LEFT]  = true end
    if not rawDown[Gamepad.KEY.RIGHT] and lx >=  STICK_THRESHOLD then rawDown[Gamepad.KEY.RIGHT] = true end
    if not rawDown[Gamepad.KEY.UP]    and ly >=  STICK_THRESHOLD then rawDown[Gamepad.KEY.UP]    = true end
    if not rawDown[Gamepad.KEY.DOWN]  and ly <= -STICK_THRESHOLD then rawDown[Gamepad.KEY.DOWN]  = true end
  end
  ch.leftX = lx
  ch.leftY = ly
  ch.rightX = rx
  ch.rightY = ry

  local justPressed = {}
  local repeated = {}
  for code = 1, 16 do
    local isDown = (rawDown[code] == true)
    local wasDown = (ch.held[code] == true)
    if isDown and not wasDown then
      justPressed[code] = true
      repeated[code] = true
      ch.pressAt[code] = nowClock
      ch.repeatAt[code] = nowClock + REPEAT_INITIAL_DELAY
    elseif isDown and wasDown then
      local nextRep = ch.repeatAt[code] or (nowClock + REPEAT_INITIAL_DELAY)
      if code <= 4 and nowClock >= nextRep then
        repeated[code] = true
        ch.repeatAt[code] = nowClock + REPEAT_INTERVAL
      end
    else
      ch.pressAt[code] = nil
      ch.repeatAt[code] = nil
    end
    ch.held[code] = isDown
  end

  ch.justPressed = justPressed
  ch.repeated = repeated
  return true
end

function Gamepad.justPressed(code)
  return getChan(Gamepad._activeCh).justPressed[code] == true
end

function Gamepad.repeated(code)
  return getChan(Gamepad._activeCh).repeated[code] == true
end

function Gamepad.held(code)
  return getChan(Gamepad._activeCh).held[code] == true
end

function Gamepad.isRawKeyDown(code)
  local im = findInputManager()
  if not im or not im.KeyDownStatus then return false end
  local down = false
  pcall(function()
    im.KeyDownStatus:ForEach(function(k, v)
      if k:get() == code and v:get() == true then
        down = true
      end
    end)
  end)
  return down
end

function Gamepad.leftStickX()
  return getChan(Gamepad._activeCh).leftX or 0
end

function Gamepad.leftStickY()
  return getChan(Gamepad._activeCh).leftY or 0
end

function Gamepad.rightStickY()
  return getChan(Gamepad._activeCh).rightY or 0
end

function Gamepad.setButtonFocusable(btn, focusable)
  if not Utils.live(btn) then return end
  pcall(function() btn.IsFocusable = (focusable == true) end)
end

function Gamepad.focusWidget(widget)
  if not Utils.live(widget) then return end
  pcall(function() widget:SetKeyboardFocus() end)
  pcall(function() widget:SetFocus() end)
end

function Gamepad.lockNavigationStop(widget)
  if not Utils.live(widget) then return end
  -- 3 = EUINavigationRule::Stop; lock only 2D D-Pad directions (0=Left,1=Right,2=Up,3=Down)
  -- leaving Next/Previous (4/5, e.g. Tab / OpenWorldmap) unlocked
  pcall(function()
    if widget.SetNavigationRuleBase then
      for dir = 0, 3 do
        widget:SetNavigationRuleBase(dir, 3)
      end
    elseif widget.SetAllNavigationRules then
      widget:SetAllNavigationRules(3, FName(""))
    end
  end)
end

function Gamepad.scrollBy(scrollBox, delta)
  if not Utils.live(scrollBox) or delta == 0 then return end
  pcall(function()
    local cur = scrollBox:GetScrollOffset() or 0
    local nxt = cur + delta
    local okEnd, endOff = pcall(function() return scrollBox:GetScrollOffsetOfEnd() end)
    if okEnd and type(endOff) == "number" and endOff >= 0 then
      if nxt > endOff then nxt = endOff end
    end
    nxt = math.max(0, nxt)
    scrollBox:SetScrollOffset(nxt)
  end)
end

function Gamepad.scrollRowIntoView(scrollBox, rowWidget, rowIndex, stepHeight, viewportHeight)
  if not Utils.live(scrollBox) then return end
  if Utils.live(rowWidget) then
    local ok = pcall(function()
      -- EDescendantScrollDestination::IntoView = 0
      scrollBox:ScrollWidgetIntoView(rowWidget, true, 0, 0)
    end)
    if ok then return end
  end
  if rowIndex and stepHeight and viewportHeight then
    pcall(function()
      local cur = scrollBox:GetScrollOffset() or 0
      local top = (rowIndex - 1) * stepHeight
      local bot = top + stepHeight
      if top < cur then
        scrollBox:SetScrollOffset(top)
      elseif bot > cur + viewportHeight then
        scrollBox:SetScrollOffset(math.max(0, bot - viewportHeight))
      end
    end)
  end
end

return Gamepad

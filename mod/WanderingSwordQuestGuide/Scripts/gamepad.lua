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

local function readPlayerControllerSticks()
  local lx, ly, rx, ry = 0, 0, 0, 0
  local pc = Utils.getPlayerController and Utils.getPlayerController() or nil
  if not Utils.live(pc) then
    local pOk, found = pcall(FindFirstOf, "PlayerController")
    if pOk and Utils.live(found) then pc = found end
  end
  if Utils.live(pc) and pc.GetInputAnalogStickState then
    pcall(function()
      local a, b = pc:GetInputAnalogStickState(0, 0, 0) -- 0 = CAS_LeftStick
      if type(a) == "number" and type(b) == "number" then lx, ly = a, b end
    end)
    pcall(function()
      local a, b = pc:GetInputAnalogStickState(1, 0, 0) -- 1 = CAS_RightStick
      if type(a) == "number" and type(b) == "number" then rx, ry = a, b end
    end)
  end
  return lx, ly, rx, ry
end

-- Sample gamepad state once per tick; opts.channel isolates views, opts.noLeftStickNav frees Left Stick for map pan
function Gamepad.poll(nowClock, activeView, opts)
  nowClock = nowClock or os.clock()
  local chName = (opts and opts.channel) or "default"
  Gamepad._activeCh = chName
  local ch = getChan(chName)

  if not Gamepad.isGamepadMode(activeView) then
    Gamepad.reset(chName)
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
    local nxt = math.max(0, cur + delta)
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

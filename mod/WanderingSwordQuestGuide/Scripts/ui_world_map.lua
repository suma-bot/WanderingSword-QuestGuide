-- World Map (BPMV_JHNeoUIWorldMap3_C / BPMV_JHNeoUIWorldMap_NODLC_C) Native-Styled City & NPC Overlay:
-- 1. Injects ModMapMarkerLayer onto CT_Map (1920x1080) using native wuxia frame textures (below city diamonds)
-- 2. Injects ModMapInspector onto CT_UI using clean renwu00_renwudikuang ink frame & zero-clip Overlay buttons
-- 3. Full 2D D-Pad navigation (Left/Right/Up/Down across 4x3 city grid, D-Pad detail scroll, RS panel collapse),
--    leaving Y strictly free for WanderingSword-GamepadMod teleport popup and View freeing direct map close.

local Utils = require("utils")
local ConfigState = require("config_state")
local Evaluator = require("state_evaluator")
local CityNodes = require("data.city_nodes")
local Gamepad = require("gamepad")
local Bridge = require("game_bridge")

local WorldMapUI = {
  view = nil,
  viewAddr = 0,
  widgets = nil,
  btnStates = {},
  cityPageOffset = 0,
  selectedQuestIdx = 1,
  questIdxByCity = {},
  navZone = "cities", -- "cities" | "quests"
  panelCollapsed = false,
  isGamepad = false,
  lastMapSig = "",
  _lastAutoTrackId = "",
  _bagUiBlocked = false,
  focusTrapHost = nil,
  focusTrapBtn = nil,
  _focusDiverted = false,
}

local FOCUS_TRAP_HOST_CLASS = "/Game/JH/JHNeoUI/Modules/Prime/quest/BPVE_QuestStepProg.BPVE_QuestStepProg_C"

local function isMapViewShown(view, memo)
  if not Utils.live(view) then return false end
  local vm = nil
  pcall(function() vm = view:GetNeoUIVM() end)
  if Utils.live(vm) then
    local okMod, modVis = pcall(function() return vm:GetModuleVisibility() end)
    if okMod and type(modVis) == "boolean" then
      if not modVis then return false end
      local okVis, vVis = pcall(function() return view:IsVisible() end)
      if okVis and vVis then return true end
    end
  end
  return Utils.shownChain(view, memo or {}, 0)
end

local function destroyFocusTrap()
  local btn = WorldMapUI.focusTrapBtn
  local host = WorldMapUI.focusTrapHost
  WorldMapUI.focusTrapBtn = nil
  WorldMapUI.focusTrapHost = nil
  WorldMapUI._focusDiverted = false
  if Utils.live(btn) then pcall(function() btn:RemoveFromParent() end) end
  if Utils.live(host) then pcall(function() host:RemoveFromParent() end) end
end

local function ensureFocusTrap()
  if Utils.live(WorldMapUI.focusTrapHost) and Utils.live(WorldMapUI.focusTrapBtn) then
    local okVp, inVp = pcall(function() return WorldMapUI.focusTrapHost:IsInViewport() end)
    if not okVp or inVp then
      return WorldMapUI.focusTrapBtn, WorldMapUI.focusTrapHost
    end
  end
  destroyFocusTrap()

  local host = Bridge.createStandaloneWidget(FOCUS_TRAP_HOST_CLASS)
  if not Utils.live(host) then return nil, nil end

  local root = nil
  pcall(function() root = host.WidgetTree and host.WidgetTree.RootWidget end)
  if not Utils.live(root) or not root.AddChildToCanvas then
    pcall(function() host:RemoveFromParent() end)
    return nil, nil
  end

  pcall(function()
    local n = root:GetChildrenCount() or 0
    for i = 0, n - 1 do
      local ch = root:GetChildAt(i)
      if Utils.live(ch) then ch:SetVisibility(Utils.VIS_COLLAPSED) end
    end
    host:AddToViewport(999)
    host:SetRenderOpacity(0.0)
    host:SetVisibility(Utils.VIS_SELF_HIT_INVISIBLE)
  end)

  local btn = Utils.constructWidget(host, "/Script/UMG.Button", "WSQG_MapFocusTrapBtn")
  if not Utils.live(btn) then
    pcall(function() host:RemoveFromParent() end)
    return nil, nil
  end

  pcall(function()
    btn:SetBackgroundColor({ R = 1, G = 1, B = 1, A = 0 })
    btn:SetColorAndOpacity({ R = 1, G = 1, B = 1, A = 0 })
    btn:SetRenderOpacity(0.0)
    btn:SetVisibility(Utils.VIS_VISIBLE)
    Gamepad.setButtonFocusable(btn, true)
    if btn.SetNavigationRuleBase then
      for dir = 0, 5 do
        btn:SetNavigationRuleBase(dir, 3)
      end
    else
      Gamepad.lockNavigationStop(btn)
    end
    local slot = root:AddChildToCanvas(btn)
    if slot and slot:IsValid() then
      slot:SetPosition({ X = -2000.0, Y = -2000.0 })
      slot:SetSize({ X = 1.0, Y = 1.0 })
    end
  end)

  WorldMapUI.focusTrapHost = host
  WorldMapUI.focusTrapBtn = btn
  return btn, host
end

local function widgetHasKeyboardFocus(w)
  if not Utils.live(w) then return false end
  local ok, res = pcall(function() return w:HasKeyboardFocus() end)
  return ok and res == true
end

local function viewHasSlateFocus(view)
  if not Utils.live(view) then return false end
  if widgetHasKeyboardFocus(view) then return true end
  local okD, hasD = pcall(function() return view:HasFocusedDescendants() end)
  return okD and hasD == true
end

local function restoreMapFocus(view)
  if not Utils.live(view) then return end
  if not isMapViewShown(view, {}) then return end
  pcall(function()
    if view.RequestFocusForSelf then
      view:RequestFocusForSelf()
    end
  end)
  Gamepad.focusWidget(view)
end

-- Blocks native B-close in two coordinated layers while inside "quests" (and during B-release settle):
-- 1. Diverts Slate keyboard/user focus onto a standalone viewport widget outside WorldMapView so
--    UJHNeoUIWorldMapView::NativeOnPreviewKeyDown (0x1411355f0 -> 0x14113e120 -> WorldMapVM:Hide()) never runs.
-- 2. Sets EnableBagUI(false) (pc[0x573] = 1) so AJHPlayerController::InputKey's IE_Released fallback
--    (0x140fe2090 / 0x140fdf360) also returns early without closing the map or opening System Menu.
local function setCloseBlocked(shouldBlock, activeView)
  shouldBlock = (shouldBlock == true)
  if WorldMapUI._bagUiBlocked ~= shouldBlock then
    if Bridge.setBagUIEnabled(not shouldBlock) then
      WorldMapUI._bagUiBlocked = shouldBlock
    elseif not shouldBlock then
      WorldMapUI._bagUiBlocked = false
    end
  end

  if shouldBlock then
    local needDivert = (not WorldMapUI._focusDiverted) or viewHasSlateFocus(activeView)
    local trapReady = Utils.live(WorldMapUI.focusTrapBtn) and Utils.live(WorldMapUI.focusTrapHost)
    if needDivert or (trapReady and not widgetHasKeyboardFocus(WorldMapUI.focusTrapBtn)) then
      local btn, host = ensureFocusTrap()
      if btn and host then
        pcall(function()
          host:SetVisibility(Utils.VIS_SELF_HIT_INVISIBLE)
          btn:SetVisibility(Utils.VIS_VISIBLE)
        end)
        Gamepad.setButtonFocusable(btn, true)
        Gamepad.focusWidget(btn)
      end
      if (not btn) or viewHasSlateFocus(activeView) then
        Bridge.focusGameViewport()
      end
      WorldMapUI._focusDiverted = true
    end
  else
    if WorldMapUI._focusDiverted then
      WorldMapUI._focusDiverted = false
      if Utils.live(WorldMapUI.focusTrapBtn) then
        Gamepad.setButtonFocusable(WorldMapUI.focusTrapBtn, false)
      end
      if Utils.live(WorldMapUI.focusTrapHost) then
        pcall(function() WorldMapUI.focusTrapHost:SetVisibility(Utils.VIS_COLLAPSED) end)
      end
      if Utils.live(activeView) then
        restoreMapFocus(activeView)
      end
    end
  end
end

local function clearBGuardState()
  WorldMapUI.navZone = "cities"
  WorldMapUI.bGuardNeedRelease = false
end

local MAX_MAP_BADGES = 60
local MAX_CITY_PILLS = 12
local MAX_CITY_QUEST_ROWS = 28

-- Verified Native Wuxia Textures (renwu00_renwudikuang has NO baked "驿站" text watermark!)
local TEX_PANEL_BG    = "/Game/JH/JHNeoUI/UIAssets/Prime/Quest/renwu00_renwudikuang.renwu00_renwudikuang"
local TEX_STEP_BG     = "/Game/JH/JHNeoUI/UIAssets/Prime/Quest/renwu05_miaoshuwenzidi.renwu05_miaoshuwenzidi"
local TEX_DIVIDER     = "/Game/JH/JHNeoUI/UIAssets/Prime/Quest/renwu25_fengexian.renwu25_fengexian"
local TEX_EYE_ON      = "/Game/JH/JHNeoUI/UIAssets/Prime/Quest/renwu10_yanjingkai.renwu10_yanjingkai"
local TEX_STATION_ROW = "/Game/JH/JHNeoUI/UIAssets/Station/yizhanNEW10_wenzikuang.yizhanNEW10_wenzikuang"
local TEX_STATION_SEL = "/Game/JH/JHNeoUI/UIAssets/Station/yizhanNEW11_xuanzhongkuang.yizhanNEW11_xuanzhongkuang"
local TEX_BTN_NORMAL  = "/Game/JH/JHNeoUI/UIAssets/Common/Buttons/X_btn_normal.X_btn_normal"
local TEX_BTN_HOVER   = "/Game/JH/JHNeoUI/UIAssets/Common/Buttons/X_btn_hover.X_btn_hover"

local function setContent(container, child)
  if not container or not child then return end
  local ok = pcall(function() container:SetContent(child) end)
  if not ok then
    pcall(function() container:AddChild(child) end)
  end
end

local function makeFixedBox(ownerView, w, h, child)
  local sb = Utils.constructWidget(ownerView, "/Script/UMG.SizeBox")
  if not sb then return child end
  pcall(function()
    if w then sb:SetWidthOverride(w) end
    if h then sb:SetHeightOverride(h) end
  end)
  if child then setContent(sb, child) end
  return sb
end

local function makeDividerLine(ownerView)
  local sb = makeFixedBox(ownerView, nil, 1.0)
  local img = Utils.constructWidget(ownerView, "/Script/UMG.Image")
  if not (sb and img) then return nil end
  local tex = Utils.findAsset(TEX_DIVIDER)
  pcall(function()
    if tex then img:SetBrushFromTexture(tex, false) end
    img:SetColorAndOpacity({ R = 1.0, G = 1.0, B = 1.0, A = 0.72 })
    img:SetVisibility(Utils.VIS_HIT_INVISIBLE)
  end)
  setContent(sb, img)
  return sb
end

-- Native Overlay Button: childless transparent UButton overlay on top (matches BPVE_QuestList & BPVE_QuestLine).
-- Avoids UE4 UButton's built-in NormalPadding & Center-shrink that clipped text and collapsed quest rows!
local function makeOverlayBtn(ownerView, text, styleName, texNormalPath, texActivePath, w, h, alignH, padH, padV, wrapW)
  local overlay = Utils.constructWidget(ownerView, "/Script/UMG.Overlay")
  local bgImg = Utils.constructWidget(ownerView, "/Script/UMG.Image")
  local selImg = Utils.constructWidget(ownerView, "/Script/UMG.Image")
  local rtxt = Utils.createRichText(ownerView, styleName or "RichTextStyle-12", wrapW or 0, true)
  local hitBtn = Utils.constructWidget(ownerView, "/Script/UMG.Button")
  if not (overlay and bgImg and selImg and rtxt and hitBtn) then return nil end

  local texN = Utils.findAsset(texNormalPath or TEX_STATION_ROW)
  local texS = Utils.findAsset(texActivePath or TEX_STATION_SEL)
  pcall(function()
    if texN then bgImg:SetBrushFromTexture(texN, false) end
    bgImg:SetColorAndOpacity({ R = 0.96, G = 0.94, B = 0.90, A = 0.92 })
    bgImg:SetVisibility(Utils.VIS_HIT_INVISIBLE)

    if texS then selImg:SetBrushFromTexture(texS, false) end
    selImg:SetVisibility(Utils.VIS_COLLAPSED)

    hitBtn:SetBackgroundColor({ R = 1.0, G = 1.0, B = 1.0, A = 0.0 })
    hitBtn:SetColorAndOpacity({ R = 1.0, G = 1.0, B = 1.0, A = 0.0 })
    hitBtn:SetRenderOpacity(0.0)
    Gamepad.setButtonFocusable(hitBtn, false)
  end)

  local sBg = overlay:AddChildToOverlay(bgImg)
  if sBg and sBg:IsValid() then
    pcall(function() sBg:SetHorizontalAlignment(0); sBg:SetVerticalAlignment(0) end)
  end
  local sSel = overlay:AddChildToOverlay(selImg)
  if sSel and sSel:IsValid() then
    pcall(function() sSel:SetHorizontalAlignment(0); sSel:SetVerticalAlignment(0) end)
  end

  Utils.setRichText(rtxt, text)
  if w and alignH == 1 then
    local targetW = math.max(120.0, w - (padH or 6) * 2.0 - 4.0)
    pcall(function()
      rtxt.WrapTextAt = targetW
      rtxt:SetAutoWrapText(true)
    end)
    pcall(function() rtxt.MinDesiredWidth = targetW end)
    pcall(function() rtxt:SetMinDesiredWidth(targetW) end)
    pcall(function() rtxt.Justification = 0 end)
    pcall(function() rtxt:SetJustification(0) end)
  end
  local sTxt = overlay:AddChildToOverlay(rtxt)
  if sTxt and sTxt:IsValid() then
    pcall(function()
      sTxt:SetHorizontalAlignment((w and alignH == 1) and 0 or (alignH or 2))
      sTxt:SetVerticalAlignment(2)
      sTxt:SetPadding({ Left = padH or 6.0, Top = padV or 3.0, Right = padH or 6.0, Bottom = padV or 3.0 })
    end)
  end

  local sHit = overlay:AddChildToOverlay(hitBtn)
  if sHit and sHit:IsValid() then
    pcall(function() sHit:SetHorizontalAlignment(0); sHit:SetVerticalAlignment(0) end)
  end

  local root = (w or h) and makeFixedBox(ownerView, w, h, overlay) or overlay
  return {
    root = root,
    btn = hitBtn,
    txt = rtxt,
    bgImg = bgImg,
    selImg = selImg,
  }
end

-- Map-space textured wuxia plaque for cities & tracked NPCs
local function makeMapPinBadge(ownerView)
  local overlay = Utils.constructWidget(ownerView, "/Script/UMG.Overlay")
  local bgImg = Utils.constructWidget(ownerView, "/Script/UMG.Image")
  local selImg = Utils.constructWidget(ownerView, "/Script/UMG.Image")
  local hbox = Utils.constructWidget(ownerView, "/Script/UMG.HorizontalBox")
  local trackIcon = Utils.constructWidget(ownerView, "/Script/UMG.Image")
  local rtxt = Utils.createRichText(ownerView, "RichTextStyle-12", 0, true)
  if not (overlay and bgImg and selImg and hbox and trackIcon and rtxt) then return nil end

  local texBg = Utils.findAsset(TEX_STATION_ROW)
  local texSel = Utils.findAsset(TEX_STATION_SEL)
  local texEye = Utils.findAsset(TEX_EYE_ON)
  pcall(function()
    if texBg then bgImg:SetBrushFromTexture(texBg, false) end
    bgImg:SetColorAndOpacity({ R = 0.88, G = 0.85, B = 0.80, A = 0.92 })
    bgImg:SetVisibility(Utils.VIS_HIT_INVISIBLE)

    if texSel then selImg:SetBrushFromTexture(texSel, false) end
    selImg:SetVisibility(Utils.VIS_COLLAPSED)

    if texEye then trackIcon:SetBrushFromTexture(texEye, true) end
    trackIcon:SetColorAndOpacity({ R = 1.0, G = 0.88, B = 0.42, A = 1.0 })
    trackIcon:SetVisibility(Utils.VIS_COLLAPSED)

    overlay:SetVisibility(Utils.VIS_COLLAPSED)
  end)

  local sBg = overlay:AddChildToOverlay(bgImg)
  if sBg and sBg:IsValid() then pcall(function() sBg:SetHorizontalAlignment(0); sBg:SetVerticalAlignment(0) end) end
  local sSel = overlay:AddChildToOverlay(selImg)
  if sSel and sSel:IsValid() then pcall(function() sSel:SetHorizontalAlignment(0); sSel:SetVerticalAlignment(0) end) end

  local iconBox = makeFixedBox(ownerView, 14.0, 14.0, trackIcon)
  local hIcon = hbox:AddChildToHorizontalBox(iconBox)
  if hIcon and hIcon:IsValid() then
    pcall(function() hIcon:SetVerticalAlignment(2); hIcon:SetPadding({ Left = 0, Top = 0, Right = 4, Bottom = 0 }) end)
  end
  local hTxt = hbox:AddChildToHorizontalBox(rtxt)
  if hTxt and hTxt:IsValid() then
    pcall(function() hTxt:SetVerticalAlignment(2) end)
  end

  local sBox = overlay:AddChildToOverlay(hbox)
  if sBox and sBox:IsValid() then
    pcall(function()
      sBox:SetHorizontalAlignment(2)
      sBox:SetVerticalAlignment(2)
      sBox:SetPadding({ Left = 9.0, Top = 3.0, Right = 9.0, Bottom = 4.0 })
    end)
  end

  return {
    root = overlay,
    bgImg = bgImg,
    selImg = selImg,
    trackIcon = trackIcon,
    iconBox = iconBox,
    txt = rtxt,
  }
end

local function cleanupExistingMapWidgets(ctMap, ctUI)
  for _, panel in ipairs({ ctMap, ctUI }) do
    if Utils.live(panel) then
      pcall(function()
        local n = panel:GetChildrenCount()
        for i = n - 1, 0, -1 do
          local child = panel:GetChildAt(i)
          if Utils.isNamedModWidget(child) then
            child:RemoveFromParent()
          end
        end
      end)
    end
  end
end

local function isCourierStationMode(view)
  if not Utils.live(view) then return false end
  local vm = nil
  pcall(function() vm = view:GetNeoUIVM() end)
  if not Utils.live(vm) then return false end
  local ok, isSt = pcall(function() return vm:GetIsCourierStationMode() end)
  return ok and isSt == true
end

local function buildWorldMapUI(view)
  local ctMap = Utils.findWidgetByName(view, "CT_Map")
  local ctUI = Utils.findWidgetByName(view, "CT_UI")
  if not (Utils.live(ctMap) and Utils.live(ctUI)) then
    Utils.log(string.format(
      "buildWorldMapUI missing panels: ctMap=%s ctUI=%s",
      tostring(Utils.live(ctMap)), tostring(Utils.live(ctUI))
    ))
    return nil
  end

  cleanupExistingMapWidgets(ctMap, ctUI)

  local W = {
    pins = {},
    cityPills = {},
    cityGridRows = {},
    questRows = {},
  }

  -- 1. Map-space Layer inside CT_Map (1920x1080, HitTestInvisible so pan/zoom & clicks pass through)
  local markerLayer = Utils.constructWidget(view, "/Script/UMG.CanvasPanel", "WSQG_MapMarkers")
  if markerLayer then
    pcall(function() markerLayer:SetVisibility(Utils.VIS_HIT_INVISIBLE) end)
    local sLayer = ctMap:AddChildToCanvas(markerLayer)
    if sLayer and sLayer:IsValid() then
      pcall(function()
        sLayer:SetPosition({ X = 0, Y = 0 })
        sLayer:SetSize({ X = 1920, Y = 1080 })
        sLayer:SetZOrder(50)
      end)
    end
    W.markerLayer = markerLayer

    for i = 1, MAX_MAP_BADGES do
      local pin = makeMapPinBadge(view)
      if pin then
        local sp = markerLayer:AddChildToCanvas(pin.root)
        if sp and sp:IsValid() then
          pcall(function()
            sp:SetAutoSize(true)
            -- Anchor below city diamond so painted city names above markers stay unobstructed
            sp:SetAlignment({ X = 0.5, Y = 0.0 })
            sp:SetZOrder(50 + i)
          end)
        end
        pin.slot = sp
        W.pins[i] = pin
      end
    end
  end

  -- 2. Screen-space Sidebar inside CT_UI (Left=24, Top=94, Width=410 using clean renwu00_renwudikuang)
  local uiRoot = Utils.constructWidget(view, "/Script/UMG.CanvasPanel", "WSQG_MapUI")
  if uiRoot then
    pcall(function() uiRoot:SetVisibility(Utils.VIS_SELF_HIT_INVISIBLE) end)
    local sUI = ctUI:AddChildToCanvas(uiRoot)
    if sUI and sUI:IsValid() then
      pcall(function()
        sUI:SetPosition({ X = 24, Y = 94 })
        sUI:SetSize({ X = 416, Y = 870 })
        sUI:SetZOrder(40)
      end)
    end
    W.uiRoot = uiRoot

    -- Native Top Control Tabs (zero UButton padding -> ample vertical space)
    local ctrlHBox = Utils.constructWidget(view, "/Script/UMG.HorizontalBox")
    local wToggle = makeOverlayBtn(view, "<Y>标注:开</>", "RichTextStyle-12", TEX_BTN_NORMAL, TEX_BTN_HOVER, 134, 34, 2, 6, 3, 0)
    local wMode   = makeOverlayBtn(view, "全城",          "RichTextStyle-12", TEX_BTN_NORMAL, TEX_BTN_HOVER, 114, 34, 2, 6, 3, 0)
    local wFold   = makeOverlayBtn(view, "收起",          "RichTextStyle-12", TEX_BTN_NORMAL, TEX_BTN_HOVER, 112, 34, 2, 6, 3, 0)
    if ctrlHBox and wToggle and wMode and wFold then
      for _, wb in ipairs({ wToggle, wMode, wFold }) do
        local hs = ctrlHBox:AddChildToHorizontalBox(wb.root)
        if hs and hs:IsValid() then pcall(function() hs:SetPadding({ Left = 0, Top = 0, Right = 8, Bottom = 0 }) end) end
      end
      local sc = uiRoot:AddChildToCanvas(ctrlHBox)
      if sc and sc:IsValid() then
        pcall(function() sc:SetPosition({ X = 0, Y = 0 }); sc:SetAutoSize(true) end)
      end
      W.wToggle, W.btnToggle, W.txtToggle = wToggle, wToggle.btn, wToggle.txt
      W.wMode,   W.btnMode,   W.txtMode   = wMode,   wMode.btn,   wMode.txt
      W.wFold,   W.btnFold,   W.txtFold   = wFold,   wFold.btn,   wFold.txt
    end

    -- Pure Dark Ink Parchment Backdrop (renwu00_renwudikuang, NO baked "驿站" calligraphy!)
    local cardWrap = makeFixedBox(view, 408.0, nil)
    local cardOverlay = Utils.constructWidget(view, "/Script/UMG.Overlay")
    local cardBgImg = Utils.constructWidget(view, "/Script/UMG.Image")
    local cardVBox = Utils.constructWidget(view, "/Script/UMG.VerticalBox")
    if cardWrap and cardOverlay and cardBgImg and cardVBox then
      local texCardBg = Utils.findAsset(TEX_PANEL_BG)
      pcall(function()
        if texCardBg then cardBgImg:SetBrushFromTexture(texCardBg, false) end
        cardBgImg:SetColorAndOpacity({ R = 0.98, G = 0.98, B = 0.98, A = 0.95 })
        cardBgImg:SetVisibility(Utils.VIS_HIT_INVISIBLE)
      end)
      local sBg = cardOverlay:AddChildToOverlay(cardBgImg)
      if sBg and sBg:IsValid() then
        pcall(function() sBg:SetHorizontalAlignment(0); sBg:SetVerticalAlignment(0) end)
      end
      local sBody = cardOverlay:AddChildToOverlay(cardVBox)
      if sBody and sBody:IsValid() then
        pcall(function()
          sBody:SetHorizontalAlignment(0)
          sBody:SetVerticalAlignment(0)
          sBody:SetPadding({ Left = 16.0, Top = 14.0, Right = 16.0, Bottom = 18.0 })
        end)
      end
      setContent(cardWrap, cardOverlay)
      local sCard = uiRoot:AddChildToCanvas(cardWrap)
      if sCard and sCard:IsValid() then
        pcall(function()
          sCard:SetPosition({ X = 0, Y = 40 })
          sCard:SetSize({ X = 408, Y = 780 })
          sCard:SetAutoSize(true)
        end)
      end
      W.cardBorder = cardWrap
      W.cardVBox = cardVBox

      -- 1) City Directory Header + Pagination (44x28 overlay buttons; LB/RB removed to preserve native map controls)
      local dirHeaderHBox = Utils.constructWidget(view, "/Script/UMG.HorizontalBox")
      local dirTitleTxt = Utils.createRichText(view, "RichTextStyle-14", 0, true)
      local wPrev = makeOverlayBtn(view, "＜", "RichTextStyle-12", TEX_STATION_ROW, TEX_STATION_SEL, 44, 28, 2, 2, 2, 0)
      local wNext = makeOverlayBtn(view, "＞", "RichTextStyle-12", TEX_STATION_ROW, TEX_STATION_SEL, 44, 28, 2, 2, 2, 0)
      if dirHeaderHBox and dirTitleTxt and wPrev and wNext then
        local h1 = dirHeaderHBox:AddChildToHorizontalBox(dirTitleTxt)
        if h1 and h1:IsValid() then
          pcall(function()
            h1:SetPadding({ Left = 2, Top = 2, Right = 8, Bottom = 2 })
            h1:SetVerticalAlignment(2)
            h1:SetSize({ SizeRule = 1, Value = 1.0 })
          end)
        end
        local h2 = dirHeaderHBox:AddChildToHorizontalBox(wPrev.root)
        if h2 and h2:IsValid() then pcall(function() h2:SetPadding({ Left = 0, Top = 0, Right = 6, Bottom = 0 }); h2:SetVerticalAlignment(2) end) end
        local h3 = dirHeaderHBox:AddChildToHorizontalBox(wNext.root)
        if h3 and h3:IsValid() then pcall(function() h3:SetPadding({ Left = 0, Top = 0, Right = 0, Bottom = 0 }); h3:SetVerticalAlignment(2) end) end

        local dirHeaderWrap = makeFixedBox(view, 376.0, 32.0, dirHeaderHBox)
        local sd = cardVBox:AddChildToVerticalBox(dirHeaderWrap or dirHeaderHBox)
        if sd and sd:IsValid() then
          pcall(function() sd:SetHorizontalAlignment(0); sd:SetPadding({ Left = 0, Top = 0, Right = 0, Bottom = 4 }) end)
        end
        W.dirTitleTxt = dirTitleTxt
        W.boxCityPrev, W.btnCityPrev, W.txtCityPrev = wPrev.root, wPrev.btn, wPrev.txt
        W.boxCityNext, W.btnCityNext, W.txtCityNext = wNext.root, wNext.btn, wNext.txt
      end

      -- Aligned Compact 4x3 Grid of Native Station City Plates (376px wide; adapts to active row count 1..4 so zero blank voids!)
      local cityGridVBox = Utils.constructWidget(view, "/Script/UMG.VerticalBox")
      local gridHost = cityGridVBox or cardVBox
      for r = 1, 4 do
        local rowHBox = Utils.constructWidget(view, "/Script/UMG.HorizontalBox")
        if rowHBox then
          local sr = gridHost:AddChildToVerticalBox(rowHBox)
          if sr and sr:IsValid() then
            pcall(function() sr:SetHorizontalAlignment(0); sr:SetPadding({ Left = 0, Top = 1, Right = 0, Bottom = 5 }) end)
          end
          W.cityGridRows[r] = rowHBox
          for c = 1, 3 do
            local idx = (r - 1) * 3 + c
            local wp = makeOverlayBtn(view, "城市", "RichTextStyle-12", TEX_STATION_ROW, TEX_STATION_SEL, 120, 32, 2, 4, 2, 0)
            if wp then
              pcall(function() wp.root:SetVisibility(Utils.VIS_HIDDEN) end)
              local hc = rowHBox:AddChildToHorizontalBox(wp.root)
              if hc and hc:IsValid() then
                pcall(function() hc:SetPadding({ Left = 0, Top = 0, Right = (c < 3) and 8 or 0, Bottom = 0 }) end)
              end
              W.cityPills[idx] = {
                root = wp.root,
                btn = wp.btn,
                txt = wp.txt,
                selImg = wp.selImg,
                cityKey = "",
              }
            end
          end
        end
      end
      if cityGridVBox then
        local cityGridWrap = makeFixedBox(view, 376.0, 152.0, cityGridVBox)
        if cityGridWrap then pcall(function() Utils.clipBounds(cityGridWrap) end) end
        W.cityGridWrap = cityGridWrap
        local sg = cardVBox:AddChildToVerticalBox(cityGridWrap or cityGridVBox)
        if sg and sg:IsValid() then
          pcall(function() sg:SetHorizontalAlignment(0) end)
        end
      end

      local divMid = makeDividerLine(view)
      if divMid then
        local sdMid = cardVBox:AddChildToVerticalBox(divMid)
        if sdMid and sdMid:IsValid() then
          pcall(function() sdMid:SetHorizontalAlignment(0); sdMid:SetPadding({ Left = 0, Top = 4, Right = 0, Bottom = 4 }) end)
        end
      end

      -- Selected City & Key NPC Header (fixed 60px slot fits 2 RichTextStyle-14 lines cleanly without clipping NPC row)
      local selCityTxt = Utils.createRichText(view, "RichTextStyle-14", 372.0, true, 372.0, 0)
      if selCityTxt then
        local selCityBox = makeFixedBox(view, 376.0, 60.0, selCityTxt)
        if selCityBox then pcall(function() Utils.clipBounds(selCityBox) end) end
        local ss = cardVBox:AddChildToVerticalBox(selCityBox or selCityTxt)
        if ss and ss:IsValid() then
          pcall(function() ss:SetHorizontalAlignment(0); ss:SetPadding({ Left = 2, Top = 0, Right = 2, Bottom = 2 }) end)
        end
        W.selCityTxt = selCityTxt
      end

      -- Fixed-Height ScrollBox of Full-Width City Quest Rows (376x88 compact height -> minimal whitespace, zero jumping)
      local cityScroll = Utils.constructWidget(view, "/Script/UMG.ScrollBox")
      local cityQuestVBox = Utils.constructWidget(view, "/Script/UMG.VerticalBox")
      if cityScroll and cityQuestVBox then
        local ss = cityScroll:AddChild(cityQuestVBox)
        if ss and ss:IsValid() then
          pcall(function() ss:SetHorizontalAlignment(0) end)
        end
        W.cityScroll = cityScroll
        local sBox = Utils.constructWidget(view, "/Script/UMG.SizeBox")
        if sBox then
          pcall(function() sBox:SetHeightOverride(88.0); sBox:SetWidthOverride(376.0); Utils.clipBounds(sBox) end)
          setContent(sBox, cityScroll)
          local sv = cardVBox:AddChildToVerticalBox(sBox)
          if sv and sv:IsValid() then pcall(function() sv:SetHorizontalAlignment(0) end) end
        else
          local sv = cardVBox:AddChildToVerticalBox(cityScroll)
          if sv and sv:IsValid() then pcall(function() sv:SetHorizontalAlignment(0) end) end
        end

        for i = 1, MAX_CITY_QUEST_ROWS do
          local wq = makeOverlayBtn(view, "", "RichTextStyle-12", TEX_STATION_ROW, TEX_STATION_SEL, 358, nil, 1, 10, 5, 334.0)
          if wq and wq.txt then
            pcall(function()
              wq.txt.WrapTextAt = 334.0
              wq.txt:SetAutoWrapText(true)
              wq.root:SetVisibility(Utils.VIS_COLLAPSED)
            end)
            pcall(function() wq.txt.MinDesiredWidth = 334.0 end)
            pcall(function() wq.txt:SetMinDesiredWidth(334.0) end)
            pcall(function() wq.txt.Justification = 0 end)
            pcall(function() wq.txt:SetJustification(0) end)
            local sq = cityQuestVBox:AddChildToVerticalBox(wq.root)
            if sq and sq:IsValid() then
              pcall(function() sq:SetHorizontalAlignment(0); sq:SetPadding({ Left = 0, Top = 1, Right = 0, Bottom = 3 }) end)
            end
            W.questRows[i] = {
              root = wq.root,
              btn = wq.btn,
              txt = wq.txt,
              selImg = wq.selImg,
              entryId = "",
            }
          end
        end
      end

      local divPostList = makeDividerLine(view)
      if divPostList then
        local sdPost = cardVBox:AddChildToVerticalBox(divPostList)
        if sdPost and sdPost:IsValid() then
          pcall(function() sdPost:SetHorizontalAlignment(0); sdPost:SetPadding({ Left = 0, Top = 4, Right = 0, Bottom = 4 }) end)
        end
      end

      -- 2) Fixed-Height Target & Tracked Banner Strip (目标 -> 追踪; ALWAYS visible even when nothing is tracked)
      local trkOverlay = Utils.constructWidget(view, "/Script/UMG.Overlay")
      local trkBg = Utils.constructWidget(view, "/Script/UMG.Image")
      local trackedTxt = Utils.createRichText(view, "RichTextStyle-12", 352.0, true, 352.0, 0)
      if trkOverlay and trkBg and trackedTxt then
        local texBar = Utils.findAsset(TEX_STEP_BG)
        pcall(function()
          if texBar then trkBg:SetBrushFromTexture(texBar, false) end
          trkBg:SetColorAndOpacity({ R = 1.0, G = 1.0, B = 1.0, A = 0.92 })
          trkBg:SetVisibility(Utils.VIS_HIT_INVISIBLE)
        end)
        local sb1 = trkOverlay:AddChildToOverlay(trkBg)
        if sb1 and sb1:IsValid() then pcall(function() sb1:SetHorizontalAlignment(0); sb1:SetVerticalAlignment(0) end) end
        local sb2 = trkOverlay:AddChildToOverlay(trackedTxt)
        if sb2 and sb2:IsValid() then
          pcall(function() sb2:SetHorizontalAlignment(0); sb2:SetVerticalAlignment(2); sb2:SetPadding({ Left = 10, Top = 4, Right = 10, Bottom = 4 }) end)
        end
        local trkWrap = makeFixedBox(view, 376.0, 70.0, trkOverlay)
        if trkWrap then pcall(function() Utils.clipBounds(trkWrap) end) end
        local targetTrkNode = trkWrap or trkOverlay
        local st = cardVBox:AddChildToVerticalBox(targetTrkNode)
        if st and st:IsValid() then
          pcall(function() st:SetHorizontalAlignment(0); st:SetPadding({ Left = 0, Top = 0, Right = 0, Bottom = 5 }) end)
        end
        W.trackedBox = targetTrkNode
        W.trackedTxt = trackedTxt
      end

      -- 3) Expanded Fixed-Height Quest Explanation Box (说明; 376x250 clipped box with empty content when nothing is selected)
      local detailOverlay = Utils.constructWidget(view, "/Script/UMG.Overlay")
      local detailBg = Utils.constructWidget(view, "/Script/UMG.Image")
      local detailScroll = Utils.constructWidget(view, "/Script/UMG.ScrollBox")
      if detailScroll then
        pcall(function()
          detailScroll:SetAlwaysShowScrollbar(false)
          detailScroll:SetScrollBarVisibility(0)
        end)
      end
      local questDetailTxt = Utils.createRichText(view, "RichTextStyle-12", 334.0, true, 334.0, 0)
      if detailOverlay and detailScroll and questDetailTxt then
        if detailBg then
          local texDetail = Utils.findAsset("/Game/JH/JHNeoUI/UIAssets/Prime/Quest/renwu05_miaoshuwenzidi.renwu05_miaoshuwenzidi")
            or Utils.findAsset(TEX_STATION_ROW)
          if texDetail then
            pcall(function() detailBg:SetBrushFromTexture(texDetail, false) end)
          end
          pcall(function()
            detailBg:SetColorAndOpacity({ R = 0.96, G = 0.93, B = 0.88, A = 0.90 })
            detailBg:SetVisibility(Utils.VIS_HIT_INVISIBLE)
          end)
          local sb1 = detailOverlay:AddChildToOverlay(detailBg)
          if sb1 and sb1:IsValid() then pcall(function() sb1:SetHorizontalAlignment(0); sb1:SetVerticalAlignment(0) end) end
        end
        local detailInnerVBox = Utils.constructWidget(view, "/Script/UMG.VerticalBox")
        if detailInnerVBox then
          local dts = detailInnerVBox:AddChildToVerticalBox(questDetailTxt)
          if dts and dts:IsValid() then
            pcall(function() dts:SetHorizontalAlignment(0); dts:SetPadding({ Left = 10, Top = 6, Right = 14, Bottom = 8 }) end)
          end
          local dsSlot = detailScroll:AddChild(detailInnerVBox)
          if dsSlot and dsSlot:IsValid() then pcall(function() dsSlot:SetHorizontalAlignment(0) end) end
        else
          local dsSlot = detailScroll:AddChild(questDetailTxt)
          if dsSlot and dsSlot:IsValid() then pcall(function() dsSlot:SetHorizontalAlignment(0) end) end
        end
        local sb2 = detailOverlay:AddChildToOverlay(detailScroll)
        if sb2 and sb2:IsValid() then
          pcall(function() sb2:SetHorizontalAlignment(0); sb2:SetVerticalAlignment(0) end)
        end
        pcall(function() Utils.clipBounds(detailOverlay) end)
        local detailBox = Utils.constructWidget(view, "/Script/UMG.SizeBox")
        if detailBox then
          pcall(function()
            detailBox:SetHeightOverride(232.0)
            detailBox:SetWidthOverride(376.0)
            Utils.clipBounds(detailBox)
          end)
          setContent(detailBox, detailOverlay)
          local dbSlot = cardVBox:AddChildToVerticalBox(detailBox)
          if dbSlot and dbSlot:IsValid() then
            pcall(function() dbSlot:SetHorizontalAlignment(0); dbSlot:SetPadding({ Left = 0, Top = 0, Right = 0, Bottom = 4 }) end)
          end
          W.questDetailBox = detailBox
        end
        pcall(function() Utils.clipBounds(detailScroll) end)
        W.questDetailScroll = detailScroll
        W.questDetailTxt = questDetailTxt
      end

      -- Single-Line Controller Legend Footer (strictly inside 376x36 above bottom ink border)
      local padHintTxt = Utils.createRichText(view, "RichTextStyle-12", 372.0, true, 372.0, 0)
      if padHintTxt then
        local padHintBox = makeFixedBox(view, 376.0, 36.0, padHintTxt)
        if padHintBox then pcall(function() Utils.clipBounds(padHintBox) end) end
        local targetHintNode = padHintBox or padHintTxt
        pcall(function()
          padHintTxt:SetVisibility(Utils.VIS_COLLAPSED)
          targetHintNode:SetVisibility(Utils.VIS_COLLAPSED)
        end)
        local sp = cardVBox:AddChildToVerticalBox(targetHintNode)
        if sp and sp:IsValid() then
          pcall(function() sp:SetHorizontalAlignment(0); sp:SetPadding({ Left = 2, Top = 4, Right = 2, Bottom = 0 }) end)
        end
        W.padHintBox = padHintBox
        W.padHintTxt = padHintTxt
      end
    end
  end

  return W
end

local function formatWorldMapDetail(ev, cityName, questDB)
  if not ev or not ev.entry then return "" end
  local e = ev.entry
  local qTitle = Utils.cleanTitle(e.title or "", cityName)
  if qTitle == "" then qTitle = Utils.stripCodes(e.title or "") end

  local stLabel = "可接"
  if ev.status == "active_native" or ev.status == "active_hidden" then
    stLabel = "<Y>进行中</>"
  elseif ev.status == "unmet_cond" then
    stLabel = "<Y>条件未满</>"
  elseif ev.status == "need_prereq" then
    stLabel = "前置未完"
  elseif ev.status == "done" then
    stLabel = "已完成"
  elseif ev.status == "expired" then
    stLabel = "已错过"
  end

  local lines = {}
  lines[#lines + 1] = string.format("<Y>【%s】</>  [%s]", Utils.escapeRich(qTitle), stLabel)

  local sec = Evaluator.buildRichSections(e, ev, questDB, false)
  local function sanitizeDarkInk(s)
    if not s or s == "" then return "" end
    -- Replace dark red <R> with bright <Y> so text stays crisp on dark ink backing
    return (s:gsub("<R>", "<Y>"))
  end

  for _, blk in ipairs({ sec.overviewBlock, sec.condBlock, sec.stepBlock, sec.rewardBlock }) do
    local cleanBlk = sanitizeDarkInk(blk)
    if cleanBlk ~= "" then
      lines[#lines + 1] = cleanBlk
    end
  end

  return table.concat(lines, "\n")
end

local function updateMapPinsAndPanel(evalSnap, questDB)
  local W = WorldMapUI.widgets
  if not W then return end

  local markersOn = ConfigState.state.map_markers_on
  local filterMode = ConfigState.state.map_filter_mode
  local isPad = WorldMapUI.isGamepad

  -- Top native buttons + active highlights
  local togLbl = isPad
    and (markersOn and "<Y>标注:开(LS)</>" or "标注:关(LS)")
    or  (markersOn and "<Y>标注:开</>" or "标注:关")
  local modeLbl = isPad
    and ((filterMode == "all") and "全城(X)" or "<Y>追踪(X)</>")
    or  ((filterMode == "all") and "全城" or "<Y>仅追踪</>")
  local foldLbl = isPad
    and (WorldMapUI.panelCollapsed and "<Y>展开(RS)</>" or "收起(RS)")
    or  (WorldMapUI.panelCollapsed and "展开" or "收起")

  Utils.setRichText(W.txtToggle, togLbl)
  Utils.setRichText(W.txtMode, modeLbl)
  Utils.setRichText(W.txtFold, foldLbl)

  pcall(function()
    if W.wToggle and W.wToggle.selImg then
      W.wToggle.selImg:SetVisibility(markersOn and Utils.VIS_HIT_INVISIBLE or Utils.VIS_COLLAPSED)
    end
    if W.wMode and W.wMode.selImg then
      W.wMode.selImg:SetVisibility((filterMode ~= "all") and Utils.VIS_HIT_INVISIBLE or Utils.VIS_COLLAPSED)
    end
    if W.wFold and W.wFold.selImg then
      W.wFold.selImg:SetVisibility(WorldMapUI.panelCollapsed and Utils.VIS_HIT_INVISIBLE or Utils.VIS_COLLAPSED)
    end
    if W.markerLayer then
      W.markerLayer:SetVisibility(markersOn and Utils.VIS_HIT_INVISIBLE or Utils.VIS_COLLAPSED)
    end
    if W.cardBorder then
      W.cardBorder:SetVisibility((markersOn and not WorldMapUI.panelCollapsed) and Utils.VIS_SELF_HIT_INVISIBLE or Utils.VIS_COLLAPSED)
    end
  end)

  if not markersOn then return end

  local cities = evalSnap.sortedCities or {}
  local selKey = ConfigState.state.selected_city_key
  if selKey == "" or not evalSnap.cityStats[selKey] then
    if evalSnap.trackedEval and evalSnap.trackedEval.entry.city then
      local tn = CityNodes.resolve(evalSnap.trackedEval.entry.city)
      if tn and evalSnap.cityStats[tn.key] then selKey = tn.key end
    end
    if (selKey == "" or not evalSnap.cityStats[selKey]) and #cities > 0 then
      selKey = cities[1].key
    end
    ConfigState.state.selected_city_key = selKey
  end

  -- 1. Map-Space City Badges on CT_Map (high-contrast cream + gold on dark plate, zero dark-on-dark <R>)
  local pinIdx = 0
  for _, cs in ipairs(cities) do
    local showThisCity = cs.isTrackedTarget or (filterMode == "all" and (cs.readyCount > 0 or cs.unmetCount > 0 or cs.activeCount > 0))
    if showThisCity and pinIdx < MAX_MAP_BADGES then
      pinIdx = pinIdx + 1
      local pin = W.pins[pinIdx]
      if pin and pin.slot then
        local n = cs.node
        local isSelected = (cs.key == selKey)
        local isFocus = cs.isTrackedTarget or isSelected
        local badgeStr = ""

        if cs.isTrackedTarget then
          local npcTail = (#cs.keyNPCList > 0) and (" · " .. Utils.escapeRich(Utils.stripCodes(cs.keyNPCList[1]))) or ""
          badgeStr = string.format("<Y>%s%s</>", Utils.escapeRich(n.name), npcTail)
        else
          local parts = {}
          if cs.urgentCount > 0 then parts[#parts + 1] = string.format("<Y>限%d</>", cs.urgentCount) end
          if cs.readyCount > 0  then parts[#parts + 1] = string.format("可接%d", cs.readyCount) end
          if cs.activeCount > 0 then parts[#parts + 1] = string.format("<Y>进行%d</>", cs.activeCount) end
          if #parts == 0 and cs.unmetCount > 0 then
            parts[#parts + 1] = string.format("待定%d", cs.unmetCount)
          end
          badgeStr = table.concat(parts, " ")
          if isFocus and #cs.keyNPCList > 0 then
            local maxN = math.min(2, #cs.keyNPCList)
            local ns = {}
            for k = 1, maxN do ns[#ns + 1] = Utils.escapeRich(Utils.stripCodes(cs.keyNPCList[k])) end
            badgeStr = badgeStr .. "\n<Y>" .. table.concat(ns, "、") .. "</>"
          end
        end

        if badgeStr ~= "" then
          Utils.setRichText(pin.txt, badgeStr)
          pcall(function()
            pin.trackIcon:SetVisibility(cs.isTrackedTarget and Utils.VIS_HIT_INVISIBLE or Utils.VIS_COLLAPSED)
            pin.iconBox:SetVisibility(cs.isTrackedTarget and Utils.VIS_HIT_INVISIBLE or Utils.VIS_COLLAPSED)
            pin.selImg:SetVisibility(isFocus and Utils.VIS_HIT_INVISIBLE or Utils.VIS_COLLAPSED)
            pin.slot:SetPosition({ X = n.x, Y = n.y + 12 })
            pin.root:SetVisibility(Utils.VIS_HIT_INVISIBLE)
          end)
        else
          pcall(function() pin.root:SetVisibility(Utils.VIS_COLLAPSED) end)
        end
      end
    end
  end

  for i = pinIdx + 1, MAX_MAP_BADGES do
    local pin = W.pins[i]
    if pin then pcall(function() pin.root:SetVisibility(Utils.VIS_COLLAPSED) end) end
  end

  if WorldMapUI.panelCollapsed then return end

  -- 2. Fixed Target & Tracked Quest Banner (目标 -> 追踪; always visible so card layout stays constant)
  if W.trackedBox and W.trackedTxt then
    if evalSnap.trackedEval then
      local te = evalSnap.trackedEval.entry
      local cleanTitle = Utils.cleanTitle(te.title or "", te.city)
      if cleanTitle == "" then cleanTitle = Utils.stripCodes(te.title or "") end
      local npcInfo = (te.trigger_npc and te.trigger_npc ~= "") and (" · " .. Utils.escapeRich(Utils.stripCodes(te.trigger_npc))) or ""
      Utils.setRichText(W.trackedTxt, string.format(
        "<Y>目标：</>%s%s\n<Y>追踪：</>%s",
        Utils.escapeRich(te.city or ""),
        npcInfo,
        Utils.escapeRich(cleanTitle)
      ))
    else
      Utils.setRichText(W.trackedTxt, "<Y>目标：</>未选择\n<Y>追踪：</>未追踪")
    end
    pcall(function() W.trackedBox:SetVisibility(Utils.VIS_HIT_INVISIBLE) end)
  end

  -- 3. City Pills 4x3 Grid (always high-contrast cream/gold text; unused slots stay VIS_HIDDEN to avoid reflow jumps)
  local totalCities = #cities
  local maxOffset = math.max(0, math.floor(math.max(0, totalCities - 1) / MAX_CITY_PILLS) * MAX_CITY_PILLS)
  if WorldMapUI.cityPageOffset > maxOffset then WorldMapUI.cityPageOffset = maxOffset end

  local curPage = math.floor(WorldMapUI.cityPageOffset / MAX_CITY_PILLS) + 1
  local totPages = math.max(1, math.ceil(totalCities / MAX_CITY_PILLS))
  local pageStr = (totalCities > MAX_CITY_PILLS) and string.format(" %d/%d", curPage, totPages) or ""
  local zoneTag = (isPad and WorldMapUI.navZone == "cities") and " [选城]" or ""
  Utils.setRichText(W.dirTitleTxt, string.format("<Y>待办城市 (%d)%s%s</>", totalCities, pageStr, zoneTag))
  Utils.setRichText(W.txtCityPrev, "＜")
  Utils.setRichText(W.txtCityNext, "＞")
  pcall(function()
    local multi = totalCities > MAX_CITY_PILLS
    if W.boxCityPrev then W.boxCityPrev:SetVisibility(multi and Utils.VIS_VISIBLE or Utils.VIS_COLLAPSED) end
    if W.boxCityNext then W.boxCityNext:SetVisibility(multi and Utils.VIS_VISIBLE or Utils.VIS_COLLAPSED) end
    if W.btnCityPrev then W.btnCityPrev:SetVisibility(multi and Utils.VIS_VISIBLE or Utils.VIS_COLLAPSED) end
    if W.btnCityNext then W.btnCityNext:SetVisibility(multi and Utils.VIS_VISIBLE or Utils.VIS_COLLAPSED) end
  end)

  local pageCityCnt = math.max(0, math.min(MAX_CITY_PILLS, totalCities - WorldMapUI.cityPageOffset))
  local visibleRows = math.max(1, math.min(4, math.ceil(pageCityCnt / 3)))
  pcall(function()
    if W.cityGridWrap then W.cityGridWrap:SetHeightOverride(visibleRows * 38.0) end
    for r = 1, 4 do
      local rowBox = W.cityGridRows and W.cityGridRows[r]
      if rowBox then
        rowBox:SetVisibility((r <= visibleRows) and Utils.VIS_SELF_HIT_INVISIBLE or Utils.VIS_COLLAPSED)
      end
    end
  end)

  for i = 1, MAX_CITY_PILLS do
    local pill = W.cityPills[i]
    if pill then
      local cs = cities[WorldMapUI.cityPageOffset + i]
      if cs then
        pill.cityKey = cs.key
        local cnt = cs.readyCount + cs.unmetCount + cs.activeCount
        local isSelCity = (cs.key == selKey)
        local shortCity = Utils.escapeRich(Utils.utf8Trunc(cs.node.name, 4))
        local label
        if cs.isTrackedTarget or isSelCity then
          label = string.format("<Y>%s(%d)</>", shortCity, cnt)
        elseif cs.urgentCount > 0 then
          label = string.format("%s<Y>(%d!)</>", shortCity, cnt)
        else
          label = string.format("%s(%d)", shortCity, cnt)
        end
        Utils.setRichText(pill.txt, label)
        pcall(function()
          pill.selImg:SetVisibility(isSelCity and Utils.VIS_HIT_INVISIBLE or Utils.VIS_COLLAPSED)
          pill.root:SetVisibility(Utils.VIS_VISIBLE)
        end)
      else
        pill.cityKey = ""
        pcall(function() pill.root:SetVisibility(Utils.VIS_HIDDEN) end)
      end
    end
  end

  -- 4. Selected City Detail & Full-Width Quest Rows
  local selCS = selKey ~= "" and evalSnap.cityStats[selKey] or nil
  if selCS then
    local statParts = {}
    if selCS.readyCount > 0  then statParts[#statParts + 1] = string.format("可接 %d", selCS.readyCount) end
    if selCS.unmetCount > 0  then statParts[#statParts + 1] = string.format("<Y>待定 %d</>", selCS.unmetCount) end
    if selCS.activeCount > 0 then statParts[#statParts + 1] = string.format("<Y>进行 %d</>", selCS.activeCount) end
    local questFocusTag = (isPad and WorldMapUI.navZone == "quests") and "  <Y>[选任务]</>" or ""
    local headStr = string.format("<Y>%s</>   %s%s", Utils.escapeRich(selCS.node.name), table.concat(statParts, " · "), questFocusTag)
    if #selCS.keyNPCList > 0 then
      local cleanNpcs = {}
      for idx = 1, math.min(3, #selCS.keyNPCList) do
        cleanNpcs[#cleanNpcs + 1] = Utils.stripCodes(selCS.keyNPCList[idx])
      end
      headStr = headStr .. "\nNPC：" .. Utils.escapeRich(Utils.utf8Trunc(table.concat(cleanNpcs, "、"), 17))
    end
    Utils.setRichText(W.selCityTxt, headStr)

    local numEntries = #selCS.entries
    if WorldMapUI.selectedQuestIdx > numEntries then
      WorldMapUI.selectedQuestIdx = math.max(1, numEntries)
    elseif WorldMapUI.selectedQuestIdx < 1 then
      WorldMapUI.selectedQuestIdx = 1
    end

    for i = 1, MAX_CITY_QUEST_ROWS do
      local qRow = W.questRows[i]
      if qRow then
        local ev = selCS.entries[i]
        if ev then
          local e = ev.entry
          qRow.entryId = e.id
          local stTag = "可接"
          if ev.status == "active_native" or ev.status == "active_hidden" then stTag = "<Y>进行</>"
          elseif ev.status == "unmet_cond" then stTag = "<Y>待定</>"
          elseif ev.status == "need_prereq" then stTag = "前置" end
          local dlMark = ev.hasDeadline and "<Y>限·</>" or ""
          local trkMark = ConfigState.isTracked(e.id) and "<Y>◎ </>" or ""
          local qTitle = Utils.cleanTitle(e.title or "", selCS.node.name)
          if qTitle == "" then qTitle = Utils.stripCodes(e.title or "") end
          local npcPart = (e.trigger_npc and e.trigger_npc ~= "") and (" · " .. Utils.escapeRich(Utils.stripCodes(e.trigger_npc))) or ""
          Utils.setRichText(qRow.txt, string.format("%s%s%s  %s%s",
            trkMark, dlMark, stTag, Utils.escapeRich(qTitle), npcPart))
          local isFocusedQuest = (isPad and WorldMapUI.navZone == "quests" and i == WorldMapUI.selectedQuestIdx)
          local showSel = isFocusedQuest or ConfigState.isTracked(e.id)
          pcall(function()
            qRow.selImg:SetVisibility(showSel and Utils.VIS_HIT_INVISIBLE or Utils.VIS_COLLAPSED)
            qRow.root:SetVisibility(Utils.VIS_VISIBLE)
          end)
        else
          qRow.entryId = ""
          pcall(function() qRow.root:SetVisibility(Utils.VIS_COLLAPSED) end)
        end
      end
    end

    if W.questDetailTxt then
      local detailEv = selCS.entries[WorldMapUI.selectedQuestIdx] or selCS.entries[1]
      if detailEv and detailEv.entry then
        local detId = detailEv.entry.id or ""
        if WorldMapUI.lastDetailId ~= detId then
          WorldMapUI.lastDetailId = detId
          pcall(function()
            if W.questDetailScroll then W.questDetailScroll:SetScrollOffset(0) end
          end)
        end
        Utils.setRichText(W.questDetailTxt, formatWorldMapDetail(detailEv, selCS.node.name, questDB))
        pcall(function()
          if W.questDetailBox then W.questDetailBox:SetVisibility(Utils.VIS_SELF_HIT_INVISIBLE) end
        end)
      else
        WorldMapUI.lastDetailId = ""
        Utils.setRichText(W.questDetailTxt, "")
        pcall(function()
          if W.questDetailScroll then W.questDetailScroll:SetScrollOffset(0) end
          if W.questDetailBox then W.questDetailBox:SetVisibility(Utils.VIS_SELF_HIT_INVISIBLE) end
        end)
      end
    end
  else
    Utils.setRichText(W.selCityTxt, "暂无待办城市")
    for i = 1, MAX_CITY_QUEST_ROWS do
      if W.questRows[i] then
        W.questRows[i].entryId = ""
        pcall(function() W.questRows[i].root:SetVisibility(Utils.VIS_COLLAPSED) end)
      end
    end
    WorldMapUI.lastDetailId = ""
    Utils.setRichText(W.questDetailTxt, "")
    pcall(function()
      if W.questDetailScroll then W.questDetailScroll:SetScrollOffset(0) end
      if W.questDetailBox then W.questDetailBox:SetVisibility(Utils.VIS_SELF_HIT_INVISIBLE) end
    end)
  end

  if W.padHintTxt then
    local hintNode = W.padHintBox or W.padHintTxt
    if isPad then
      local hintStr
      if WorldMapUI.navZone == "quests" then
        local numEntries = selCS and math.min(#(selCS.entries or {}), MAX_CITY_QUEST_ROWS) or 0
        if numEntries <= 1 then
          hintStr = "<Y>十字键</>滑说明  <Y>A</>追踪  <Y>B</>返  <Y>RS</>折"
        else
          hintStr = "<Y>上下</>选  <Y>左右</>滑说明  <Y>A</>追  <Y>B</>返  <Y>RS</>折"
        end
      else
        hintStr = "<Y>十字键</>选城  <Y>A</>任务  <Y>X</>筛  <Y>RS</>折  <Y>B</>关"
      end
      Utils.setRichText(W.padHintTxt, hintStr)
      pcall(function()
        W.padHintTxt:SetVisibility(Utils.VIS_HIT_INVISIBLE)
        hintNode:SetVisibility(Utils.VIS_HIT_INVISIBLE)
      end)
    else
      pcall(function()
        W.padHintTxt:SetVisibility(Utils.VIS_COLLAPSED)
        hintNode:SetVisibility(Utils.VIS_COLLAPSED)
      end)
    end
  end
end

local function pollMapInteractions(questDB)
  local W = WorldMapUI.widgets
  local bs = WorldMapUI.btnStates
  if not W then return end

  if Utils.pollButtonClick(W.btnToggle, bs, "mapToggle") then
    ConfigState.toggleMapMarkers()
    Evaluator.refresh(questDB, true)
    return
  end
  if Utils.pollButtonClick(W.btnMode, bs, "mapMode") then
    ConfigState.toggleMapFilterMode()
    WorldMapUI.selectedQuestIdx = 1
    Evaluator.refresh(questDB, true)
    return
  end
  if Utils.pollButtonClick(W.btnFold, bs, "mapFold") then
    WorldMapUI.panelCollapsed = not WorldMapUI.panelCollapsed
    return
  end

  if not ConfigState.state.map_markers_on or WorldMapUI.panelCollapsed then return end

  if Utils.pollButtonClick(W.btnCityPrev, bs, "cityPrev") then
    WorldMapUI.cityPageOffset = math.max(0, WorldMapUI.cityPageOffset - MAX_CITY_PILLS)
    WorldMapUI.navZone = "cities"
    return
  end
  if Utils.pollButtonClick(W.btnCityNext, bs, "cityNext") then
    WorldMapUI.cityPageOffset = WorldMapUI.cityPageOffset + MAX_CITY_PILLS
    WorldMapUI.navZone = "cities"
    return
  end

  for i = 1, MAX_CITY_PILLS do
    local pill = W.cityPills[i]
    if pill and pill.cityKey ~= "" and Utils.pollButtonClick(pill.btn, bs, "cityPill_" .. i) then
      ConfigState.setSelectedCity(pill.cityKey)
      WorldMapUI.selectedQuestIdx = 1
      WorldMapUI.navZone = "cities"
      pcall(function() if W.cityScroll then W.cityScroll:SetScrollOffset(0) end end)
      return
    end
  end

  for i = 1, MAX_CITY_QUEST_ROWS do
    local qRow = W.questRows[i]
    if qRow and qRow.entryId ~= "" and Utils.pollButtonClick(qRow.btn, bs, "cityQuest_" .. i) then
      WorldMapUI.selectedQuestIdx = i
      WorldMapUI.navZone = "quests"
      ConfigState.setTracked(qRow.entryId)
      Evaluator.refresh(questDB, true)
      return
    end
  end
end

local function syncCityPage(cities, cityKey)
  if not (cities and cityKey and cityKey ~= "") then return end
  for idx, cs in ipairs(cities) do
    if cs.key == cityKey then
      WorldMapUI.cityPageOffset = math.floor((idx - 1) / MAX_CITY_PILLS) * MAX_CITY_PILLS
      return idx
    end
  end
  return nil
end

local function selectCityAt(cities, newIdx, W, targetZone)
  if not (cities and cities[newIdx]) then return end
  local prevKey = ConfigState.state.selected_city_key
  if prevKey and prevKey ~= "" and WorldMapUI.selectedQuestIdx >= 1 then
    WorldMapUI.questIdxByCity[prevKey] = WorldMapUI.selectedQuestIdx
  end
  local newKey = cities[newIdx].key
  ConfigState.setSelectedCity(newKey)
  WorldMapUI.cityPageOffset = math.floor((newIdx - 1) / MAX_CITY_PILLS) * MAX_CITY_PILLS
  local numNew = math.min(#(cities[newIdx].entries or {}), MAX_CITY_QUEST_ROWS)
  local savedIdx = WorldMapUI.questIdxByCity[newKey] or 1
  WorldMapUI.selectedQuestIdx = math.max(1, math.min(math.max(1, numNew), savedIdx))
  WorldMapUI.lastDetailId = ""
  if targetZone then WorldMapUI.navZone = targetZone end
  pcall(function()
    if W.cityScroll then W.cityScroll:SetScrollOffset(0) end
    if W.questDetailScroll then W.questDetailScroll:SetScrollOffset(0) end
  end)
end

-- Native 2D Gamepad Controls for World Map:
-- "cities" mode: D-Pad navigates strictly within the 4x3 city grid (across pages at edges), A enters quest list, B closes map natively; LB/RB stay free for native map.
-- "quests" mode: D-Pad Up/Down navigates strictly within the selected city's quest list, A tracks, B returns to "cities".
-- RS toggles sidebar collapse (leaving Y free for WanderingSword-GamepadMod teleport popup); sticks remain free for native map control; D-Pad scrolls detail.
local function pollMapGamepad(evalSnap, questDB, activeView)
  local W = WorldMapUI.widgets
  if not W then
    WorldMapUI.isGamepad = false
    return
  end

  local nowClock = os.clock()
  local isPad = Gamepad.poll(nowClock, activeView, { channel = "map", noLeftStickNav = true })
  WorldMapUI.isGamepad = isPad
  if not isPad then
    clearBGuardState()
    return
  end

  if WorldMapUI.bGuardNeedRelease and (not Gamepad.held(Gamepad.KEY.B)) and (not Gamepad.isRawKeyDown(Gamepad.KEY.B)) then
    WorldMapUI.bGuardNeedRelease = false
  end

  -- While focus is diverted outside WorldMapView in "quests", handle View (OpenWorldmap) directly so 1st press closes map
  if WorldMapUI._focusDiverted and Gamepad.justPressed(Gamepad.KEY.VIEW) then
    clearBGuardState()
    setCloseBlocked(false, nil)
    local vm = nil
    pcall(function() vm = activeView:GetNeoUIVM() end)
    if Utils.live(vm) and vm.Hide then
      pcall(function() vm:Hide() end)
    end
    return
  end

  if Gamepad.justPressed(Gamepad.KEY.LS) then
    ConfigState.toggleMapMarkers()
    if not ConfigState.state.map_markers_on then
      clearBGuardState()
    end
    Evaluator.refresh(questDB, true)
    return
  end
  -- Use RS (Right Thumbstick Press) for panel fold/expand so Y stays 100% free for WanderingSword-GamepadMod teleport popup
  if Gamepad.justPressed(Gamepad.KEY.RS) then
    WorldMapUI.panelCollapsed = not WorldMapUI.panelCollapsed
    if WorldMapUI.panelCollapsed then
      clearBGuardState()
    end
    return
  end

  if not ConfigState.state.map_markers_on or WorldMapUI.panelCollapsed then return end

  if Gamepad.justPressed(Gamepad.KEY.X) then
    ConfigState.toggleMapFilterMode()
    WorldMapUI.selectedQuestIdx = 1
    WorldMapUI.lastDetailId = ""
    clearBGuardState()
    local nextSnap = Evaluator.refresh(questDB, true)
    if nextSnap then
      syncCityPage(nextSnap.sortedCities, ConfigState.state.selected_city_key)
    end
    return
  end

  local cities = evalSnap.sortedCities or {}
  local numCities = #cities
  local curCityIdx = 1
  if numCities > 0 then
    local selKey = ConfigState.state.selected_city_key
    for i, cs in ipairs(cities) do
      if cs.key == selKey then curCityIdx = i; break end
    end
  end

  local selKey = ConfigState.state.selected_city_key
  local selCS = (selKey ~= "" and evalSnap.cityStats[selKey]) or nil
  local entries = selCS and selCS.entries or {}
  local numEntries = math.min(#entries, MAX_CITY_QUEST_ROWS)

  -- World Map: both Left & Right Sticks stay 100% free for native map control; only D-Pad scrolls quest explanation.
  local scrollTarget = W.questDetailScroll or W.cityScroll

  if WorldMapUI.navZone == "quests" and numEntries == 0 then
    WorldMapUI.navZone = "cities"
  end

  if WorldMapUI.navZone == "cities" then
    if numCities > 0 then
      if Gamepad.repeated(Gamepad.KEY.LEFT) then
        selectCityAt(cities, (curCityIdx > 1) and (curCityIdx - 1) or numCities, W)
        return
      elseif Gamepad.repeated(Gamepad.KEY.RIGHT) then
        selectCityAt(cities, (curCityIdx < numCities) and (curCityIdx + 1) or 1, W)
        return
      elseif Gamepad.repeated(Gamepad.KEY.DOWN) then
        local pageStart = WorldMapUI.cityPageOffset + 1
        local pageEnd = math.min(numCities, WorldMapUI.cityPageOffset + MAX_CITY_PILLS)
        local curRow = math.floor((curCityIdx - pageStart) / 3)
        local maxRow = math.floor((pageEnd - pageStart) / 3)
        if curCityIdx + 3 <= pageEnd then
          selectCityAt(cities, curCityIdx + 3, W)
          return
        elseif curRow < maxRow then
          selectCityAt(cities, pageEnd, W)
          return
        elseif pageEnd < numCities then
          selectCityAt(cities, math.min(numCities, curCityIdx + 3), W)
          return
        end
        return
      elseif Gamepad.repeated(Gamepad.KEY.UP) then
        local pageStart = WorldMapUI.cityPageOffset + 1
        if curCityIdx - 3 >= pageStart then
          selectCityAt(cities, curCityIdx - 3, W)
          return
        elseif WorldMapUI.cityPageOffset >= MAX_CITY_PILLS then
          selectCityAt(cities, math.max(1, curCityIdx - 3), W)
          return
        end
        return
      end
    end

    if Gamepad.justPressed(Gamepad.KEY.A) and numEntries > 0 then
      WorldMapUI.navZone = "quests"
      local restoredIdx = WorldMapUI.questIdxByCity[selKey] or 1
      WorldMapUI.selectedQuestIdx = math.max(1, math.min(numEntries, restoredIdx))
      WorldMapUI.lastDetailId = ""
      local targetRow = W.questRows[WorldMapUI.selectedQuestIdx]
      if WorldMapUI.selectedQuestIdx == 1 then
        pcall(function() if W.cityScroll then W.cityScroll:SetScrollOffset(0) end end)
      elseif targetRow then
        Gamepad.scrollRowIntoView(W.cityScroll, targetRow.root, WorldMapUI.selectedQuestIdx, 42, 88)
      end
      pcall(function() if W.questDetailScroll then W.questDetailScroll:SetScrollOffset(0) end end)
      return
    end
  else
    -- WorldMapUI.navZone == "quests": strictly confined to the selected city's quest list; B returns to "cities".
    if Gamepad.justPressed(Gamepad.KEY.B) then
      if selKey ~= "" then
        WorldMapUI.questIdxByCity[selKey] = WorldMapUI.selectedQuestIdx
      end
      WorldMapUI.navZone = "cities"
      WorldMapUI.bGuardNeedRelease = true
      return
    elseif Gamepad.repeated(Gamepad.KEY.UP) then
      if numEntries <= 1 then
        if scrollTarget then Gamepad.scrollBy(scrollTarget, -26.0) end
      elseif WorldMapUI.selectedQuestIdx > 1 then
        WorldMapUI.selectedQuestIdx = WorldMapUI.selectedQuestIdx - 1
        if selKey ~= "" then WorldMapUI.questIdxByCity[selKey] = WorldMapUI.selectedQuestIdx end
        local targetRow = W.questRows[WorldMapUI.selectedQuestIdx]
        if targetRow then
          Gamepad.scrollRowIntoView(W.cityScroll, targetRow.root, WorldMapUI.selectedQuestIdx, 42, 88)
        end
      end
      return
    elseif Gamepad.repeated(Gamepad.KEY.DOWN) then
      if numEntries <= 1 then
        if scrollTarget then Gamepad.scrollBy(scrollTarget, 26.0) end
      elseif WorldMapUI.selectedQuestIdx < numEntries then
        WorldMapUI.selectedQuestIdx = WorldMapUI.selectedQuestIdx + 1
        if selKey ~= "" then WorldMapUI.questIdxByCity[selKey] = WorldMapUI.selectedQuestIdx end
        local targetRow = W.questRows[WorldMapUI.selectedQuestIdx]
        if targetRow then
          Gamepad.scrollRowIntoView(W.cityScroll, targetRow.root, WorldMapUI.selectedQuestIdx, 42, 88)
        end
      end
      return
    elseif Gamepad.repeated(Gamepad.KEY.LEFT) then
      if scrollTarget then Gamepad.scrollBy(scrollTarget, -26.0) end
      return
    elseif Gamepad.repeated(Gamepad.KEY.RIGHT) then
      if scrollTarget then Gamepad.scrollBy(scrollTarget, 26.0) end
      return
    elseif Gamepad.justPressed(Gamepad.KEY.A) then
      local ev = entries[WorldMapUI.selectedQuestIdx]
      if ev and ev.entry then
        ConfigState.setTracked(ev.entry.id)
        local nextSnap = Evaluator.refresh(questDB, true)
        if nextSnap then
          syncCityPage(nextSnap.sortedCities, selKey)
        end
        return
      end
    end
  end
end

function WorldMapUI.reset()
  setCloseBlocked(false, nil)
  destroyFocusTrap()
  local W = WorldMapUI.widgets
  if W then
    for _, w in ipairs({ W.markerLayer, W.uiRoot }) do
      if Utils.live(w) then pcall(function() w:RemoveFromParent() end) end
    end
  end
  WorldMapUI.view = nil
  WorldMapUI.viewAddr = 0
  WorldMapUI.widgets = nil
  WorldMapUI.btnStates = {}
  WorldMapUI.selectedQuestIdx = 1
  WorldMapUI.lastDetailId = ""
  WorldMapUI.isGamepad = false
  WorldMapUI._wasMapShown = false
  WorldMapUI._bagUiBlocked = false
  WorldMapUI.focusTrapHost = nil
  WorldMapUI.focusTrapBtn = nil
  WorldMapUI._focusDiverted = false
  clearBGuardState()
  Utils.clearTextCache()
  Gamepad.clearCache()
end

function WorldMapUI.retire()
  setCloseBlocked(false, nil)
  destroyFocusTrap()
  local W = WorldMapUI.widgets
  if W then
    for _, w in ipairs({ W.markerLayer, W.uiRoot }) do
      if Utils.live(w) then pcall(function() w:RemoveFromParent() end) end
    end
  end
  WorldMapUI.reset()
end

function WorldMapUI.onHotkeyToggle(questDB)
  ConfigState.toggleMapMarkers()
  Evaluator.refresh(questDB, true)
end

local function ensureMapHideHook()
  if WorldMapUI._hideHooked then return end
  WorldMapUI._hideHooked = true
  if not RegisterHook then return end
  pcall(RegisterHook, "/Script/NeoUI.NeoUIContainerVisualBase:EVT_VisualHide", function(selfObj)
    pcall(function()
      local target = (selfObj and selfObj.get) and selfObj:get() or selfObj
      if not Utils.live(WorldMapUI.view) or not Utils.live(target) then return end
      if target:GetAddress() ~= WorldMapUI.view:GetAddress() then return end
      setCloseBlocked(false, nil)
      clearBGuardState()
    end)
  end)
end

function WorldMapUI.tick(questDB)
  ensureMapHideHook()
  local nowClock = os.clock()
  local activeView = WorldMapUI.view
  if not isMapViewShown(activeView, {}) then
    activeView = nil
    WorldMapUI.view = nil
    local memo = {}
    for _, cand in ipairs(FindAllOf("JHNeoUIWorldMapViewBase") or {}) do
      if Utils.live(cand) and isMapViewShown(cand, memo) then
        activeView = cand
        break
      end
    end
    if not activeView then
      setCloseBlocked(false, nil)
      WorldMapUI._wasMapShown = false
      WorldMapUI.isGamepad = false
      clearBGuardState()
      return
    end
    WorldMapUI.view = activeView
    WorldMapUI.navZone = "cities"
  end

  local justOpened = false
  if not WorldMapUI._wasMapShown then
    WorldMapUI.navZone = "cities"
    WorldMapUI._wasMapShown = true
    justOpened = true
  end

  local addr = activeView:GetAddress()
  if addr ~= WorldMapUI.viewAddr or not WorldMapUI.widgets or not Utils.live(WorldMapUI.widgets.uiRoot) then
    WorldMapUI.viewAddr = addr
    WorldMapUI.btnStates = {}
    WorldMapUI.widgets = buildWorldMapUI(activeView)
    if WorldMapUI.widgets then
      Utils.log("Attached World Map City & NPC Markers to " .. activeView:GetClass():GetFName():ToString())
    end
  end

  if not WorldMapUI.widgets then
    setCloseBlocked(false, activeView)
    return
  end

  -- Courier Station fast-travel mode uses its own full left-side UI & gamepad scheme; yield cleanly
  if isCourierStationMode(activeView) then
    setCloseBlocked(false, activeView)
    pcall(function()
      if WorldMapUI.widgets.uiRoot then WorldMapUI.widgets.uiRoot:SetVisibility(Utils.VIS_COLLAPSED) end
      if WorldMapUI.widgets.markerLayer then WorldMapUI.widgets.markerLayer:SetVisibility(Utils.VIS_COLLAPSED) end
    end)
    WorldMapUI.isGamepad = false
    clearBGuardState()
    return
  else
    pcall(function()
      if WorldMapUI.widgets.uiRoot then WorldMapUI.widgets.uiRoot:SetVisibility(Utils.VIS_SELF_HIT_INVISIBLE) end
    end)
  end

  local evalSnap = Evaluator.refresh(questDB, false)
  if not evalSnap then
    setCloseBlocked(false, activeView)
    return
  end

  if justOpened then
    local cities = evalSnap.sortedCities or {}
    local curTrk = ConfigState.state.tracked_id or ""
    if curTrk ~= "" and curTrk ~= WorldMapUI._lastAutoTrackId and evalSnap.trackedEval then
      WorldMapUI._lastAutoTrackId = curTrk
      local tn = evalSnap.trackedEval.entry and CityNodes.resolve(evalSnap.trackedEval.entry.city)
      if tn and evalSnap.cityStats[tn.key] then
        ConfigState.setSelectedCity(tn.key)
      end
    end
    local sel = ConfigState.state.selected_city_key
    if (sel == "" or not evalSnap.cityStats[sel]) and #cities > 0 then
      ConfigState.setSelectedCity(cities[1].key)
      sel = cities[1].key
    end
    syncCityPage(cities, sel)
  end

  pollMapInteractions(questDB)
  pollMapGamepad(evalSnap, questDB, activeView)
  if not isMapViewShown(activeView, {}) then
    setCloseBlocked(false, nil)
    WorldMapUI.view = nil
    WorldMapUI._wasMapShown = false
    WorldMapUI.isGamepad = false
    clearBGuardState()
    return
  end

  local viewDown = Gamepad.isRawKeyDown(Gamepad.KEY.VIEW)
  local sidebarShown = ConfigState.state.map_markers_on and (not WorldMapUI.panelCollapsed)
  local inBGuard = (WorldMapUI.bGuardNeedRelease == true)
  local wantBlock = WorldMapUI.isGamepad and sidebarShown and (not viewDown) and (WorldMapUI.navZone == "quests" or inBGuard)
  setCloseBlocked(wantBlock, activeView)

  updateMapPinsAndPanel(evalSnap, questDB)
end

return WorldMapUI

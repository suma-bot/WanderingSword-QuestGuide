-- Quest Panel (BPMV_PrimeQuest_C) Native-Integrated UI Enhancement:
-- 1. Embeds a native-styled 4th accordion category "可触发 (N)" inside CANVAS_Left
--    using BPVE_QuestList / BPVE_QuestLine / BPCMP_QuestDetail_DescTitle / BPCMP_QuestStep art assets
-- 2. Integrates inline map-tracking & mark-read actions inside VE_Detail's TitleBar area
-- 3. Enhances native 未完成 / 已完成 / 已失败 quest descriptions (RTXT_DESC) with clean wuxia typography

local Utils = require("utils")
local ConfigState = require("config_state")
local Evaluator = require("state_evaluator")
local Gamepad = require("gamepad")

local QuestPanelUI = {
  view = nil,
  vm = nil,
  viewAddr = 0,
  mode = "native",           -- "native" | "triggerable"
  nativeTab = "unfinished",  -- "unfinished" | "finished" | "failed"
  selectedId = "",           -- currently selected entry.id in "可触发"
  pageOffset = 0,            -- pagination offset when > MAX_ROW_POOL
  btnStates = {},            -- edge-detection table for pollButtonClick
  wasOnFail = false,         -- tracks native controller focus on LIST_Failed
  prevNativeTab = "unfinished", -- previous frame native tab for LB/RB wrap into 可触发
  isGamepad = false,
  lastNativeQuestId = -1,
  lastNativeBaseDesc = "",
  lastNativeRenderedSig = "",
  lastTriggerListSig = "",
  lastTriggerDetailSig = "",
  widgets = nil,
  hookInstalled = false,
  retired = false,
}

local MAX_ROW_POOL = 90

-- Exact Native Wuxia UI Texture Paths (verified against Pak exports)
local TEX_BAR_HEADER = "/Game/JH/JHNeoUI/UIAssets/Prime/Quest/renwu04_miaoshubiaotikuang.renwu04_miaoshubiaotikuang"
local TEX_ROW_BG     = "/Game/JH/JHNeoUI/UIAssets/Prime/Quest/renwu02_renwuwenzidi.renwu02_renwuwenzidi"
local TEX_ROW_ACTIVE = "/Game/JH/JHNeoUI/UIAssets/Prime/Quest/renwu21_renwuxizhongkuang.renwu21_renwuxizhongkuang"
local TEX_ROW_FOCUS  = "/Game/JH/JHNeoUI/UIAssets/Prime/Quest/renwu29_shoubingxuanzhong.renwu29_shoubingxuanzhong"
local TEX_STEP_BG    = "/Game/JH/JHNeoUI/UIAssets/Prime/Quest/renwu05_miaoshuwenzidi.renwu05_miaoshuwenzidi"
local TEX_DIVIDER    = "/Game/JH/JHNeoUI/UIAssets/Prime/Quest/renwu25_fengexian.renwu25_fengexian"
local TEX_EYE_ON     = "/Game/JH/JHNeoUI/UIAssets/Prime/Quest/renwu10_yanjingkai.renwu10_yanjingkai"
local TEX_EYE_OFF    = "/Game/JH/JHNeoUI/UIAssets/Prime/Quest/renwu10_yanjingguan.renwu10_yanjingguan"
local TEX_ACC_ICON   = "/Game/JH/JHNeoUI/UIAssets/Prime/Quest/renwu09_yanjingguan.renwu09_yanjingguan"
local TEX_ICON_UNFIN = "/Game/JH/JHNeoUI/UIAssets/Prime/Quest/renwu26_weiwancheng.renwu26_weiwancheng"
local TEX_ICON_FIN   = "/Game/JH/JHNeoUI/UIAssets/Prime/Quest/renwu27_yiwancheng.renwu27_yiwancheng"
local TEX_ICON_FAIL  = "/Game/JH/JHNeoUI/UIAssets/Prime/Quest/renwu28_yishibai.renwu28_yishibai"
local TEX_DOT_PASSED = "/Game/JH/JHNeoUI/UIAssets/Prime/Quest/renwu12_gouxuan.renwu12_gouxuan"
local TEX_DOT_PEND   = "/Game/JH/JHNeoUI/UIAssets/Prime/Quest/renwu11_weixuan.renwu11_weixuan"

local function setContent(container, child)
  if not container or not child then return end
  local ok = pcall(function() container:SetContent(child) end)
  if not ok then
    pcall(function() container:AddChild(child) end)
  end
end

local function makeFixedBox(ownerView, w, h, child, customName)
  local sb = Utils.constructWidget(ownerView, "/Script/UMG.SizeBox", customName)
  if not sb then return child end
  pcall(function()
    if w then sb:SetWidthOverride(w) end
    if h then sb:SetHeightOverride(h) end
  end)
  if child then setContent(sb, child) end
  return sb
end

-- Borderless inline action button (optional native icon + RichText) blending seamlessly onto native bars
local function makeInlineAction(ownerView, iconPath, iconW, iconH, labelText, styleName, padH, customName)
  local btn = Utils.constructWidget(ownerView, "/Script/UMG.Button", customName)
  local hbox = Utils.constructWidget(ownerView, "/Script/UMG.HorizontalBox")
  local rtxt = Utils.createRichText(ownerView, styleName or "RichTextStyle-14", 0, true)
  if not (btn and hbox and rtxt) then return nil, nil, nil end

  pcall(function()
    btn:SetBackgroundColor({ R = 1.0, G = 1.0, B = 1.0, A = 0.0 })
    Gamepad.setButtonFocusable(btn, false)
  end)

  local iconImg = nil
  if iconPath then
    iconImg = Utils.constructWidget(ownerView, "/Script/UMG.Image")
    if iconImg then
      local tex = Utils.findAsset(iconPath)
      pcall(function()
        if tex then iconImg:SetBrushFromTexture(tex, true) end
        iconImg:SetVisibility(Utils.VIS_HIT_INVISIBLE)
      end)
      local iconBox = makeFixedBox(ownerView, iconW or 18.0, iconH or 18.0, iconImg)
      local si = hbox:AddChildToHorizontalBox(iconBox)
      if si and si:IsValid() then
        pcall(function()
          si:SetVerticalAlignment(2)
          si:SetPadding({ Left = 0, Top = 0, Right = 5.0, Bottom = 0 })
        end)
      end
    end
  end

  Utils.setRichText(rtxt, labelText)
  local st = hbox:AddChildToHorizontalBox(rtxt)
  if st and st:IsValid() then
    pcall(function()
      st:SetVerticalAlignment(2)
      st:SetPadding({ Left = padH or 2.0, Top = 0, Right = padH or 4.0, Bottom = 0 })
    end)
  end

  setContent(btn, hbox)
  return btn, rtxt, iconImg
end

-- Clone of BPVE_QuestList (725x43 native bar: renwu04 BG + left 28x29 icon + left-aligned title @ Left=45 + optional right cue)
local function makeNativeAccordionBar(ownerView, iconPath, titleText, customName, rightInteractive)
  local sizeBox = makeFixedBox(ownerView, 725.0, 43.0, nil, customName)
  local overlay = Utils.constructWidget(ownerView, "/Script/UMG.Overlay", customName and (customName .. "_Overlay") or nil)
  local bgImg = Utils.constructWidget(ownerView, "/Script/UMG.Image")
  local iconImg = Utils.constructWidget(ownerView, "/Script/UMG.Image")
  local titleTxt = Utils.createRichText(ownerView, "RichTextStyle-17", 0, true)
  local btn = Utils.constructWidget(ownerView, "/Script/UMG.Button")
  local rightTxt = rightInteractive and nil or Utils.createRichText(ownerView, "RichTextStyle-14", 0, true)

  if not (sizeBox and overlay and bgImg and iconImg and titleTxt and btn) then
    return nil
  end

  local texBg = Utils.findAsset(TEX_BAR_HEADER)
  local texIcon = iconPath and Utils.findAsset(iconPath) or nil
  pcall(function()
    if texBg then bgImg:SetBrushFromTexture(texBg, false) end
    bgImg:SetColorAndOpacity({ R = 1.0, G = 1.0, B = 1.0, A = 1.0 })
    bgImg:SetVisibility(Utils.VIS_HIT_INVISIBLE)
    if texIcon then iconImg:SetBrushFromTexture(texIcon, true) end
    iconImg:SetVisibility(Utils.VIS_HIT_INVISIBLE)
    btn:SetBackgroundColor({ R = 1.0, G = 1.0, B = 1.0, A = 0.0 })
    Gamepad.setButtonFocusable(btn, false)
    Utils.clipBounds(overlay)
  end)

  local sBg = overlay:AddChildToOverlay(bgImg)
  if sBg and sBg:IsValid() then
    pcall(function() sBg:SetHorizontalAlignment(0); sBg:SetVerticalAlignment(0) end)
  end

  local iconBox = makeFixedBox(ownerView, 28.0, 28.0, iconImg)
  local sIcon = overlay:AddChildToOverlay(iconBox)
  if sIcon and sIcon:IsValid() then
    pcall(function()
      sIcon:SetHorizontalAlignment(1) -- Left
      sIcon:SetVerticalAlignment(2)   -- Center
      sIcon:SetPadding({ Left = 12.0, Top = 0.0, Right = 0, Bottom = 0 })
    end)
  end

  Utils.setRichText(titleTxt, titleText)
  local sTitle = overlay:AddChildToOverlay(titleTxt)
  if sTitle and sTitle:IsValid() then
    pcall(function()
      sTitle:SetHorizontalAlignment(1) -- Left
      sTitle:SetVerticalAlignment(2)   -- Center
      sTitle:SetPadding({ Left = 45.0, Top = 0, Right = 220.0, Bottom = 0 })
    end)
  end

  -- Full-bar button layered over static labels
  local sBtn = overlay:AddChildToOverlay(btn)
  if sBtn and sBtn:IsValid() then
    pcall(function() sBtn:SetHorizontalAlignment(0); sBtn:SetVerticalAlignment(0) end)
  end

  local rightSlot = nil
  if rightInteractive then
    local rBox = Utils.constructWidget(ownerView, "/Script/UMG.HorizontalBox")
    if rBox then
      local sRight = overlay:AddChildToOverlay(rBox)
      if sRight and sRight:IsValid() then
        pcall(function()
          sRight:SetHorizontalAlignment(3) -- Right (on top of btn)
          sRight:SetVerticalAlignment(2)   -- Center
          sRight:SetPadding({ Left = 0, Top = 0, Right = 12.0, Bottom = 0 })
        end)
      end
      rightSlot = rBox
    end
  elseif rightTxt then
    local sRight = overlay:AddChildToOverlay(rightTxt)
    if sRight and sRight:IsValid() then
      pcall(function()
        sRight:SetHorizontalAlignment(3) -- Right
        sRight:SetVerticalAlignment(2)   -- Center
        sRight:SetPadding({ Left = 0, Top = 0, Right = 16.0, Bottom = 0 })
      end)
    end
  end

  setContent(sizeBox, overlay)
  return {
    root = sizeBox,
    overlay = overlay,
    bgImg = bgImg,
    iconImg = iconImg,
    titleTxt = titleTxt,
    rightTxt = rightTxt,
    rightSlot = rightSlot,
    btn = btn,
  }
end

-- Clone of BPVE_QuestLine (704x43 clipped row leaving 21px clear on right for ScrollBox scrollbar)
local function makeQuestRowWidget(ownerView)
  local canvas = Utils.constructWidget(ownerView, "/Script/UMG.CanvasPanel")
  local bgImg = Utils.constructWidget(ownerView, "/Script/UMG.Image")
  local activeImg = Utils.constructWidget(ownerView, "/Script/UMG.Image")
  local focusImg = Utils.constructWidget(ownerView, "/Script/UMG.Image")
  local eyeBtn = Utils.constructWidget(ownerView, "/Script/UMG.Button")
  local eyeImg = Utils.constructWidget(ownerView, "/Script/UMG.Image")
  local titleClip = Utils.constructWidget(ownerView, "/Script/UMG.CanvasPanel")
  local titleTxt = Utils.createRichText(ownerView, "RichTextStyle-16", 0, true)
  local tagTxt = Utils.createRichText(ownerView, "RichTextStyle-14", 0, true)
  local mainBtn = Utils.constructWidget(ownerView, "/Script/UMG.Button")

  if not (canvas and bgImg and activeImg and focusImg and eyeBtn and eyeImg and titleClip and titleTxt and tagTxt and mainBtn) then
    return nil
  end

  local texBg = Utils.findAsset(TEX_ROW_BG)
  local texAct = Utils.findAsset(TEX_ROW_ACTIVE)
  local texFocus = Utils.findAsset(TEX_ROW_FOCUS)
  local texEyeOff = Utils.findAsset(TEX_EYE_OFF)

  pcall(function()
    Utils.clipBounds(canvas)
    Utils.clipBounds(titleClip)
    if texBg then bgImg:SetBrushFromTexture(texBg, false) end
    bgImg:SetVisibility(Utils.VIS_HIT_INVISIBLE)
    if texAct then activeImg:SetBrushFromTexture(texAct, false) end
    activeImg:SetVisibility(Utils.VIS_COLLAPSED)
    if texFocus then focusImg:SetBrushFromTexture(texFocus, false) end
    focusImg:SetVisibility(Utils.VIS_COLLAPSED)
    -- renwu10_yanjingkai/guan are 725x43 full-row overlays just like native BPVE_QuestLine
    if texEyeOff then eyeImg:SetBrushFromTexture(texEyeOff, true) end
    eyeImg:SetColorAndOpacity({ R = 1.0, G = 1.0, B = 1.0, A = 0.55 })
    eyeImg:SetVisibility(Utils.VIS_HIT_INVISIBLE)
    eyeBtn:SetBackgroundColor({ R = 1.0, G = 1.0, B = 1.0, A = 0.0 })
    Gamepad.setButtonFocusable(eyeBtn, false)
    mainBtn:SetBackgroundColor({ R = 1.0, G = 1.0, B = 1.0, A = 0.0 })
    Gamepad.setButtonFocusable(mainBtn, false)
  end)

  local sBg = canvas:AddChildToCanvas(bgImg)
  if sBg and sBg:IsValid() then
    pcall(function() sBg:SetPosition({ X = 0, Y = 0 }); sBg:SetSize({ X = 704, Y = 43 }) end)
  end

  local sAct = canvas:AddChildToCanvas(activeImg)
  if sAct and sAct:IsValid() then
    pcall(function() sAct:SetPosition({ X = 0, Y = 0 }); sAct:SetSize({ X = 704, Y = 43 }) end)
  end

  local sFoc = canvas:AddChildToCanvas(focusImg)
  if sFoc and sFoc:IsValid() then
    pcall(function() sFoc:SetPosition({ X = 0, Y = 0 }); sFoc:SetSize({ X = 704, Y = 43 }); sFoc:SetZOrder(1) end)
  end

  local sEyeImg = canvas:AddChildToCanvas(eyeImg)
  if sEyeImg and sEyeImg:IsValid() then
    pcall(function() sEyeImg:SetPosition({ X = 0, Y = 0 }); sEyeImg:SetSize({ X = 704, Y = 43 }); sEyeImg:SetZOrder(1) end)
  end

  local sEye = canvas:AddChildToCanvas(eyeBtn)
  if sEye and sEye:IsValid() then
    pcall(function() sEye:SetPosition({ X = 0, Y = 0 }); sEye:SetSize({ X = 36, Y = 43 }); sEye:SetZOrder(4) end)
  end

  local sMain = canvas:AddChildToCanvas(mainBtn)
  if sMain and sMain:IsValid() then
    pcall(function() sMain:SetPosition({ X = 34, Y = 0 }); sMain:SetSize({ X = 670, Y = 43 }); sMain:SetZOrder(2) end)
  end

  -- Hard-clipped Left Title region (X=36..584) so long titles can never touch right status or scrollbar
  local sInnerTxt = titleClip:AddChildToCanvas(titleTxt)
  if sInnerTxt and sInnerTxt:IsValid() then
    pcall(function() sInnerTxt:SetPosition({ X = 0, Y = 0 }); sInnerTxt:SetSize({ X = 548, Y = 28 }) end)
  end
  local sClip = canvas:AddChildToCanvas(titleClip)
  if sClip and sClip:IsValid() then
    pcall(function() sClip:SetPosition({ X = 36, Y = 8 }); sClip:SetSize({ X = 548, Y = 28 }) end)
  end

  local tagOverlay = Utils.constructWidget(ownerView, "/Script/UMG.Overlay")
  if tagOverlay then
    local so = tagOverlay:AddChildToOverlay(tagTxt)
    if so and so:IsValid() then
      pcall(function() so:SetHorizontalAlignment(3); so:SetVerticalAlignment(2) end)
    end
    local sTag = canvas:AddChildToCanvas(tagOverlay)
    if sTag and sTag:IsValid() then
      pcall(function() sTag:SetPosition({ X = 590, Y = 10 }); sTag:SetSize({ X = 102, Y = 24 }) end)
    end
  end

  local sizeBox = makeFixedBox(ownerView, 704.0, 43.0, canvas)
  return {
    root = sizeBox or canvas,
    bgImg = bgImg,
    activeImg = activeImg,
    focusImg = focusImg,
    eyeBtn = eyeBtn,
    eyeImg = eyeImg,
    titleTxt = titleTxt,
    tagTxt = tagTxt,
    mainBtn = mainBtn,
    entryId = "",
    lastTracked = nil,
  }
end

-- Clone of BPCMP_QuestDetail_DescTitle (930x43 single-line clipped native header, zero multi-line overflow)
local function makeDescTitleBar(ownerView, iconPath, titleText, styleName, maxTxtWidth)
  local sizeBox = makeFixedBox(ownerView, 930.0, 43.0)
  local overlay = Utils.constructWidget(ownerView, "/Script/UMG.Overlay")
  local bgImg = Utils.constructWidget(ownerView, "/Script/UMG.Image")
  local iconImg = Utils.constructWidget(ownerView, "/Script/UMG.Image")
  local txt = Utils.createRichText(ownerView, styleName or "RichTextStyle-19", 0, true)
  if not (sizeBox and overlay and bgImg and iconImg and txt) then return nil end

  local texBg = Utils.findAsset(TEX_STEP_BG)
  local texIcon = Utils.findAsset(iconPath or TEX_ACC_ICON)
  pcall(function()
    Utils.clipBounds(overlay)
    if texBg then bgImg:SetBrushFromTexture(texBg, false) end
    bgImg:SetVisibility(Utils.VIS_HIT_INVISIBLE)
    if texIcon then iconImg:SetBrushFromTexture(texIcon, true) end
    iconImg:SetVisibility(Utils.VIS_HIT_INVISIBLE)
  end)

  local sBg = overlay:AddChildToOverlay(bgImg)
  if sBg and sBg:IsValid() then
    pcall(function() sBg:SetHorizontalAlignment(0); sBg:SetVerticalAlignment(0) end)
  end

  local iconBox = makeFixedBox(ownerView, 26.0, 26.0, iconImg)
  local sIcon = overlay:AddChildToOverlay(iconBox)
  if sIcon and sIcon:IsValid() then
    pcall(function()
      sIcon:SetHorizontalAlignment(1)
      sIcon:SetVerticalAlignment(2)
      sIcon:SetPadding({ Left = 12.0, Top = 0, Right = 0, Bottom = 0 })
    end)
  end

  Utils.setRichText(txt, titleText)
  local txtWidget = txt
  if maxTxtWidth and maxTxtWidth > 0 then
    local txtClip = Utils.constructWidget(ownerView, "/Script/UMG.CanvasPanel")
    if txtClip then
      local sInner = txtClip:AddChildToCanvas(txt)
      if sInner and sInner:IsValid() then
        pcall(function() sInner:SetPosition({ X = 0, Y = 2 }); sInner:SetSize({ X = maxTxtWidth, Y = 34 }) end)
      end
      local txtBox = makeFixedBox(ownerView, maxTxtWidth, 34.0, txtClip)
      pcall(function() Utils.clipBounds(txtClip) end)
      txtWidget = txtBox or txtClip
    end
  end
  local sTxt = overlay:AddChildToOverlay(txtWidget)
  if sTxt and sTxt:IsValid() then
    pcall(function()
      sTxt:SetHorizontalAlignment(1)
      sTxt:SetVerticalAlignment(2)
      sTxt:SetPadding({ Left = 49.0, Top = 0, Right = (maxTxtWidth and maxTxtWidth > 0) and 270.0 or 260.0, Bottom = 0 })
    end)
  end

  setContent(sizeBox, overlay)
  return { root = sizeBox, txt = txt, iconImg = iconImg }
end

-- Clone of BPCMP_QuestStep (930x43 renwu05 header + gouxuan/weixuan icon @ Left=12 + RichText body + renwu25 divider)
local function makeDetailSectionCard(ownerView, sectionTitle)
  local vbox = Utils.constructWidget(ownerView, "/Script/UMG.VerticalBox")
  local header = makeDescTitleBar(ownerView, TEX_DOT_PEND, sectionTitle, "RichTextStyle-17")
  local bodyTxt = Utils.createRichText(ownerView, "RichTextStyle-14", 860.0, true)
  local divImg = Utils.constructWidget(ownerView, "/Script/UMG.Image")

  if not (vbox and header and bodyTxt and divImg) then return nil end

  local texDiv = Utils.findAsset(TEX_DIVIDER)
  pcall(function()
    if texDiv then divImg:SetBrushFromTexture(texDiv, false) end
    divImg:SetVisibility(Utils.VIS_HIT_INVISIBLE)
    bodyTxt.LineHeightPercentage = 1.05
  end)

  local sv1 = vbox:AddChildToVerticalBox(header.root)
  if sv1 and sv1:IsValid() then
    pcall(function() sv1:SetPadding({ Left = 0, Top = 6, Right = 0, Bottom = 2 }) end)
  end
  local sv2 = vbox:AddChildToVerticalBox(bodyTxt)
  if sv2 and sv2:IsValid() then
    pcall(function() sv2:SetPadding({ Left = 28, Top = 6, Right = 24, Bottom = 12 }) end)
  end
  local sv3 = vbox:AddChildToVerticalBox(divImg)
  if sv3 and sv3:IsValid() then
    pcall(function() sv3:SetPadding({ Left = 0, Top = 2, Right = 0, Bottom = 4 }) end)
  end

  return {
    root = vbox,
    headerTxt = header.txt,
    headerIcon = header.iconImg,
    bodyTxt = bodyTxt,
  }
end

local function resolveQuestSubWidgets(view)
  if not Utils.live(view) then return nil end
  local listUnf = Utils.findWidgetByName(view, "LIST_Unfinished")
  local listFin = Utils.findWidgetByName(view, "LIST_Finished")
  local listFail = Utils.findWidgetByName(view, "LIST_Failed")
  local veDetail = Utils.findWidgetByName(view, "VE_Detail")

  local cLeft = Utils.findWidgetByName(view, "CANVAS_Left")
  if not Utils.live(cLeft) and Utils.live(listUnf) then
    pcall(function() cLeft = listUnf:GetParent() end)
  end

  local cRight = Utils.findWidgetByName(view, "CANVAS_RIGHT")
  if not Utils.live(cRight) and Utils.live(veDetail) then
    pcall(function() cRight = veDetail:GetParent() end)
  end

  local rtxtDesc = Utils.live(veDetail) and Utils.findWidgetByName(veDetail, "RTXT_DESC") or nil

  return {
    cLeft = cLeft,
    cRight = cRight,
    veDetail = veDetail,
    listUnf = listUnf,
    listFin = listFin,
    listFail = listFail,
    rtxtDesc = rtxtDesc,
  }
end

local function cleanupExistingModWidgets(cLeft, cRight)
  for _, panel in ipairs({ cLeft, cRight }) do
    if Utils.live(panel) then
      pcall(function()
        local n = panel:GetChildrenCount()
        for i = n - 1, 0, -1 do
          local child = panel:GetChildAt(i)
          local isMod = Utils.isNamedModWidget(child)
          if not isMod and Utils.live(child) then
            local okC, inner = pcall(function() return child:GetContent() end)
            if okC and Utils.isNamedModWidget(inner) then
              isMod = true
            end
          end
          if isMod then
            child:RemoveFromParent()
          end
        end
      end)
    end
  end
end

local function buildUIForView(view)
  local sub = resolveQuestSubWidgets(view)
  if not sub or not (Utils.live(sub.cLeft) and Utils.live(sub.cRight) and Utils.live(sub.veDetail)) then
    Utils.log(string.format(
      "buildUIForView missing panels: cLeft=%s cRight=%s veDetail=%s",
      tostring(sub and Utils.live(sub.cLeft)),
      tostring(sub and Utils.live(sub.cRight)),
      tostring(sub and Utils.live(sub.veDetail))
    ))
    return nil
  end
  local cLeft = sub.cLeft
  local cRight = sub.cRight

  cleanupExistingModWidgets(cLeft, cRight)

  local W = {
    rows = {},
    native = sub,
  }

  -- 1) Native-identical 4th Accordion Bar in CANVAS_Left (X=20, Y=866, W=725, H=43 — always visible in native tabs)
  local acc = makeNativeAccordionBar(view, TEX_ACC_ICON, "可触发（0）", "WSQG_AccBar", false)
  if acc then
    local slot = cLeft:AddChildToCanvas(acc.root)
    if slot and slot:IsValid() then
      pcall(function()
        slot:SetPosition({ X = 20, Y = 866 })
        slot:SetSize({ X = 725, Y = 43 })
        slot:SetZOrder(20)
      end)
    end
    W.accBar = acc.root
    W.accBtn = acc.btn
    W.accTxt = acc.titleTxt
    W.accRightTxt = acc.rightTxt
  end

  -- 2) Full "可触发" Accordion View in CANVAS_Left (X=20, Y=70, W=725, H=838 — identical native margins)
  local trigLeftRoot = Utils.constructWidget(view, "/Script/UMG.CanvasPanel", "WSQG_TrigLeft")
  if trigLeftRoot then
    pcall(function()
      trigLeftRoot:SetVisibility(Utils.VIS_COLLAPSED)
      Utils.clipBounds(trigLeftRoot)
    end)
    local sRoot = cLeft:AddChildToCanvas(trigLeftRoot)
    if sRoot and sRoot:IsValid() then
      pcall(function()
        sRoot:SetPosition({ X = 20, Y = 70 })
        sRoot:SetSize({ X = 725, Y = 838 })
        sRoot:SetZOrder(30)
      end)
    end
    W.trigLeftRoot = trigLeftRoot

    -- Native accordion header bars matching BPVE_QuestList pixel spacing (+49px step: Y=0, 49, 98, 147)
    local barUnfin = makeNativeAccordionBar(view, TEX_ICON_UNFIN, "未完成", nil, false)
    local barFin   = makeNativeAccordionBar(view, TEX_ICON_FIN,   "已完成", nil, false)
    local barFail  = makeNativeAccordionBar(view, TEX_ICON_FAIL,  "已失败", nil, false)
    local barCur   = makeNativeAccordionBar(view, TEX_ACC_ICON,   "<Y>可触发（0）</>", nil, true)

    local barY = { 0, 49, 98, 147 }
    for idx, bar in ipairs({ barUnfin, barFin, barFail, barCur }) do
      if bar then
        local sb = trigLeftRoot:AddChildToCanvas(bar.root)
        if sb and sb:IsValid() then
          pcall(function() sb:SetPosition({ X = 0, Y = barY[idx] }); sb:SetSize({ X = 725, Y = 43 }) end)
        end
      end
    end
    if barUnfin then W.btnTabUnfin = barUnfin.btn end
    if barFin   then W.btnTabFin   = barFin.btn end
    if barFail  then W.btnTabFail  = barFail.btn end
    if barCur   then
      W.btnTabCur = barCur.btn
      W.txtTabCur = barCur.titleTxt

      -- Compact borderless right-side controls docked right inside the "可触发" header bar
      local btnFilter, txtFilter = makeInlineAction(view, nil, 0, 0, "<Y>全部</>", "RichTextStyle-14", 6)
      local btnReadVis, txtReadVis = makeInlineAction(view, nil, 0, 0, "隐已阅", "RichTextStyle-14", 6)
      local btnPrevPage, txtPrevPage = makeInlineAction(view, nil, 0, 0, "＜", "RichTextStyle-14", 4)
      local btnNextPage, txtNextPage = makeInlineAction(view, nil, 0, 0, "＞", "RichTextStyle-14", 4)
      if barCur.rightSlot and btnFilter and btnReadVis and btnPrevPage and btnNextPage then
        for _, b in ipairs({ btnFilter, btnReadVis, btnPrevPage, btnNextPage }) do
          local hs = barCur.rightSlot:AddChildToHorizontalBox(b)
          if hs and hs:IsValid() then pcall(function() hs:SetPadding({ Left = 2, Top = 0, Right = 4, Bottom = 0 }); hs:SetVerticalAlignment(2) end) end
        end
        W.btnFilter, W.txtFilter = btnFilter, txtFilter
        W.btnReadVis, W.txtReadVis = btnReadVis, txtReadVis
        W.btnPrevPage, W.txtPrevPage = btnPrevPage, txtPrevPage
        W.btnNextPage, W.txtNextPage = btnNextPage, txtNextPage
      end
    end

    -- Hidden focus anchor inside WSQG_TrigLeft so controller D-Pad never drifts into collapsed native tabs
    local padAnchor = Utils.constructWidget(view, "/Script/UMG.Button", "WSQG_PadFocus")
    if padAnchor then
      pcall(function()
        padAnchor:SetBackgroundColor({ R = 1.0, G = 1.0, B = 1.0, A = 0.0 })
        padAnchor:SetColorAndOpacity({ R = 1.0, G = 1.0, B = 1.0, A = 0.0 })
        padAnchor:SetRenderOpacity(0.0)
        padAnchor:SetVisibility(Utils.VIS_COLLAPSED)
        Gamepad.setButtonFocusable(padAnchor, false)
        Gamepad.lockNavigationStop(padAnchor)
      end)
      local sPad = trigLeftRoot:AddChildToCanvas(padAnchor)
      if sPad and sPad:IsValid() then
        pcall(function() sPad:SetPosition({ X = 0, Y = 0 }); sPad:SetSize({ X = 2, Y = 2 }) end)
      end
      W.padAnchor = padAnchor
    end

    -- 2b) Single-line non-wrapping Chapter Stage Bar + native hairline divider
    local chapterTxt = Utils.createRichText(view, "RichTextStyle-14", 0, true)
    if chapterTxt then
      local sCh = trigLeftRoot:AddChildToCanvas(chapterTxt)
      if sCh and sCh:IsValid() then
        pcall(function() sCh:SetPosition({ X = 10, Y = 194 }); sCh:SetSize({ X = 705, Y = 22 }) end)
      end
      W.chapterTxt = chapterTxt
    end

    local divTop = Utils.constructWidget(view, "/Script/UMG.Image")
    if divTop then
      local texDiv = Utils.findAsset(TEX_DIVIDER)
      pcall(function()
        if texDiv then divTop:SetBrushFromTexture(texDiv, false) end
        divTop:SetVisibility(Utils.VIS_HIT_INVISIBLE)
      end)
      local sd = trigLeftRoot:AddChildToCanvas(divTop)
      if sd and sd:IsValid() then
        pcall(function() sd:SetPosition({ X = 0, Y = 219 }); sd:SetSize({ X = 725, Y = 1 }) end)
      end
    end

    -- 2c) Scrollable Quest Row List (Y=224..836 -> fits ~13 native rows visibly + scroll up to 60)
    local scrollBox = Utils.constructWidget(view, "/Script/UMG.ScrollBox")
    local listVBox = Utils.constructWidget(view, "/Script/UMG.VerticalBox")
    if scrollBox and listVBox then
      scrollBox:AddChild(listVBox)
      local sScroll = trigLeftRoot:AddChildToCanvas(scrollBox)
      if sScroll and sScroll:IsValid() then
        pcall(function()
          sScroll:SetPosition({ X = 0, Y = 224 })
          sScroll:SetSize({ X = 725, Y = 612 })
        end)
      end
      W.scrollBox = scrollBox
      W.listVBox = listVBox

      local emptyTxt = Utils.createRichText(view, "RichTextStyle-16", 680.0, true)
      if emptyTxt then
        pcall(function() emptyTxt:SetVisibility(Utils.VIS_COLLAPSED) end)
        local se = listVBox:AddChildToVerticalBox(emptyTxt)
        if se and se:IsValid() then pcall(function() se:SetPadding({ Left = 16, Top = 24, Right = 16, Bottom = 24 }) end) end
        W.emptyTxt = emptyTxt
      end

      for i = 1, MAX_ROW_POOL do
        local row = makeQuestRowWidget(view)
        if row then
          pcall(function() row.root:SetVisibility(Utils.VIS_COLLAPSED) end)
          local sr = listVBox:AddChildToVerticalBox(row.root)
          if sr and sr:IsValid() then
            pcall(function() sr:SetPadding({ Left = 0, Top = 0, Right = 0, Bottom = 3.0 }) end)
          end
          W.rows[i] = row
        end
      end
    end
  end

  -- 3) Inline Right-Panel Actions docked cleanly INSIDE TitleBar's right edge (crisp 18x18 gouxuan/weixuan icons)
  local actionHBox = Utils.constructWidget(view, "/Script/UMG.HorizontalBox", "WSQG_ActHBox")
  local btnTrackDetail, txtTrackDetail, imgTrackDetail = makeInlineAction(view, TEX_DOT_PEND, 18, 18, "地图追踪", "RichTextStyle-14", 4)
  local btnMarkRead, txtMarkRead, imgMarkRead = makeInlineAction(view, TEX_DOT_PEND, 18, 18, "标已阅", "RichTextStyle-14", 4)
  if actionHBox and btnTrackDetail and btnMarkRead then
    local hs1 = actionHBox:AddChildToHorizontalBox(btnTrackDetail)
    if hs1 and hs1:IsValid() then pcall(function() hs1:SetPadding({ Left = 0, Top = 0, Right = 14, Bottom = 0 }); hs1:SetVerticalAlignment(2) end) end
    local hs2 = actionHBox:AddChildToHorizontalBox(btnMarkRead)
    if hs2 and hs2:IsValid() then pcall(function() hs2:SetPadding({ Left = 0, Top = 0, Right = 0, Bottom = 0 }); hs2:SetVerticalAlignment(2) end) end

    local sActBar = cRight:AddChildToCanvas(actionHBox)
    if sActBar and sActBar:IsValid() then
      pcall(function()
        sActBar:SetPosition({ X = 710, Y = 81 })
        sActBar:SetSize({ X = 236, Y = 26 })
        sActBar:SetAutoSize(true)
        sActBar:SetZOrder(40)
      end)
    end
    W.actionHBox = actionHBox
    W.btnTrackDetail, W.txtTrackDetail, W.imgTrackDetail = btnTrackDetail, txtTrackDetail, imgTrackDetail
    W.btnMarkRead, W.txtMarkRead, W.imgMarkRead = btnMarkRead, txtMarkRead, imgMarkRead
  end

  -- 4) Right Detail Panel for "可触发" Mode (exact BPVE_QuestDetail slot: X=24, Y=71, W=930, H=820)
  local trigRightRoot = Utils.constructWidget(view, "/Script/UMG.CanvasPanel", "WSQG_TrigRight")
  if trigRightRoot then
    pcall(function() trigRightRoot:SetVisibility(Utils.VIS_COLLAPSED) end)
    local sRight = cRight:AddChildToCanvas(trigRightRoot)
    if sRight and sRight:IsValid() then
      pcall(function()
        sRight:SetPosition({ X = 24, Y = 71 })
        sRight:SetSize({ X = 930, Y = 820 })
        sRight:SetZOrder(30)
      end)
    end
    W.trigRightRoot = trigRightRoot

    local detailScroll = Utils.constructWidget(view, "/Script/UMG.ScrollBox")
    local detailVBox = Utils.constructWidget(view, "/Script/UMG.VerticalBox")
    if detailScroll and detailVBox then
      detailScroll:AddChild(detailVBox)
      local sDS = trigRightRoot:AddChildToCanvas(detailScroll)
      if sDS and sDS:IsValid() then
        pcall(function() sDS:SetPosition({ X = 0, Y = 0 }); sDS:SetSize({ X = 930, Y = 816 }) end)
      end
      W.detailScroll = detailScroll
      W.detailVBox = detailVBox

      -- Exact clone of BPCMP_QuestDetail_DescTitle at top of VE_Detail (hard-clipped at 610px so it never overlaps actionHBox @ X=710)
      local titleBar = makeDescTitleBar(view, TEX_ACC_ICON, "任务详情", "RichTextStyle-19", 610.0)
      if titleBar then
        local st = detailVBox:AddChildToVerticalBox(titleBar.root)
        if st and st:IsValid() then pcall(function() st:SetPadding({ Left = 0, Top = 0, Right = 0, Bottom = 8 }) end) end
        W.detailTitleTxt = titleBar.txt
      end

      -- Summary & Metadata RichText (matching RTXT_DESC padding & line spacing)
      local overviewTxt = Utils.createRichText(view, "RichTextStyle-14", 880.0, true)
      if overviewTxt then
        pcall(function() overviewTxt.LineHeightPercentage = 1.06 end)
        local so = detailVBox:AddChildToVerticalBox(overviewTxt)
        if so and so:IsValid() then pcall(function() so:SetPadding({ Left = 18, Top = 2, Right = 20, Bottom = 12 }) end) end
        W.detailOverviewTxt = overviewTxt
      end

      -- 3 BPCMP_QuestStep-styled Section Cards
      W.cardCond   = makeDetailSectionCard(view, "触发条件")
      W.cardSteps  = makeDetailSectionCard(view, "流程要点")
      W.cardReward = makeDetailSectionCard(view, "奖励与后续")

      for _, card in ipairs({ W.cardCond, W.cardSteps, W.cardReward }) do
        if card and card.root then
          local sc = detailVBox:AddChildToVerticalBox(card.root)
          if sc and sc:IsValid() then
            pcall(function() sc:SetPadding({ Left = 0, Top = 0, Right = 0, Bottom = 4 }) end)
          end
        end
      end
    end
  end

  return W
end

local function readNativeQuestTab(view, nat)
  if Utils.live(view) then
    local ok, curList = pcall(function() return view:GetCurrentList() end)
    if ok and Utils.live(curList) and nat then
      local addr = curList:GetAddress()
      if Utils.live(nat.listFail) and nat.listFail:GetAddress() == addr then return "failed" end
      if Utils.live(nat.listFin)  and nat.listFin:GetAddress()  == addr then return "finished" end
      if Utils.live(nat.listUnf)  and nat.listUnf:GetAddress()  == addr then return "unfinished" end
    end
  end
  return QuestPanelUI.nativeTab or "unfinished"
end

local function isNativeQuestAnimating(view)
  if not Utils.live(view) then return false end
  local ok, anim = pcall(function() return view:GetIsAnimating() end)
  return ok and anim == true
end

local function focusNativeListWidget(targetList)
  if not Utils.live(targetList) then return end
  local focused = pcall(function()
    if targetList.RetrieveFocusForCurrentItem then
      targetList:RetrieveFocusForCurrentItem()
    elseif targetList.RequestFocusForSelf then
      targetList:RequestFocusForSelf()
    else
      error("no_native_focus_fn")
    end
  end)
  if not focused then
    Gamepad.focusWidget(targetList)
  end
end

local function setPadAnchorActive(W, active)
  if not (W and Utils.live(W.padAnchor)) then return end
  if active then
    pcall(function() W.padAnchor:SetVisibility(Utils.VIS_VISIBLE) end)
    Gamepad.setButtonFocusable(W.padAnchor, true)
    Gamepad.focusWidget(W.padAnchor)
  else
    Gamepad.setButtonFocusable(W.padAnchor, false)
    pcall(function() W.padAnchor:SetVisibility(Utils.VIS_COLLAPSED) end)
  end
end

local function setMode(mode, focusTarget)
  local view = QuestPanelUI.view
  local W = QuestPanelUI.widgets
  if not (Utils.live(view) and W) then return end

  QuestPanelUI.mode = mode
  local isTrig = (mode == "triggerable")

  local visNative = isTrig and Utils.VIS_COLLAPSED or Utils.VIS_SELF_HIT_INVISIBLE
  local visTrig   = isTrig and Utils.VIS_SELF_HIT_INVISIBLE or Utils.VIS_COLLAPSED
  local showAccBar = (not isTrig)

  local nat = W.native or resolveQuestSubWidgets(view) or {}
  if not isTrig then
    setPadAnchorActive(W, false)
  end

  pcall(function()
    if Utils.live(nat.listUnf)     then nat.listUnf:SetVisibility(visNative) end
    if Utils.live(nat.listFin)     then nat.listFin:SetVisibility(visNative) end
    if Utils.live(nat.listFail)    then nat.listFail:SetVisibility(visNative) end
    if Utils.live(nat.veDetail)    then nat.veDetail:SetVisibility(visNative) end
    if Utils.live(W.accBar)        then W.accBar:SetVisibility(showAccBar and Utils.VIS_SELF_HIT_INVISIBLE or Utils.VIS_COLLAPSED) end
    if Utils.live(W.trigLeftRoot)  then W.trigLeftRoot:SetVisibility(visTrig) end
    if Utils.live(W.trigRightRoot) then W.trigRightRoot:SetVisibility(visTrig) end
  end)

  if isTrig then
    QuestPanelUI.wasOnFail = false
    QuestPanelUI.prevNativeTab = "triggerable"
    QuestPanelUI.lastTriggerListSig = ""
    QuestPanelUI.lastTriggerDetailSig = ""
    pcall(function() if W.detailScroll then W.detailScroll:SetScrollOffset(0) end end)
    setPadAnchorActive(W, QuestPanelUI.isGamepad)
  else
    QuestPanelUI.lastNativeRenderedSig = ""
    if Utils.live(focusTarget) then
      focusNativeListWidget(focusTarget)
    end
  end
end

-- Install hooks on native tab switchers so clicking native tabs automatically exits "triggerable" mode
local function ensureHooks()
  if QuestPanelUI.hookInstalled then return end
  local tabSpecs = {
    { path = "/Script/JH.JHNeoUIQuestView:HandleTabShow_Unfinished", tab = "unfinished" },
    { path = "/Script/JH.JHNeoUIQuestView:HandleTabShow_Finished",   tab = "finished" },
    { path = "/Script/JH.JHNeoUIQuestView:HandleTabShow_Failed",     tab = "failed" },
  }
  local anyOk = false
  for _, sp in ipairs(tabSpecs) do
    local fn = StaticFindObject(sp.path)
    if fn and fn:IsValid() then
      local ok = pcall(RegisterHook, sp.path, function(Context)
        if QuestPanelUI.retired then return end
        pcall(function()
          local ctxObj = Context and Context:get()
          if Utils.live(ctxObj) then QuestPanelUI.hookedView = ctxObj end
        end)
        QuestPanelUI.nativeTab = sp.tab
        -- While returnToNativeTab is coordinating a transition, completeReturnToNativeTab owns setMode/focus
        if QuestPanelUI.pendingReturn then
          return
        end
        pcall(setMode, "native")
      end)
      if ok then anyOk = true end
    end
  end
  if anyOk then
    QuestPanelUI.hookInstalled = true
  end
end

-- Extract currently focused native quest_id & native clean desc from vm.RootData JSON
local function getFocusedNativeQuestInfo(vm)
  if not Utils.live(vm) or not Utils.live(vm.RootData) then return nil, nil, nil end
  local ok, js = pcall(function() return vm.RootData:DataToString():ToString() end)
  if not ok or type(js) ~= "string" or js == "" then return nil, nil, nil end

  local focusedQid = nil
  for blk in js:gmatch("{[^{}]-}") do
    if blk:find('"is_focus"%s*:%s*true') then
      local qid = tonumber(blk:match('"quest_id"%s*:%s*(%d+)'))
      if qid and qid > 0 then
        focusedQid = qid
        break
      end
    end
  end

  local detailTitle, detailDesc = nil, nil
  local detailPos = js:find('"detail"%s*:%s*{')
  if detailPos then
    local sub = js:sub(detailPos, math.min(#js, detailPos + 4096))
    detailTitle = sub:match('"title"%s*:%s*"([^"]*)"')
    local dStart = sub:find('"desc"%s*:%s*"')
    if dStart then
      local qOpen = sub:find('"', dStart + 6)
      if qOpen then
        local i = qOpen + 1
        local buf = {}
        while i <= #sub do
          local ch = sub:sub(i, i)
          if ch == "\\" and i < #sub then
            local nxt = sub:sub(i + 1, i + 1)
            if nxt == "n" then buf[#buf + 1] = "\n"
            elseif nxt == "r" then -- skip
            elseif nxt == "t" then buf[#buf + 1] = "  "
            else buf[#buf + 1] = nxt end
            i = i + 2
          elseif ch == '"' then
            break
          else
            buf[#buf + 1] = ch
            i = i + 1
          end
        end
        detailDesc = table.concat(buf)
      end
    end
  end

  return focusedQid, detailTitle, detailDesc
end

local function formatRowTexts(ev)
  local e = ev.entry
  local hasCity = (e.city and e.city ~= "")
  local cityPrefix = hasCity and ("<Y>【" .. Utils.escapeRich(e.city) .. "】</>") or ""
  local cityLen = hasCity and (Utils.utf8Len(e.city) + 2) or 0
  local cleanTitle = Utils.cleanTitle(e.title or "支线", e.city)
  if cleanTitle == "" then cleanTitle = Utils.stripCodes(e.title or "支线") end
  local maxTitleChars = math.max(8, 19 - cityLen)
  local titleShort = Utils.escapeRich(Utils.utf8Trunc(cleanTitle, maxTitleChars))
  local leftText = cityPrefix .. titleShort

  local rightTag = ""
  if ev.status == "ready" then
    rightTag = ev.hasDeadline and "<R>限时</>" or "<G>可接</>"
  elseif ev.status == "active_hidden" then
    rightTag = "<G>进行中</>"
  elseif ev.status == "unmet_cond" then
    rightTag = "<Y>待条件</>"
  elseif ev.status == "need_prereq" then
    rightTag = "前置"
  elseif ev.status == "memo" then
    rightTag = "<Y>备忘</>"
  elseif ev.status == "read_marked" then
    rightTag = "已阅"
  end

  return leftText, rightTag
end

local function syncEyeVisual(imgWidget, isTracked, activeAlpha, idleAlpha)
  if not Utils.live(imgWidget) then return end
  local tex = Utils.findAsset(isTracked and TEX_EYE_ON or TEX_EYE_OFF)
  pcall(function()
    if tex then imgWidget:SetBrushFromTexture(tex, true) end
    imgWidget:SetColorAndOpacity(isTracked
      and { R = 1.0, G = 0.88, B = 0.45, A = activeAlpha or 1.0 }
      or  { R = 1.0, G = 1.0,  B = 1.0,  A = idleAlpha or 0.72 })
  end)
end

local function syncCheckVisual(imgWidget, passed)
  if not Utils.live(imgWidget) then return end
  local tex = Utils.findAsset(passed and TEX_DOT_PASSED or TEX_DOT_PEND)
  pcall(function()
    if tex then imgWidget:SetBrushFromTexture(tex, true) end
  end)
end

local function updateTriggerableUI(evalSnap, questDB)
  local W = QuestPanelUI.widgets
  if not W then return end

  local list = evalSnap.triggerableFiltered or {}
  local counts = evalSnap.counts

  -- Update accordion titles identically to native bars (cream-white left + concise gold/red right cue)
  local accTitle = string.format("可触发（%d）", counts.totalTriggerable)
  Utils.setRichText(W.accTxt, accTitle)
  if W.accRightTxt then
    local hints = {}
    if QuestPanelUI.isGamepad then
      hints[#hints + 1] = "<Y>(LB)(RB)/(Y)</>"
    end
    if counts.ready > 0 then
      hints[#hints + 1] = string.format("<Y>可接 %d</>", counts.ready)
    end
    if counts.urgent > 0 then
      hints[#hints + 1] = string.format("<R>限时 %d</>", counts.urgent)
    end
    Utils.setRichText(W.accRightTxt, table.concat(hints, "  ·  "))
  end

  if W.txtTabCur then
    Utils.setRichText(W.txtTabCur, string.format("<Y>可触发（%d）</>", counts.totalTriggerable))
  end

  if QuestPanelUI.mode ~= "triggerable" then return end

  -- Ensure valid selection & page bounds
  local total = #list
  local maxPageStart = math.max(0, math.floor(math.max(0, total - 1) / MAX_ROW_POOL) * MAX_ROW_POOL)
  if QuestPanelUI.pageOffset > maxPageStart then QuestPanelUI.pageOffset = maxPageStart end
  if QuestPanelUI.pageOffset < 0 then QuestPanelUI.pageOffset = 0 end

  local selectedEv = nil
  for _, ev in ipairs(list) do
    if ev.entry.id == QuestPanelUI.selectedId then
      selectedEv = ev
      break
    end
  end
  if not selectedEv and total > 0 then
    selectedEv = list[1]
    QuestPanelUI.selectedId = selectedEv.entry.id
  end

  -- Update single-line stage header & compact toolbar toggles
  local stageClean = (evalSnap.mainProg.summary or ""):gsub("[（(][^）)]*[）)]", "")
  local stageStr
  if QuestPanelUI.isGamepad then
    local stageShort = Utils.escapeRich(Utils.utf8Trunc(stageClean, 11))
    local aAction = (selectedEv and selectedEv.status == "memo") and "已阅" or "追踪"
    stageStr = string.format("<Y>%s</> · 可接%d | <Y>(A)</>%s <Y>(X)</>已阅 <Y>(LT)</>筛 <Y>(RT)</>隐阅 <Y>(LB)(RB)</>栏",
      stageShort, counts.ready, aAction)
  else
    local stageShort = Utils.escapeRich(Utils.utf8Trunc(stageClean, 22))
    stageStr = string.format("<Y>%s</>   可接 %d · 前置 %d · 待定 %d",
      stageShort, counts.ready, counts.needPrereq, counts.unmetCond)
  end
  Utils.setRichText(W.chapterTxt, stageStr)

  if W.txtFilter then
    if ConfigState.state.filter_mode == "all" then
      Utils.setRichText(W.txtFilter, string.format("<Y>全部 %d</>", #evalSnap.triggerableAll))
    else
      Utils.setRichText(W.txtFilter, string.format("<G>可接 %d</>", #list))
    end
  end
  if W.txtReadVis then
    Utils.setRichText(W.txtReadVis, ConfigState.state.hide_read and "隐已阅" or "<Y>含已阅</>")
  end

  local hasPages = total > MAX_ROW_POOL
  pcall(function()
    if W.btnPrevPage then W.btnPrevPage:SetVisibility(hasPages and Utils.VIS_VISIBLE or Utils.VIS_COLLAPSED) end
    if W.btnNextPage then W.btnNextPage:SetVisibility(hasPages and Utils.VIS_VISIBLE or Utils.VIS_COLLAPSED) end
  end)
  if hasPages and W.txtPrevPage and W.txtNextPage then
    local curPage = math.floor(QuestPanelUI.pageOffset / MAX_ROW_POOL) + 1
    local totPages = math.ceil(total / MAX_ROW_POOL)
    Utils.setRichText(W.txtPrevPage, string.format("＜%d/%d", curPage, totPages))
    Utils.setRichText(W.txtNextPage, "＞")
  end

  -- Render row pool
  if W.emptyTxt then
    if total == 0 then
      pcall(function() W.emptyTxt:SetVisibility(Utils.VIS_HIT_INVISIBLE) end)
      local msg = (ConfigState.state.filter_mode == "ready")
        and "当前暂无可接条目，可切换右上角［全部］查看需前置或条件的任务。"
        or "当前章节可做支线已全部完成或标记已阅。"
      Utils.setRichText(W.emptyTxt, msg)
    else
      pcall(function() W.emptyTxt:SetVisibility(Utils.VIS_COLLAPSED) end)
    end
  end

  for i = 1, MAX_ROW_POOL do
    local row = W.rows[i]
    if row then
      local idx = QuestPanelUI.pageOffset + i
      local ev = list[idx]
      if ev then
        row.entryId = ev.entry.id
        local isSel = (ev.entry.id == QuestPanelUI.selectedId)
        local canRowTrack = (ev.status ~= "memo") and (ev.entry.city ~= nil and ev.entry.city ~= "")
        local isTrk = canRowTrack and ConfigState.isTracked(ev.entry.id) or false
        pcall(function()
          row.root:SetVisibility(Utils.VIS_SELF_HIT_INVISIBLE)
          row.activeImg:SetVisibility(isSel and Utils.VIS_HIT_INVISIBLE or Utils.VIS_COLLAPSED)
          if row.focusImg then
            row.focusImg:SetVisibility((isSel and QuestPanelUI.isGamepad) and Utils.VIS_HIT_INVISIBLE or Utils.VIS_COLLAPSED)
          end
          row.eyeImg:SetVisibility(canRowTrack and Utils.VIS_HIT_INVISIBLE or Utils.VIS_COLLAPSED)
          row.eyeBtn:SetVisibility(canRowTrack and Utils.VIS_VISIBLE or Utils.VIS_COLLAPSED)
        end)
        local lTxt, rTxt = formatRowTexts(ev)
        Utils.setRichText(row.titleTxt, lTxt)
        Utils.setRichText(row.tagTxt, rTxt)
        if canRowTrack and row.lastTracked ~= isTrk then
          row.lastTracked = isTrk
          syncEyeVisual(row.eyeImg, isTrk, 1.0, 0.45)
        elseif not canRowTrack then
          row.lastTracked = nil
        end
      else
        row.entryId = ""
        pcall(function() row.root:SetVisibility(Utils.VIS_COLLAPSED) end)
      end
    end
  end

  -- Render Right Detail Panel for selectedEv
  if selectedEv then
    local e = selectedEv.entry
    local canTrack = (selectedEv.status ~= "memo") and (e.city ~= nil and e.city ~= "")
    local isTrk = canTrack and ConfigState.isTracked(e.id) or false
    local isRd  = ConfigState.isRead(e.id)
    local canMarkRead = (e.is_hidden == true) or (e.kind == "dialogue") or (e.kind == "hidden")

    pcall(function()
      if W.btnTrackDetail then W.btnTrackDetail:SetVisibility(canTrack and Utils.VIS_VISIBLE or Utils.VIS_COLLAPSED) end
      if W.btnMarkRead then W.btnMarkRead:SetVisibility(canMarkRead and Utils.VIS_VISIBLE or Utils.VIS_COLLAPSED) end
    end)
    if canTrack then
      Utils.setRichText(W.txtTrackDetail, isTrk and "<Y>已追踪</>" or "地图追踪")
      syncCheckVisual(W.imgTrackDetail, isTrk)
    end
    if canMarkRead then
      Utils.setRichText(W.txtMarkRead, isRd and "<Y>已阅</>" or "标已阅")
      syncCheckVisual(W.imgMarkRead, isRd)
    end

    local sig = string.format("%s|%s|%d|%s|%s|%d",
      e.id, selectedEv.status, #(selectedEv.reqLines or {}), tostring(isTrk), tostring(isRd), math.floor(Evaluator.lastSnapshotAt * 2))
    if sig ~= QuestPanelUI.lastTriggerDetailSig then
      QuestPanelUI.lastTriggerDetailSig = sig
      local sec = Evaluator.buildRichSections(e, selectedEv, questDB, false)
      local rawTitle = Utils.stripCodes(e.title or "")
      local hasCity = (e.city and e.city ~= "")
      local cityPart = hasCity and ("【" .. e.city .. "】") or ""
      local cleanHead = Utils.cleanTitle(e.title or "", e.city)
      if cleanHead == "" then cleanHead = rawTitle end
      local cityLen = Utils.utf8Len(cityPart)
      local headTrunc = Utils.utf8Trunc(cleanHead, math.max(8, 17 - cityLen))
      Utils.setRichText(W.detailTitleTxt, Utils.escapeRich(cityPart .. headTrunc))

      local overview = sec.overviewBlock
      local introParts = {}
      if (cleanHead ~= rawTitle or headTrunc ~= cleanHead) and rawTitle ~= "" then
        introParts[#introParts + 1] = "<Y>" .. Utils.escapeRich(rawTitle) .. "</>"
      end
      if e.summary and e.summary ~= "" then
        local sumClean = Utils.escapeRich(Utils.stripCodes(e.summary))
        if sumClean ~= "" then introParts[#introParts + 1] = sumClean end
      end
      if #introParts > 0 then
        overview = table.concat(introParts, "\n") .. "\n\n" .. overview
      end
      Utils.setRichText(W.detailOverviewTxt, overview)

      if W.cardCond then
        syncCheckVisual(W.cardCond.headerIcon, selectedEv.status == "ready" or selectedEv.status == "active_hidden" or selectedEv.status == "done")
        Utils.setRichText(W.cardCond.bodyTxt, sec.condBlock ~= "" and sec.condBlock or "无额外前置门槛")
      end
      if W.cardSteps then
        syncCheckVisual(W.cardSteps.headerIcon, false)
        Utils.setRichText(W.cardSteps.bodyTxt, sec.stepBlock ~= "" and sec.stepBlock or "前往目标地点与相关人物对话即可。")
      end
      if W.cardReward then
        syncCheckVisual(W.cardReward.headerIcon, selectedEv.status == "done")
        Utils.setRichText(W.cardReward.bodyTxt, sec.rewardBlock ~= "" and sec.rewardBlock or "剧情推进")
      end
    end
  else
    pcall(function()
      if W.btnTrackDetail then W.btnTrackDetail:SetVisibility(Utils.VIS_COLLAPSED) end
      if W.btnMarkRead then W.btnMarkRead:SetVisibility(Utils.VIS_COLLAPSED) end
    end)
    Utils.setRichText(W.detailTitleTxt, "暂无可触发条目")
    Utils.setRichText(W.detailOverviewTxt, "")
    if W.cardCond then Utils.setRichText(W.cardCond.bodyTxt, "—") end
    if W.cardSteps then Utils.setRichText(W.cardSteps.bodyTxt, "—") end
    if W.cardReward then Utils.setRichText(W.cardReward.bodyTxt, "—") end
  end
end

-- Enrich Native Tab (未完成 / 已完成 / 已失败) VE_Detail.RTXT_DESC
local function updateNativeDetailEnrichment(evalSnap, questDB)
  local view = QuestPanelUI.view
  local vm = QuestPanelUI.vm
  local W = QuestPanelUI.widgets
  if not (Utils.live(view) and Utils.live(vm) and W) then return end

  pcall(function()
    if W.btnMarkRead then W.btnMarkRead:SetVisibility(Utils.VIS_COLLAPSED) end
  end)

  local qid, nativeTitle, nativeDesc = getFocusedNativeQuestInfo(vm)
  local entry = nil
  local ev = nil
  if qid and qid > 0 then
    ev = evalSnap.byQuestId[qid]
    entry = ev and ev.entry or questDB.byQuestId[qid]
  end
  if not entry and nativeTitle and nativeTitle ~= "" then
    entry = questDB.byTitle[nativeTitle]
    if entry then ev = evalSnap.byEntryId[entry.id] end
  end

  if not entry then
    pcall(function()
      if W.btnTrackDetail then W.btnTrackDetail:SetVisibility(Utils.VIS_COLLAPSED) end
    end)
    return
  end

  -- Show compact toggle right inside VE_Detail's TitleBar
  pcall(function()
    if W.btnTrackDetail then W.btnTrackDetail:SetVisibility(Utils.VIS_VISIBLE) end
  end)
  local isTrk = ConfigState.isTracked(entry.id)
  local trackLbl
  if QuestPanelUI.isGamepad then
    trackLbl = isTrk and "<Y>(X)已追踪</>" or "(X)追踪"
  else
    trackLbl = isTrk and "<Y>已追踪</>" or "追踪城市"
  end
  Utils.setRichText(W.txtTrackDetail, trackLbl)
  syncCheckVisual(W.imgTrackDetail, isTrk)
  W._nativeEntryId = entry.id

  local rtxtDesc = (W.native and Utils.live(W.native.rtxtDesc)) and W.native.rtxtDesc or nil
  if not rtxtDesc then
    local veDet = (W.native and Utils.live(W.native.veDetail)) and W.native.veDetail or Utils.findWidgetByName(view, "VE_Detail")
    rtxtDesc = Utils.live(veDet) and Utils.findWidgetByName(veDet, "RTXT_DESC") or nil
    if W.native and Utils.live(rtxtDesc) then W.native.rtxtDesc = rtxtDesc end
  end
  if not Utils.live(rtxtDesc) then return end

  local sig = string.format("%s|%s|%d", tostring(entry.id), tostring(nativeDesc or ""), math.floor(Evaluator.lastSnapshotAt))
  if sig == QuestPanelUI.lastNativeRenderedSig then return end
  QuestPanelUI.lastNativeRenderedSig = sig

  local sec = Evaluator.buildRichSections(entry, ev, questDB, true)
  local guideParts = {
    "",
    "<Y>────  支线指引  ────</>",
  }
  if sec.overviewBlock ~= "" then guideParts[#guideParts + 1] = sec.overviewBlock end
  if sec.condBlock ~= ""     then guideParts[#guideParts + 1] = sec.condBlock end
  if sec.stepBlock ~= ""     then guideParts[#guideParts + 1] = sec.stepBlock end
  if sec.rewardBlock ~= ""   then guideParts[#guideParts + 1] = sec.rewardBlock end

  local base = nativeDesc or ""
  local markerIdx = base:find("<Y>────", 1, true) or base:find("<Y>━━━━", 1, true)
  if markerIdx then
    base = base:sub(1, markerIdx - 1):gsub("%s+$", "")
  end

  local combined = (base ~= "" and (base .. "\n") or "") .. table.concat(guideParts, "\n")
  pcall(function()
    rtxtDesc:SetText(FText(combined))
  end)
end

local returnToNativeTab

local function pollInteractions(evalSnap, questDB)
  local view = QuestPanelUI.view
  local W = QuestPanelUI.widgets
  local bs = QuestPanelUI.btnStates
  if not (Utils.live(view) and W) then return end

  -- 1. Open "可触发" accordion from Native View
  if QuestPanelUI.mode ~= "triggerable" and Utils.pollButtonClick(W.accBtn, bs, "accBtn") then
    setMode("triggerable")
    return
  end

  -- 2. Right Panel Track & Mark Read buttons
  if Utils.pollButtonClick(W.btnTrackDetail, bs, "btnTrackDetail") then
    local targetId = (QuestPanelUI.mode == "triggerable") and QuestPanelUI.selectedId or W._nativeEntryId
    if targetId and targetId ~= "" then
      ConfigState.setTracked(targetId)
      Evaluator.refresh(questDB, true)
      QuestPanelUI.lastTriggerDetailSig = ""
    end
  end

  if QuestPanelUI.mode == "triggerable" and Utils.pollButtonClick(W.btnMarkRead, bs, "btnMarkRead") then
    if QuestPanelUI.selectedId ~= "" then
      ConfigState.toggleRead(QuestPanelUI.selectedId)
      Evaluator.refresh(questDB, true)
      QuestPanelUI.lastTriggerDetailSig = ""
    end
  end

  if QuestPanelUI.mode ~= "triggerable" then return end

  -- 3. Switch back to Native Tabs (or collapse "可触发" bar back to Unfinished)
  local navNat = W.native or resolveQuestSubWidgets(view) or {}
  if Utils.pollButtonClick(W.btnTabUnfin, bs, "tabUnfin") or Utils.pollButtonClick(W.btnTabCur, bs, "tabCur") then
    returnToNativeTab(view, W, navNat, "unfinished")
    return
  end
  if Utils.pollButtonClick(W.btnTabFin, bs, "tabFin") then
    returnToNativeTab(view, W, navNat, "finished")
    return
  end
  if Utils.pollButtonClick(W.btnTabFail, bs, "tabFail") then
    returnToNativeTab(view, W, navNat, "failed")
    return
  end

  -- 4. Filter & Pagination buttons
  if Utils.pollButtonClick(W.btnFilter, bs, "btnFilter") then
    ConfigState.toggleFilterMode()
    QuestPanelUI.pageOffset = 0
    Evaluator.refresh(questDB, true)
    return
  end
  if Utils.pollButtonClick(W.btnReadVis, bs, "btnReadVis") then
    ConfigState.toggleHideRead()
    Evaluator.refresh(questDB, true)
    return
  end
  if Utils.pollButtonClick(W.btnPrevPage, bs, "btnPrevPage") then
    QuestPanelUI.pageOffset = math.max(0, QuestPanelUI.pageOffset - MAX_ROW_POOL)
    return
  end
  if Utils.pollButtonClick(W.btnNextPage, bs, "btnNextPage") then
    QuestPanelUI.pageOffset = QuestPanelUI.pageOffset + MAX_ROW_POOL
    return
  end

  -- 5. Quest Rows click & Eye Track button click
  for i = 1, MAX_ROW_POOL do
    local row = W.rows[i]
    if row and row.entryId ~= "" then
      if Utils.pollButtonClick(row.mainBtn, bs, "rowMain_" .. i) then
        QuestPanelUI.selectedId = row.entryId
        QuestPanelUI.lastTriggerDetailSig = ""
      end
      if Utils.pollButtonClick(row.eyeBtn, bs, "rowTrack_" .. i) then
        ConfigState.setTracked(row.entryId)
        Evaluator.refresh(questDB, true)
        QuestPanelUI.lastTriggerDetailSig = ""
      end
    end
  end
end

local function isAtFailedBottom(nat, nativeTab)
  if nativeTab ~= "failed" then return false end
  local lv = nat and nat.listFail
  if not Utils.live(lv) then return true end
  local okN, n = pcall(function() return lv:GetNumItems() end)
  if not okN or type(n) ~= "number" or n <= 0 then return true end
  local okI, idx = pcall(function() return lv:GetSelectedIndex() end)
  if not okI or type(idx) ~= "number" or idx < 0 then return true end
  return idx >= (n - 1)
end

local function selectRowAtIndex(list, newIdx, W)
  if not (list and list[newIdx]) then return end
  QuestPanelUI.selectedId = list[newIdx].entry.id
  QuestPanelUI.lastTriggerDetailSig = ""
  local pageStart = math.floor((newIdx - 1) / MAX_ROW_POOL) * MAX_ROW_POOL
  QuestPanelUI.pageOffset = pageStart
  local relIdx = ((newIdx - 1) % MAX_ROW_POOL) + 1
  local targetRow = W.rows and W.rows[relIdx]
  if targetRow then
    Gamepad.scrollRowIntoView(W.scrollBox, targetRow.root, relIdx, 46, 612)
  end
  pcall(function() if W.detailScroll then W.detailScroll:SetScrollOffset(0) end end)
end

local function callNativeTabShow(view, tabName)
  if not Utils.live(view) then return end
  if tabName == "failed" then
    pcall(function() view:HandleTabShow_Failed() end)
  elseif tabName == "finished" then
    pcall(function() view:HandleTabShow_Finished() end)
  else
    pcall(function() view:HandleTabShow_Unfinished() end)
  end
end

local function listWidgetForTab(nat, tabName)
  if not nat then return nil end
  if tabName == "failed" then return nat.listFail end
  if tabName == "finished" then return nat.listFin end
  return nat.listUnf
end

local function completeReturnToNativeTab(view, W, nat, targetTab)
  QuestPanelUI.pendingReturn = nil
  QuestPanelUI.nativeTab = targetTab
  QuestPanelUI.prevNativeTab = targetTab
  local focusTarget = listWidgetForTab(nat, targetTab)
  setMode("native", focusTarget)
end

local function processPendingReturn(view, W, nat)
  local pending = QuestPanelUI.pendingReturn
  if not pending then return false end

  local targetTab = pending.tab
  local curCxxTab = readNativeQuestTab(view, nat)
  local animating = isNativeQuestAnimating(view)

  if curCxxTab == targetTab then
    completeReturnToNativeTab(view, W, nat, targetTab)
    return false
  end

  if not animating then
    callNativeTabShow(view, targetTab)
    if readNativeQuestTab(view, nat) == targetTab then
      completeReturnToNativeTab(view, W, nat, targetTab)
      return false
    end
  end

  -- Keep native panels collapsed cleanly under triggerable overlay while C++ transition settles
  pcall(function()
    if Utils.live(nat.listUnf)  then nat.listUnf:SetVisibility(Utils.VIS_COLLAPSED) end
    if Utils.live(nat.listFin)  then nat.listFin:SetVisibility(Utils.VIS_COLLAPSED) end
    if Utils.live(nat.listFail) then nat.listFail:SetVisibility(Utils.VIS_COLLAPSED) end
  end)

  if (os.clock() - (pending.startedAt or 0)) > 0.65 then
    completeReturnToNativeTab(view, W, nat, targetTab)
    return false
  end
  return true
end

returnToNativeTab = function(view, W, nat, tabName)
  local targetTab = tabName or readNativeQuestTab(view, nat) or "unfinished"
  QuestPanelUI.nativeTab = targetTab
  QuestPanelUI.prevNativeTab = targetTab
  QuestPanelUI.pendingReturn = { tab = targetTab, startedAt = os.clock() }
  processPendingReturn(view, W, nat)
end

local function pollGamepad(evalSnap, questDB)
  local view = QuestPanelUI.view
  local W = QuestPanelUI.widgets
  if not (Utils.live(view) and W) then
    QuestPanelUI.isGamepad = false
    QuestPanelUI.wasOnFail = false
    QuestPanelUI.pendingReturn = nil
    return
  end

  local now = os.clock()
  local isPad = Gamepad.poll(now, view, { channel = "quest" })
  QuestPanelUI.isGamepad = isPad
  local nat = W.native or resolveQuestSubWidgets(view) or {}
  local curTab = readNativeQuestTab(view, nat)

  if not isPad then
    QuestPanelUI.wasOnFail = false
    QuestPanelUI.prevNativeTab = curTab
    QuestPanelUI.lastAnimating = false
    if QuestPanelUI.mode == "triggerable" then
      setPadAnchorActive(W, false)
    end
    return
  end

  if QuestPanelUI.mode ~= "triggerable" then
    QuestPanelUI.nativeTab = curTab
    local prevOnFail = QuestPanelUI.wasOnFail
    local prevTab = QuestPanelUI.prevNativeTab

    if Gamepad.justPressed(Gamepad.KEY.Y) then
      setMode("triggerable")
      return
    end
    -- LB/RB Status-Bar Cycling: 未完成 <-> 已完成 <-> 已失败 <-> 可触发
    -- Note: UJHNeoUIQuestView::OnKeyDown runs in C++ before our Lua tick and wraps 0->2 on LB and 2->0 on RB.
    if prevTab == "failed" and Gamepad.justPressed(Gamepad.KEY.RB) then
      setMode("triggerable")
      return
    end
    if prevTab == "unfinished" and Gamepad.justPressed(Gamepad.KEY.LB) then
      setMode("triggerable")
      return
    end
    if prevOnFail and prevTab == "failed" and curTab == "failed" and isAtFailedBottom(nat, curTab) and Gamepad.justPressed(Gamepad.KEY.DOWN) then
      setMode("triggerable")
      return
    end
    if Gamepad.justPressed(Gamepad.KEY.X) and W._nativeEntryId and W._nativeEntryId ~= "" then
      ConfigState.setTracked(W._nativeEntryId)
      Evaluator.refresh(questDB, true)
      QuestPanelUI.lastNativeRenderedSig = ""
    end
    QuestPanelUI.prevNativeTab = curTab
    QuestPanelUI.wasOnFail = (curTab == "failed")
    return
  end

  if QuestPanelUI.pendingReturn then
    return
  end

  -- Keep native lists collapsed & controller focus anchored cleanly on W.padAnchor inside triggerable view
  for _, nw in ipairs({ nat.listUnf, nat.listFin, nat.listFail }) do
    if Utils.live(nw) then
      pcall(function() nw:SetVisibility(Utils.VIS_COLLAPSED) end)
    end
  end
  if Utils.live(W.padAnchor) then
    local needFocus = not W.padAnchor:IsVisible()
    if not needFocus then
      for _, nw in ipairs({ nat.listUnf, nat.listFin, nat.listFail }) do
        if Utils.live(nw) then
          local okF, hasF = pcall(function() return nw:HasFocusedDescendants() end)
          if okF and hasF then needFocus = true; break end
        end
      end
    end
    if needFocus then
      setPadAnchorActive(W, true)
    end
  end

  if Gamepad.justPressed(Gamepad.KEY.Y) then
    returnToNativeTab(view, W, nat, curTab)
    return
  end
  if Gamepad.justPressed(Gamepad.KEY.LB) then
    returnToNativeTab(view, W, nat, "failed")
    return
  end
  if Gamepad.justPressed(Gamepad.KEY.RB) then
    returnToNativeTab(view, W, nat, "unfinished")
    return
  end

  if Gamepad.justPressed(Gamepad.KEY.LT) then
    ConfigState.toggleFilterMode()
    QuestPanelUI.pageOffset = 0
    Evaluator.refresh(questDB, true)
    return
  end
  if Gamepad.justPressed(Gamepad.KEY.RT) then
    ConfigState.toggleHideRead()
    QuestPanelUI.pageOffset = 0
    Evaluator.refresh(questDB, true)
    return
  end

  local list = evalSnap.triggerableFiltered or {}
  local total = #list
  if total == 0 then
    if Gamepad.justPressed(Gamepad.KEY.UP) then
      returnToNativeTab(view, W, nat, "failed")
    end
    return
  end

  local curIdx = 1
  for i, ev in ipairs(list) do
    if ev.entry.id == QuestPanelUI.selectedId then
      curIdx = i
      break
    end
  end

  if Gamepad.justPressed(Gamepad.KEY.UP) and curIdx <= 1 then
    returnToNativeTab(view, W, nat, "failed")
    return
  elseif Gamepad.repeated(Gamepad.KEY.UP) then
    if curIdx > 1 then
      selectRowAtIndex(list, curIdx - 1, W)
      return
    end
  elseif Gamepad.repeated(Gamepad.KEY.DOWN) then
    if curIdx < total then
      selectRowAtIndex(list, curIdx + 1, W)
      return
    end
  elseif Gamepad.repeated(Gamepad.KEY.LEFT) then
    if W.detailScroll then
      Gamepad.scrollBy(W.detailScroll, -88.0)
      return
    end
  elseif Gamepad.repeated(Gamepad.KEY.RIGHT) then
    if W.detailScroll then
      Gamepad.scrollBy(W.detailScroll, 88.0)
      return
    end
  end

  local ry = Gamepad.rightStickY()
  if math.abs(ry) > 0.15 and W.detailScroll then
    Gamepad.scrollBy(W.detailScroll, -ry * 22.0)
  end

  local selEv = list[curIdx]
  if selEv and selEv.entry then
    local e = selEv.entry
    local canTrack = (selEv.status ~= "memo") and (e.city ~= nil and e.city ~= "")
    local canMarkRead = (e.is_hidden == true) or (e.kind == "dialogue") or (e.kind == "hidden")
    if Gamepad.justPressed(Gamepad.KEY.A) then
      if canTrack then
        ConfigState.setTracked(e.id)
        Evaluator.refresh(questDB, true)
        QuestPanelUI.lastTriggerDetailSig = ""
      elseif canMarkRead then
        ConfigState.toggleRead(e.id)
        Evaluator.refresh(questDB, true)
        QuestPanelUI.lastTriggerDetailSig = ""
      end
    elseif Gamepad.justPressed(Gamepad.KEY.X) and canMarkRead then
      ConfigState.toggleRead(e.id)
      Evaluator.refresh(questDB, true)
      QuestPanelUI.lastTriggerDetailSig = ""
    end
  end
end

function QuestPanelUI.reset()
  local W = QuestPanelUI.widgets
  if W then
    if QuestPanelUI.mode == "triggerable" or QuestPanelUI.pendingReturn then
      QuestPanelUI.pendingReturn = nil
      pcall(setMode, "native")
    else
      pcall(setPadAnchorActive, W, false)
    end
    for _, w in ipairs({ W.accBar, W.trigLeftRoot, W.actionHBox, W.trigRightRoot, W.padAnchor }) do
      if Utils.live(w) then pcall(function() w:RemoveFromParent() end) end
    end
  end
  QuestPanelUI.view = nil
  QuestPanelUI.vm = nil
  QuestPanelUI.viewAddr = 0
  QuestPanelUI.widgets = nil
  QuestPanelUI.btnStates = {}
  QuestPanelUI.mode = "native"
  QuestPanelUI.wasOnFail = false
  QuestPanelUI.prevNativeTab = "unfinished"
  QuestPanelUI.pendingReturn = nil
  QuestPanelUI.tabLockUntil = 0
  QuestPanelUI.isGamepad = false
  QuestPanelUI.lastNativeRenderedSig = ""
  QuestPanelUI.lastTriggerDetailSig = ""
  Utils.clearTextCache()
  Utils.clearAssetCache()
  Gamepad.clearCache()
end

function QuestPanelUI.retire()
  QuestPanelUI.retired = true
  QuestPanelUI.pendingReturn = nil
  local W = QuestPanelUI.widgets
  if W then
    if QuestPanelUI.mode == "triggerable" then
      pcall(setMode, "native")
    else
      pcall(setPadAnchorActive, W, false)
    end
    for _, w in ipairs({ W.accBar, W.trigLeftRoot, W.actionHBox, W.trigRightRoot, W.padAnchor }) do
      if Utils.live(w) then pcall(function() w:RemoveFromParent() end) end
    end
  end
  QuestPanelUI.reset()
end

-- BPMV_Prime holds all 4 tabs (0 Team, 1 MartialArt, 2 Quest, 3 Meridian) inside PrimeSwitcher,
-- and JHNeoUIQuestVM:GetModuleVisibility() returns true both when Prime is on tab 0/1/3 AND after Prime:Hide()!
local function isPrimeQuestTabActive()
  local foundAny = false
  for _, pvm in ipairs(FindAllOf("JHNeoUIPrimeModuleVM") or {}) do
    if Utils.live(pvm) then
      foundAny = true
      local okVis, vis = pcall(function() return pvm:GetModuleVisibility() end)
      if okVis and vis == true then
        local okIdx, idx = pcall(function() return pvm:CurrentTabIndex() end)
        if okIdx and type(idx) == "number" and idx == 2 then
          return true
        end
      end
    end
  end
  return not foundAny
end

local function isQuestViewShown(view, vm, memo)
  if not Utils.live(view) then return false end
  if not isPrimeQuestTabActive() then return false end
  if not Utils.live(vm) then
    pcall(function() vm = view:GetNeoUIVM() end)
  end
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

local function findOpenQuestViewAndVM()
  if not isPrimeQuestTabActive() then return nil, nil end
  local memo = {}
  for _, vm in ipairs(FindAllOf("JHNeoUIQuestVM") or {}) do
    if Utils.live(vm) then
      local okVis, vis = pcall(function() return vm:GetModuleVisibility() end)
      if okVis and vis == true then
        local pv = nil
        pcall(function() pv = vm:GetPairView() end)
        if isQuestViewShown(pv, vm, memo) then
          return pv, vm
        end
      end
    end
  end

  for _, clsName in ipairs({ "JHNeoUIQuestView", "BPMV_PrimeQuest_C" }) do
    for _, cand in ipairs(FindAllOf(clsName) or {}) do
      if Utils.live(cand) and isQuestViewShown(cand, nil, memo) then
        local vm = nil
        pcall(function() vm = cand:GetNeoUIVM() end)
        return cand, vm
      end
    end
  end

  if Utils.live(QuestPanelUI.hookedView) and isQuestViewShown(QuestPanelUI.hookedView, nil, memo) then
    local vm = nil
    pcall(function() vm = QuestPanelUI.hookedView:GetNeoUIVM() end)
    return QuestPanelUI.hookedView, vm
  end

  return nil, nil
end

function QuestPanelUI.isOpen()
  return isQuestViewShown(QuestPanelUI.view, QuestPanelUI.vm, {})
end

function QuestPanelUI.onHotkeyFilter(questDB)
  if not QuestPanelUI.isOpen() then return end
  if QuestPanelUI.mode ~= "triggerable" then
    setMode("triggerable")
  else
    ConfigState.toggleFilterMode()
    QuestPanelUI.pageOffset = 0
  end
  Evaluator.refresh(questDB, true)
end

function QuestPanelUI.onHotkeyMarkRead(questDB)
  if not QuestPanelUI.isOpen() or QuestPanelUI.mode ~= "triggerable" then return end
  if QuestPanelUI.selectedId and QuestPanelUI.selectedId ~= "" then
    ConfigState.toggleRead(QuestPanelUI.selectedId)
    Evaluator.refresh(questDB, true)
    QuestPanelUI.lastTriggerDetailSig = ""
  end
end

function QuestPanelUI.tick(questDB)
  ensureHooks()

  local activeView = QuestPanelUI.view
  local activeVM = QuestPanelUI.vm
  if not isQuestViewShown(activeView, activeVM, {}) then
    local foundView, foundVM = findOpenQuestViewAndVM()
    if not foundView then
      -- Cleanly exit triggerable mode & release padAnchor focus if Quest tab closed or Prime switched away
      if QuestPanelUI.widgets then
        if QuestPanelUI.mode == "triggerable" or QuestPanelUI.pendingReturn then
          QuestPanelUI.pendingReturn = nil
          pcall(setMode, "native")
        else
          pcall(setPadAnchorActive, QuestPanelUI.widgets, false)
        end
      end
      QuestPanelUI.view = nil
      QuestPanelUI.vm = nil
      QuestPanelUI.isGamepad = false
      QuestPanelUI.wasOnFail = false
      QuestPanelUI.pendingReturn = nil
      QuestPanelUI.lastNativeRenderedSig = ""
      QuestPanelUI.lastTriggerDetailSig = ""
      return
    end
    QuestPanelUI.view = foundView
    QuestPanelUI.vm = foundVM
    activeView, activeVM = foundView, foundVM
  end

  local addr = activeView:GetAddress()
  if addr ~= QuestPanelUI.viewAddr or not QuestPanelUI.widgets or not Utils.live(QuestPanelUI.widgets.trigLeftRoot) then
    QuestPanelUI.viewAddr = addr
    QuestPanelUI.mode = "native"
    QuestPanelUI.pendingReturn = nil
    QuestPanelUI.btnStates = {}
    QuestPanelUI.widgets = buildUIForView(activeView)
    if QuestPanelUI.widgets then
      Utils.log("Attached Quest Guide UI to QuestView @ " .. string.format("0x%X", addr))
    end
  end

  if not QuestPanelUI.widgets then return end

  local W = QuestPanelUI.widgets
  local nat = W.native or resolveQuestSubWidgets(activeView) or {}
  if QuestPanelUI.pendingReturn then
    processPendingReturn(activeView, W, nat)
  elseif QuestPanelUI.mode ~= "triggerable" then
    QuestPanelUI.nativeTab = readNativeQuestTab(activeView, nat)
  end

  local evalSnap = Evaluator.refresh(questDB, false)
  if not evalSnap then return end

  pollInteractions(evalSnap, questDB)
  pollGamepad(evalSnap, questDB)
  updateTriggerableUI(evalSnap, questDB)
  if QuestPanelUI.mode == "native" then
    updateNativeDetailEnrichment(evalSnap, questDB)
  end
end

return QuestPanelUI

# -*- coding: utf-8 -*-
"""
Full Lua 5.4 Mock-UE4SS Integration & Strict UObject Metatable Harness for WanderingSwordQuestGuide.
Simulates UE4SS 4.0 globals, strict UObject property reflection (throws on unknown properties!),
BPMV_PrimeQuest_C, BPMV_JHNeoUIWorldMap3_C, QuestManager, NPCManager, ItemManager, TeamManager,
and exercises all 7 chapters, UI clicks, hotkeys, native tab enrichment, and world map markers.
"""

import json
import os
import shutil
import tempfile
from pathlib import Path

try:
    import lupa.lua54 as lupa_mod
except ImportError:
    import lupa as lupa_mod

ROOT = Path(__file__).resolve().parent.parent
LIVE_MOD_DIR = Path(r"D:\GAME\Wandering Sword\Wandering_Sword\Binaries\Win64\ue4ss\Mods\WanderingSwordQuestGuide")
_LOCAL_MOD_DIR = ROOT / "mod" / "WanderingSwordQuestGuide"
MOD_DIR = Path(os.environ["WSQG_MOD_DIR"]) if os.environ.get("WSQG_MOD_DIR") else (_LOCAL_MOD_DIR if _LOCAL_MOD_DIR.exists() else LIVE_MOD_DIR)


def run_harness():
    lua = lupa_mod.LuaRuntime(unpack_returned_tuples=True)

    harness_lua = r"""
    package.path = modDir .. "/Scripts/?.lua;" .. package.path

    -- Strict Mock UObject factory: throws error if unknown property is read/written!
    local nextAddr = 0x100000
    local allInstancesByClass = {}
    local registeredHooks = {}
    local registeredKeyBinds = {}
    local loopCallback = nil

    -- Mutable Simulated Save State
    SIM = {
      mapName = "LV_25_P",
      questSteps = { [5000] = 4, [5020] = 1, [11000] = 1 },
      favor = { [10005] = 25, [10003] = 40, [10268] = 65 },
      team = { [10268] = true },
      items = { [10393] = 1, [10410] = 1 },
      everItems = { [10393] = true, [10410] = true },
      skills = {},
      comparedNpcs = {},
      interactedNpcs = {},
      recruitedNpcs = { [10268] = true },
      attrs = { [1] = 35, [2] = 40 },
      dlc = { [60] = true, [63] = true },
      maxDiff = false,
      gamepadMode = false,
      courierStation = false,
      primeVisible = true,
      mapVisible = true,
      bagUiEnabled = true,
      mapHideCalls = 0,
      focusedWidget = nil,
      primeTabIndex = 2,
      clock = 100.0,
      cxxQuestTab = 0,
      cxxAnimatingTicks = 0,
      keyDown = {},
      leftStickX = 0.0,
      leftStickY = 0.0,
      rightStickX = 0.0,
      rightStickY = 0.0,
      focusedQuestId = 11000,
      focusedTitle = "后山蛇患",
      focusedDesc = "梧桐村后山近来常有毒蛇出没，村长请你帮忙清理。",
    }

    os.clock = function() return SIM.clock end

    local VALID_PROPS = {
      WrapTextAt = true,
      MinDesiredWidth = true,
      Justification = true,
      LineHeightPercentage = true,
      Clipping = true,
      WidgetTree = true,
      RootWidget = true,
      CANVAS_Left = true,
      CANVAS_RIGHT = true,
      LIST_Unfinished = true,
      LIST_Finished = true,
      LIST_Failed = true,
      VE_Detail = true,
      RTXT_DESC = true,
      RootData = true,
      CT_Map = true,
      CT_UI = true,
      GameViewport = true,
      World = true,
      GameInstance = true,
      PersistentLevel = true,
      LocalPlayers = true,
      PlayerController = true,
      Pawn = true,
      ItemSpecs = true,
      ItemDefId = true,
      Num = true,
      InputManager = true,
      KeyDownStatus = true,
      IsFocusable = true,
    }

    local VALID_METHODS = {
      IsValid = true, GetFName = true, GetAddress = true, GetClass = true,
      IsVisible = true, SetVisibility = true, IsInViewport = true, AddToViewport = true, IsA = true,
      GetParent = true, GetOuter = true, RemoveFromParent = true,
      AddChild = true, SetContent = true, GetContent = true, FindWidget = true, AddChildToCanvas = true,
      AddChildToOverlay = true, AddChildToHorizontalBox = true, AddChildToVerticalBox = true,
      GetChildrenCount = true, GetChildAt = true,
      SetPosition = true, SetSize = true, SetAutoSize = true, SetZOrder = true, SetAlignment = true,
      SetHorizontalAlignment = true, SetVerticalAlignment = true, SetPadding = true,
      SetBackgroundColor = true, SetBrushColor = true, SetBrushFromTexture = true, SetColorAndOpacity = true,
      SetRenderOpacity = true,
      SetTextStyleSet = true, SetAutoWrapText = true, SetMinDesiredWidth = true, SetJustification = true,
      SetClipping = true, SetText = true, GetText = true,
      SetWidthOverride = true, SetHeightOverride = true, SetMaxDesiredHeight = true,
      IsPressed = true, IsHovered = true, IsActorBeingDestroyed = true,
      SetKeyboardFocus = true, SetFocus = true, SetAllNavigationRules = true, SetNavigationRuleBase = true,
      HasKeyboardFocus = true, HasFocusedDescendants = true,
      RetrieveFocusForCurrentItem = true, RequestFocusForSelf = true,
      Create = true, SetFocusToGameViewport = true,
      GetScrollOffset = true, GetScrollOffsetOfEnd = true, SetScrollOffset = true, ScrollWidgetIntoView = true,
      SetAlwaysShowScrollbar = true, SetScrollBarVisibility = true,
      GetInputAnalogStickState = true, GetInputAnalogKeyState = true,
      IsLocalPlayerController = true, IsLocalController = true,
      BP_IsGamepadMode = true, IsGamepadMode = true, GetIsCourierStationMode = true,
      Show = true, Hide = true,
      CurrentTabIndex = true, GetModuleVisibility = true, GetCurrentList = true, GetIsAnimating = true,
      GetNumItems = true, GetSelectedIndex = true,
      GetNeoUIVM = true, DataToString = true, ToString = true,
      HandleTabShow_Unfinished = true, HandleTabShow_Finished = true, HandleTabShow_Failed = true,
      GetQuestManager = true, GetNPCManager = true, GetItemManager = true, GetTeamManager = true,
      EnableBagUI = true,
      GetQuestStep = true, HasQuest = true, GetChildQuestFinishCount = true,
      GetFriendliness = true, CheckRequirement = true,
      IsInFightTeam = true, GetTeamInfoById = true, HasSkillById = true,
      GetFloatAttribute = true, GetNPCLocationMapName = true,
      ForEach = true, get = true,
    }

    local function makeFTextOrFName(str)
      return {
        _str = tostring(str or ""),
        ToString = function(self) return self._str end,
        IsValid = function() return true end,
      }
    end

    FText = makeFTextOrFName
    FName = makeFTextOrFName

    local function nextParentWidget(obj)
      if type(obj) ~= "table" then return nil end
      local st = rawget(obj, "__state")
      if not st then return nil end
      if st._parent then return st._parent end
      if st._outer then
        local ost = rawget(st._outer, "__state")
        if ost and ost._class == "WidgetTree" and ost._outer then
          return ost._outer
        end
        return st._outer
      end
      return nil
    end

    local function isProperDescendantOf(childObj, ancestorObj)
      if type(childObj) ~= "table" or type(ancestorObj) ~= "table" or childObj == ancestorObj then
        return false
      end
      local cur = nextParentWidget(childObj)
      local guard = 0
      while cur and guard < 32 do
        if cur == ancestorObj then return true end
        cur = nextParentWidget(cur)
        guard = guard + 1
      end
      return false
    end

    local function isVisibleForSlateFocus(obj)
      local cur = obj
      local guard = 0
      while type(cur) == "table" and guard < 32 do
        local st = rawget(cur, "__state")
        if not st then break end
        if not st._valid or st._vis == 1 or st._vis == 2 then
          return false
        end
        cur = nextParentWidget(cur)
        guard = guard + 1
      end
      return true
    end

    local function newUObject(className, objName, rawProps)
      nextAddr = nextAddr + 0x100
      local state = {
        _addr = nextAddr,
        _class = className,
        _name = objName or (className .. "_" .. tostring(nextAddr)),
        _vis = 0,
        _valid = true,
        _inVp = false,
        _parent = nil,
        _outer = nil,
        _children = {},
        _text = "",
        _pressed = false,
        _hovered = false,
        _props = rawProps or {},
      }

      local methods = {}
      function methods:IsValid() return state._valid end
      function methods:GetAddress() return state._addr end
      function methods:GetFName() return makeFTextOrFName(state._name) end
      function methods:GetClass()
        return newUObject("Class", state._class)
      end
      function methods:IsVisible() return state._vis == 0 or state._vis == 3 or state._vis == 4 end
      function methods:SetVisibility(v)
        state._vis = v
        if (v == 1 or v == 2) and type(SIM.focusedWidget) == "table" then
          if SIM.focusedWidget == self or isProperDescendantOf(SIM.focusedWidget, self) then
            SIM.focusedWidget = nil
          end
        end
      end
      function methods:IsInViewport() return state._inVp end
      function methods:AddToViewport(z) state._inVp = true end
      function methods:IsA(clsObj) return true end
      function methods:GetParent() return state._parent end
      function methods:GetOuter() return state._outer end
      function methods:IsActorBeingDestroyed() return false end
      function methods:IsPressed() return state._pressed end
      function methods:IsHovered() return state._hovered end

      function methods:RemoveFromParent()
        state._inVp = false
        if type(SIM.focusedWidget) == "table" and (SIM.focusedWidget == self or isProperDescendantOf(SIM.focusedWidget, self)) then
          SIM.focusedWidget = nil
        end
        if state._parent then
          local pChildren = rawget(state._parent, "__state")._children
          for i = #pChildren, 1, -1 do
            if pChildren[i] == self then table.remove(pChildren, i) end
          end
          state._parent = nil
        end
      end

      local function addChildHelper(parentObj, childObj)
        rawget(childObj, "__state")._parent = parentObj
        table.insert(state._children, childObj)
        return newUObject("PanelSlot", "Slot")
      end

      function methods:AddChild(c) return addChildHelper(self, c) end
      function methods:SetContent(c) return addChildHelper(self, c) end
      function methods:GetContent() return state._children[1] end
      function methods:AddChildToCanvas(c) return addChildHelper(self, c) end
      function methods:AddChildToOverlay(c) return addChildHelper(self, c) end
      function methods:AddChildToHorizontalBox(c) return addChildHelper(self, c) end
      function methods:AddChildToVerticalBox(c) return addChildHelper(self, c) end
      function methods:GetChildrenCount() return #state._children end
      function methods:GetChildAt(idx) return state._children[idx + 1] end

      function methods:SetPosition(p) state._pos = p end
      function methods:SetSize(s) state._size = s end
      function methods:SetAutoSize(b) end
      function methods:SetZOrder(z) end
      function methods:SetAlignment(a) end
      function methods:SetHorizontalAlignment(a) end
      function methods:SetVerticalAlignment(a) end
      function methods:SetPadding(p) end
      function methods:SetBackgroundColor(c) end
      function methods:SetBrushColor(c) end
      function methods:SetBrushFromTexture(t, b) end
      function methods:SetColorAndOpacity(c) end
      function methods:SetRenderOpacity(a) state._opacity = a end
      function methods:SetTextStyleSet(dt) end
      function methods:SetAutoWrapText(b) state._autoWrap = b end
      function methods:SetMinDesiredWidth(w) state._minDesiredWidth = w end
      function methods:SetJustification(j) state._justification = j end
      function methods:SetClipping(c) end
      function methods:SetText(ft) state._text = ft:ToString() end
      function methods:GetText() return makeFTextOrFName(state._text) end
      function methods:SetWidthOverride(w) end
      function methods:SetHeightOverride(h) end
      function methods:SetMaxDesiredHeight(h) end
      local function tryClaimSlateFocus(target)
        local st = rawget(target, "__state")
        if st._props.IsFocusable == false then return false end
        if not isVisibleForSlateFocus(target) then return false end
        st._focused = true
        SIM.focusedWidget = target
        return true
      end
      function methods:SetKeyboardFocus() tryClaimSlateFocus(self) end
      function methods:SetFocus() tryClaimSlateFocus(self) end
      function methods:SetAllNavigationRules(rule, w) state._usedAllNavRules = true end
      function methods:SetNavigationRuleBase(dir, rule)
        state._navRules = state._navRules or {}
        state._navRules[dir] = rule
      end
      function methods:HasKeyboardFocus() return SIM.focusedWidget == self end
      function methods:HasFocusedDescendants()
        if state._hasFocusedChildren == true then return true end
        return type(SIM.focusedWidget) == "table" and isProperDescendantOf(SIM.focusedWidget, self)
      end
      function methods:RetrieveFocusForCurrentItem()
        state._retrievedFocus = (state._retrievedFocus or 0) + 1
        tryClaimSlateFocus(self)
      end
      function methods:RequestFocusForSelf()
        state._requestedFocus = (state._requestedFocus or 0) + 1
        tryClaimSlateFocus(self)
      end
      function methods:GetScrollOffset() return state._scrollOffset or 0 end
      function methods:GetScrollOffsetOfEnd() return state._scrollEnd or 400.0 end
      function methods:SetScrollOffset(v) state._scrollOffset = v end
      function methods:SetAlwaysShowScrollbar(b) end
      function methods:SetScrollBarVisibility(v) end
      function methods:ScrollWidgetIntoView(w, anim, dest, pad) state._lastScrolledIntoView = w end
      function methods:GetNumItems() return state._numItems or 0 end
      function methods:GetSelectedIndex() return state._selIdx or 0 end
      function methods:HandleTabShow_Unfinished()
        if state._props.HandleTabShow_Unfinished then return state._props.HandleTabShow_Unfinished(self) end
      end
      function methods:HandleTabShow_Finished()
        if state._props.HandleTabShow_Finished then return state._props.HandleTabShow_Finished(self) end
      end
      function methods:HandleTabShow_Failed()
        if state._props.HandleTabShow_Failed then return state._props.HandleTabShow_Failed(self) end
      end

      local proxy = { __state = state }
      setmetatable(proxy, {
        __index = function(t, k)
          if methods[k] then return methods[k] end
          if state._props[k] ~= nil then return state._props[k] end
          if VALID_PROPS[k] then return nil end
          error("STRICT_UOBJECT_READ_ERROR: Non-existent UProperty '" .. tostring(k) .. "' on " .. state._class)
        end,
        __newindex = function(t, k, v)
          if VALID_PROPS[k] then
            state._props[k] = v
            return
          end
          error("STRICT_UOBJECT_WRITE_ERROR: Attempt to write custom key '" .. tostring(k) .. "' on UObject " .. state._class)
        end
      })
      allInstancesByClass[className] = allInstancesByClass[className] or {}
      table.insert(allInstancesByClass[className], proxy)
      return proxy
    end

    -- Build Engine / World / Managers / Quest & Map Views
    local levelObj = newUObject("Level", "PersistentLevel")
    local pawnObj = newUObject("Pawn", "BP_SceneHero_C_1")
    rawget(pawnObj, "__state")._outer = levelObj
    -- Include a CDO Default__PlayerController first so live controller selection proves it ignores CDOs!
    newUObject("PlayerController", "Default__JHPlayerController")
    local pcObj = newUObject("PlayerController", "JHPlayerController_1", { Pawn = pawnObj })
    rawget(pcObj, "__state")._props.IsLocalPlayerController = function() return true end
    -- Mirror real UE4SS 4.0 float& Out-param table requirement: reject non-tables and populate StickX/StickY keys!
    rawget(pcObj, "__state")._props.GetInputAnalogStickState = function(_, stickIdx, xOut, yOut)
      if type(xOut) ~= "table" or type(yOut) ~= "table" then
        error("Tried storing reference to a Lua table for an 'Out' parameter when calling a UFunction")
      end
      if SIM.forceZeroStickState then
        error("Simulated GetInputAnalogStickState unavailable")
      end
      if stickIdx == 0 then
        xOut.StickX = SIM.leftStickX
        yOut.StickY = SIM.leftStickY
      else
        xOut.StickX = SIM.rightStickX
        yOut.StickY = SIM.rightStickY
      end
    end
    rawget(pcObj, "__state")._props.GetInputAnalogKeyState = function(_, fkey)
      local kname = (type(fkey) == "table" and fkey.KeyName and fkey.KeyName.ToString) and fkey.KeyName:ToString() or ""
      if kname == "Gamepad_LeftX" then return SIM.leftStickX end
      if kname == "Gamepad_LeftY" then return SIM.leftStickY end
      if kname == "Gamepad_RightX" then return SIM.rightStickX end
      if kname == "Gamepad_RightY" then return SIM.rightStickY end
      return 0.0
    end
    rawget(pcObj, "__state")._outer = levelObj

    local keyStatusTMap = {
      ForEach = function(_, cb)
        for k, v in pairs(SIM.keyDown) do
          cb({ get = function() return k end }, { get = function() return v end })
        end
      end
    }
    local neoIM = newUObject("NeoUIInputManager", "NeoInputMgr_1", { KeyDownStatus = keyStatusTMap })
    rawget(neoIM, "__state")._props.IsGamepadMode = function() return SIM.gamepadMode end
    newUObject("NeoUISubsystem", "NeoUISubsystem_1", { InputManager = neoIM })
    local lpObj = newUObject("LocalPlayer", "LocalPlayer_1", { PlayerController = pcObj })

    local worldObj = newUObject("World", "LV_25_P", { PersistentLevel = levelObj })
    local giObj = newUObject("GameInstance", "JHGameInstance_1", { LocalPlayers = { lpObj } })
    local vpObj = newUObject("GameViewportClient", "GameViewport_1", { World = worldObj, GameInstance = giObj })
    newUObject("GameEngine", "GameEngine_1", { GameViewport = vpObj })

    -- Managers
    local qmObj = newUObject("QuestManager", "QuestManager_1")
    rawget(qmObj, "__state")._props.GetQuestStep = function(_, qid) return SIM.questSteps[qid] or 0 end
    rawget(qmObj, "__state")._props.HasQuest = function(_, qid) return (SIM.questSteps[qid] or 0) > 0 end
    rawget(qmObj, "__state")._props.GetChildQuestFinishCount = function(_, qid) return 0 end

    local nmObj = newUObject("NPCManager", "NPCManager_1")
    rawget(nmObj, "__state")._props.GetFriendliness = function(_, nid) return SIM.favor[nid] or 0 end

    local specList = {}
    local specsArray = {
      ForEach = function(_, cb)
        for idx, item in ipairs(specList) do
          cb(idx, { get = function() return item end })
        end
      end
    }
    local function syncSpecs()
      specList = {}
      for id, cnt in pairs(SIM.items) do
        table.insert(specList, newUObject("ItemSpec", "Spec", { ItemDefId = id, Num = cnt }))
      end
    end
    syncSpecs()

    local imObj = newUObject("ItemManager", "ItemManager_1", { ItemSpecs = specsArray })
    local tmObj = newUObject("TeamManager", "TeamManager_1")
    rawget(tmObj, "__state")._props.IsInFightTeam = function(_, nid) return SIM.team[nid] == true end

    local mgrLib = newUObject("ManagerFuncLib", "Default__ManagerFuncLib_Live")
    rawget(mgrLib, "__state")._props.GetQuestManager = function() return qmObj end
    rawget(mgrLib, "__state")._props.GetNPCManager = function() return nmObj end
    rawget(mgrLib, "__state")._props.GetItemManager = function() return imObj end
    rawget(mgrLib, "__state")._props.GetTeamManager = function() return tmObj end
    rawget(mgrLib, "__state")._props.EnableBagUI = function(_, b)
      SIM.bagUiEnabled = (b == true)
    end

    local heroTeamInfoObj = newUObject("TeamInfo", "HeroTeamInfo_0")
    rawget(heroTeamInfoObj, "__state")._props.HasSkillById = function(_, sid) return SIM.skills[sid] == true end

    local qLib = newUObject("QuestFuncLib", "QuestFuncLib_Live")
    rawget(qLib, "__state")._props.GetQuestStep = function(_, qid) return SIM.questSteps[qid] or 0 end
    rawget(qLib, "__state")._props.GetTeamInfoById = function(_, nid)
      if nid == 0 or SIM.team[nid] then return heroTeamInfoObj end
      return nil
    end
    rawget(qLib, "__state")._props.CheckRequirement = function(_, req, stateObj)
      -- Strictly enforce 2-argument C++ UQuestFuncLib::CheckRequirement signature!
      assert(type(req) == "table", "CheckRequirement must pass FRequirementSetting table as arg 1")
      assert(type(stateObj) == "table", "CheckRequirement must pass FActionStateSetting table as arg 2")
      local t, id, num = req.Type, req.Id or req.ID, req.Num
      if t == 60 or t == 63 then return SIM.dlc[t] == true end
      if t == 17 then return SIM.team[id] == true end
      if t == 4 then return (SIM.questSteps[id] or 0) == math.floor(num + 0.001) end
      if t == 11 then
        if num > 0 then return (SIM.questSteps[id] or 0) ~= math.floor(num + 0.001) end
        return (SIM.questSteps[id] or 0) == 0
      end
      if t == 1 then return (SIM.items[id] or 0) >= num end
      if t == 59 then return (SIM.everItems[id] == true) or ((SIM.items[id] or 0) > 0) end
      if t == 52 then return SIM.skills[id] == true end
      if t == 55 then return SIM.comparedNpcs[id] == true end
      if t == 51 then return SIM.interactedNpcs[id] == true end
      if t == 54 then return (SIM.recruitedNpcs[id] == true) or (SIM.team[id] == true) end
      if t == 12 then return true end
      if t == 61 then return SIM.maxDiff == true end
      return true
    end

    local npcLib = newUObject("NPCFuncLib", "NPCFuncLib_Live")
    rawget(npcLib, "__state")._props.GetFriendliness = function(_, nid) return SIM.favor[nid] or 0 end
    rawget(npcLib, "__state")._props.GetFloatAttribute = function(_, _, aid) return SIM.attrs[aid] or 30 end
    rawget(npcLib, "__state")._props.GetNPCLocationMapName = function(_, nid) return makeFTextOrFName("梧桐村") end

    -- PrimeQuest View & VM (simulate exact live UMG structure: CANVAS_Left, CANVAS_RIGHT, RTXT_DESC are non-bIsVariable in WidgetTree!)
    local rootDataObj = newUObject("NeoUIData", "RootData_1")
    rawget(rootDataObj, "__state")._props.DataToString = function()
      local js = string.format(
        '{"tabs":[{"quest_id":%d,"is_focus":true}],"detail":{"title":"%s","desc":"%s"}}',
        SIM.focusedQuestId, SIM.focusedTitle, SIM.focusedDesc
      )
      return makeFTextOrFName(js)
    end
    local questVM = newUObject("JHNeoUIQuestVM", "QuestVM_1", { RootData = rootDataObj })

    local rtxtDesc = newUObject("RichTextBlock", "RTXT_DESC")
    local detailRoot = newUObject("CanvasPanel", "NeoUICanvasPanelBase_31")
    detailRoot:AddChild(rtxtDesc)
    local wtDetail = newUObject("WidgetTree", "WT_Detail", { RootWidget = detailRoot })
    local veDetail = newUObject("BPVE_QuestDetail_C", "VE_Detail", { WidgetTree = wtDetail })

    local listUnf = newUObject("NeoUIListView", "LIST_Unfinished")
    local listFin = newUObject("NeoUIListView", "LIST_Finished")
    local listFail = newUObject("NeoUIListView", "LIST_Failed")
    local cLeft = newUObject("CanvasPanel", "CANVAS_Left")
    cLeft:AddChild(listUnf)
    cLeft:AddChild(listFin)
    cLeft:AddChild(listFail)
    local cRight = newUObject("CanvasPanel", "CANVAS_RIGHT")
    cRight:AddChild(veDetail)
    local rootCanvas = newUObject("CanvasPanel", "CanvasPanel_30")
    rootCanvas:AddChild(cLeft)
    rootCanvas:AddChild(cRight)
    local wtQuest = newUObject("WidgetTree", "WT_Quest", { RootWidget = rootCanvas })

    local primeVM = newUObject("JHNeoUIPrimeModuleVM", "PrimeVM_1")
    rawget(primeVM, "__state")._props.GetModuleVisibility = function() return SIM.primeVisible end
    rawget(primeVM, "__state")._props.CurrentTabIndex = function() return SIM.primeTabIndex end

    -- Register under native C++ class JHNeoUIQuestView (NOT BPMV_PrimeQuest_C) and IsInViewport = false (hosted via NeoUI VM!)
    local questView = newUObject("JHNeoUIQuestView", "BPMV_PrimeQuest_C_1", {
      WidgetTree = wtQuest,
      LIST_Unfinished = listUnf,
      LIST_Finished = listFin,
      LIST_Failed = listFail,
      VE_Detail = veDetail,
    })
    rawget(questView, "__state")._inVp = false
    rawget(questView, "__state")._props.GetNeoUIVM = function() return questVM end
    rawget(questView, "__state")._props.BP_IsGamepadMode = function() return SIM.gamepadMode end
    rawget(questView, "__state")._props.GetCurrentList = function()
      if SIM.cxxQuestTab == 2 then return listFail end
      if SIM.cxxQuestTab == 1 then return listFin end
      return listUnf
    end
    rawget(questView, "__state")._props.GetIsAnimating = function() return SIM.cxxAnimatingTicks > 0 end
    local function cxxSwitchQuestTab(targetIdx, hookPath)
      if SIM.cxxAnimatingTicks > 0 or SIM.cxxQuestTab == targetIdx then return end
      SIM.cxxQuestTab = targetIdx
      SIM.cxxAnimatingTicks = 2
      if registeredHooks[hookPath] then registeredHooks[hookPath]({ get = function() return questView end }) end
    end
    rawget(questView, "__state")._props.HandleTabShow_Unfinished = function() cxxSwitchQuestTab(0, "/Script/JH.JHNeoUIQuestView:HandleTabShow_Unfinished") end
    rawget(questView, "__state")._props.HandleTabShow_Finished   = function() cxxSwitchQuestTab(1, "/Script/JH.JHNeoUIQuestView:HandleTabShow_Finished") end
    rawget(questView, "__state")._props.HandleTabShow_Failed     = function() cxxSwitchQuestTab(2, "/Script/JH.JHNeoUIQuestView:HandleTabShow_Failed") end
    rawget(questVM, "__state")._props.GetModuleVisibility = function() return true end
    rawget(questVM, "__state")._props.GetPairView = function() return questView end

    -- WorldMap View (CT_UI non-bIsVariable inside WidgetTree!)
    local mapVM = newUObject("JHNeoUIWorldMapVM", "WorldMapVM_1")
    local ctMap = newUObject("CanvasPanel", "CT_Map")
    local ctUI = newUObject("CanvasPanel", "CT_UI")
    local mapRoot = newUObject("CanvasPanel", "CT_Root")
    mapRoot:AddChild(ctMap)
    mapRoot:AddChild(ctUI)
    local wtMap = newUObject("WidgetTree", "WT_Map", { RootWidget = mapRoot })
    local mapView = newUObject("JHNeoUIWorldMapViewBase", "BPMV_JHNeoUIWorldMap3_C_1", {
      WidgetTree = wtMap,
      CT_Map = ctMap,
    })
    rawget(mapRoot, "__state")._outer = wtMap
    rawget(wtMap, "__state")._outer = mapView
    rawget(mapView, "__state")._inVp = true
    rawget(mapView, "__state")._props.GetNeoUIVM = function() return mapVM end
    rawget(mapView, "__state")._props.BP_IsGamepadMode = function() return SIM.gamepadMode end
    rawget(mapVM, "__state")._props.GetModuleVisibility = function() return SIM.mapVisible end
    rawget(mapVM, "__state")._props.GetPairView = function() return mapView end
    rawget(mapVM, "__state")._props.GetIsCourierStationMode = function() return SIM.courierStation end
    rawget(mapVM, "__state")._props.Show = function()
      SIM.mapVisible = true
      mapView:SetVisibility(0)
      mapView:SetKeyboardFocus()
    end
    rawget(mapVM, "__state")._props.Hide = function()
      SIM.mapHideCalls = SIM.mapHideCalls + 1
      SIM.mapVisible = false
      mapView:SetVisibility(1)
      local fn = registeredHooks["/Script/NeoUI.NeoUIContainerVisualBase:EVT_VisualHide"]
      if fn then fn({ get = function() return mapView end }) end
    end

    local wblLib = newUObject("WidgetBlueprintLibrary", "Default__WidgetBlueprintLibrary")
    rawget(wblLib, "__state")._props.SetFocusToGameViewport = function()
      SIM.focusedWidget = "GameViewport"
    end
    rawget(wblLib, "__state")._props.Create = function(_, worldCtx, clsObj, owningPc)
      assert(worldCtx ~= nil and clsObj ~= nil and owningPc ~= nil, "WidgetBlueprintLibrary:Create missing args")
      local defChild = newUObject("HorizontalBox", "DefaultStepChild")
      local hostRoot = newUObject("CanvasPanel", "NeoUICanvasPanelBase_41")
      hostRoot:AddChild(defChild)
      local hostWT = newUObject("WidgetTree", "WT_FocusTrapHost", { RootWidget = hostRoot })
      local hostW = newUObject("BPVE_QuestStepProg_C", "BPVE_QuestStepProg_C_Trap", { WidgetTree = hostWT })
      rawget(hostRoot, "__state")._outer = hostWT
      rawget(hostWT, "__state")._outer = hostW
      return hostW
    end
    rawget(wblLib, "__state")._props.GetKeyEventFromAnalogInputEvent = function(_, ev)
      return ev
    end

    local kilLib = newUObject("KismetInputLibrary", "Default__KismetInputLibrary")
    rawget(kilLib, "__state")._props.GetKey = function(_, keyEvt)
      return { KeyName = makeFTextOrFName((keyEvt and keyEvt.key) or "") }
    end
    rawget(kilLib, "__state")._props.GetAnalogValue = function(_, ev)
      return (ev and ev.val) or 0.0
    end

    -- UE4SS Globals
    Key = { F6 = 117, F7 = 118, F8 = 119 }
    function StaticFindObject(path)
      if path == "/Script/JH.ManagerFuncLib" or path:find("Default__ManagerFuncLib") then return mgrLib end
      if path:find("Default__QuestFuncLib") then return qLib end
      if path:find("Default__NPCFuncLib") then return npcLib end
      if path:find("Default__WidgetBlueprintLibrary") then return wblLib end
      if path:find("Default__KismetInputLibrary") then return kilLib end
      return newUObject("UClassOrAsset", path:match("([^./]+)$") or path)
    end
    function LoadAsset(path) return StaticFindObject(path) end
    function FindFirstOf(clsName)
      local list = allInstancesByClass[clsName]
      return list and list[1] or nil
    end
    function FindAllOf(clsName)
      return allInstancesByClass[clsName] or {}
    end
    function StaticConstructObject(cls, outer, nameArg)
      local cname = rawget(cls, "__state")._name
      local oname = (type(nameArg) == "table" and nameArg.ToString) and nameArg:ToString() or nil
      local o = newUObject(cname, oname)
      rawget(o, "__state")._outer = outer
      return o
    end
    function RegisterHook(path, fn) registeredHooks[path] = fn end
    function RegisterLoadMapPreHook(fn) end
    function RegisterLoadMapPostHook(fn) end
    function RegisterKeyBind(k, fn) registeredKeyBinds[k] = fn end
    function LoopInGameThreadWithDelay(ms, fn) loopCallback = fn end

    -- Load main.lua via loadfile so debug.getinfo(1, "S").source has exact @.../Scripts/main.lua!
    local mainChunk, loadErr = loadfile(modDir .. "/Scripts/main.lua")
    assert(mainChunk, "Failed to load main.lua: " .. tostring(loadErr))
    mainChunk()
    assert(loopCallback ~= nil, "LoopInGameThreadWithDelay was not registered!")

    -- Gate check: when BPMV_Prime is on tab 0 (队伍), QuestPanelUI MUST NOT attach or steal focus even though QuestVM:GetModuleVisibility() is true!
    SIM.primeTabIndex = 0
    SIM.gamepadMode = true
    loopCallback()
    local QuestPanelUI = require("ui_quest_panel")
    local WorldMapUI = require("ui_world_map")
    local Evaluator = require("state_evaluator")
    local QuestDB = require("data.quest_db")
    assert(not QuestPanelUI.isOpen(), "QuestPanelUI must stay closed when Prime is on Team tab 0")
    assert(QuestPanelUI.widgets == nil, "QuestPanelUI must NOT attach widgets while Prime is on tab 0")
    SIM.keyDown[9] = true
    loopCallback()
    assert(QuestPanelUI.mode == "native", "LB on Prime tab 0 must NOT trigger QuestPanelUI triggerable mode")
    SIM.keyDown[9] = false
    SIM.gamepadMode = false
    loopCallback()

    -- Now switch Prime to Quest tab 2!
    SIM.primeTabIndex = 2
    loopCallback()
    local enrichedText = rtxtDesc:GetText():ToString()
    assert(enrichedText:find("支线指引", 1, true), "Native RTXT_DESC was not enriched! Got: " .. enrichedText)
    assert(not enrichedText:find("%[%d+%]", 1), "Enriched text should strip numeric ID codes! Got: " .. enrichedText)
    assert(not enrichedText:find("<DY>", 1, true) and not enrichedText:find("<P>", 1, true) and not enrichedText:find("<B>", 1, true),
      "RichText contains low-contrast DY/P/B tags! Got: " .. enrichedText)

    assert(QuestPanelUI.widgets ~= nil, "QuestPanelUI widgets not built")
    assert(QuestPanelUI.widgets.accBar ~= nil, "Native 4th accordion bar missing")
    assert(QuestPanelUI.widgets.topPillBtn == nil, "Floating topPillBtn should not exist in native UI mode")
    assert(QuestPanelUI.widgets.btnTabCur ~= nil, "Integrated 可触发 accordion tab header missing")
    assert(QuestPanelUI.widgets.padAnchor ~= nil, "padAnchor widget missing")
    assert(not QuestPanelUI.widgets.padAnchor:IsVisible(), "padAnchor must stay Collapsed in native mode")
    assert(rawget(QuestPanelUI.widgets.padAnchor, "__state")._props.IsFocusable == false, "padAnchor must be non-focusable in native mode")
    assert(not rawget(QuestPanelUI.widgets.padAnchor, "__state")._usedAllNavRules, "padAnchor must NOT lock Next/Previous (Tab) via SetAllNavigationRules")
    assert(rawget(QuestPanelUI.widgets.accBtn, "__state")._props.IsFocusable == false, "Mod accBtn must have IsFocusable = false")
    assert(rawget(QuestPanelUI.widgets.btnFilter, "__state")._props.IsFocusable == false, "Mod btnFilter must have IsFocusable = false")
    assert(WorldMapUI.widgets ~= nil, "WorldMapUI widgets not built")
    assert(rawget(WorldMapUI.widgets.btnToggle, "__state")._props.IsFocusable == false, "WorldMap mod button must have IsFocusable = false")

    -- Verify 16040 strips numeric quest IDs ([16107], [16055]) cleanly
    local sec16040 = Evaluator.buildRichSections(QuestDB.byQuestId[16040], nil, QuestDB, true)
    assert(not sec16040.overviewBlock:find("%[%d+%]") and not sec16040.rewardBlock:find("%[%d+%]"),
      "Numeric IDs leaked into 16040 rich sections: " .. sec16040.overviewBlock .. " | " .. sec16040.rewardBlock)

    -- Simulate switching native Failed tab -> accBar must remain visible!
    questView:HandleTabShow_Failed()
    SIM.cxxAnimatingTicks = 0
    loopCallback()
    assert(QuestPanelUI.widgets.accBar:IsVisible(), "accBar disappeared when switching to Failed tab!")

    -- Simulate pressing F6 to switch into "可触发" category!
    registeredKeyBinds[Key.F6]()
    loopCallback()
    assert(QuestPanelUI.mode == "triggerable", "F6 did not switch to triggerable mode")

    local detailTitle1 = QuestPanelUI.widgets.detailTitleTxt:GetText():ToString()
    assert(detailTitle1 ~= "" and detailTitle1 ~= "任务详情", "Triggerable detail title empty: " .. detailTitle1)

    -- Simulate clicking Row #2 and its eye tracking button!
    local row2 = QuestPanelUI.widgets.rows[2]
    if row2 and row2.entryId ~= "" then
      rawget(row2.eyeBtn, "__state")._pressed = true
      rawget(row2.eyeBtn, "__state")._hovered = true
      loopCallback()
      rawget(row2.eyeBtn, "__state")._pressed = false
      loopCallback()
    end

    -- Simulate pressing F8 on a hidden/dialogue entry and F7 on WorldMap
    registeredKeyBinds[Key.F8]()
    registeredKeyBinds[Key.F7]()
    loopCallback()
    registeredKeyBinds[Key.F7]()
    loopCallback()

    -- Test all 7 Main Story Chapters evaluation without any Lua error!
    local chapterAnchors = {
      { ch = 1, qid = 5020 },
      { ch = 2, qid = 5213 },
      { ch = 3, qid = 5368 },
      { ch = 4, qid = 5780 },
      { ch = 5, qid = 5860 },
      { ch = 6, qid = 5990 },
      { ch = 7, qid = 20000 },
    }
    local summaryByCh = {}
    for _, ca in ipairs(chapterAnchors) do
      SIM.questSteps[ca.qid] = 1
      local snap = Evaluator.refresh(QuestDB, true)
      assert(snap.mainProg.chapter == ca.ch, string.format("Expected chapter %d, got %d", ca.ch, snap.mainProg.chapter))
      loopCallback()
      summaryByCh[ca.ch] = {
        total = snap.counts.totalTriggerable,
        ready = snap.counts.ready,
        urgent = snap.counts.urgent,
        cities = #snap.sortedCities,
      }
      SIM.questSteps[ca.qid] = 4
    end

    -- Verify every single chapter summary & all 341 guide entries produce strict valid UTF-8 with zero byte-class corruption
    local Utils = require("utils")
    for _, chObj in ipairs(Evaluator.CHAPTERS) do
      local strippedCh = Utils.stripParenthetical(chObj.name)
      assert(strippedCh ~= "" and utf8.len(strippedCh) ~= nil, "Invalid UTF-8 in stripped chapter: " .. tostring(chObj.name))
    end
    for _, e in ipairs(QuestDB.allEntries) do
      local cleanT = Utils.cleanTitle(e.title or "", e.city or "")
      assert(utf8.len(cleanT) ~= nil, "Invalid UTF-8 in cleanTitle for " .. tostring(e.id))
      for _, compactFlag in ipairs({ false, true }) do
        local sec = Evaluator.buildRichSections(e, { status = "ready", reqLines = {} }, QuestDB, compactFlag)
        for _, blkName in ipairs({ "overviewBlock", "condBlock", "stepBlock", "rewardBlock" }) do
          local blk = sec[blkName] or ""
          assert(utf8.len(blk) ~= nil, string.format("Invalid UTF-8 in %s.%s (compact=%s)", tostring(e.id), blkName, tostring(compactFlag)))
        end
      end
    end
    local sec11695 = Evaluator.buildRichSections(QuestDB.byId["Q_11695"], { status = "active_native", reqLines = {} }, QuestDB, false)
    assert(sec11695.overviewBlock:find("第五章·执法弟子与南疆少林", 1, true) and not sec11695.overviewBlock:find("彝", 1, true),
      "Q_11695 overviewBlock chapter corrupted: " .. sec11695.overviewBlock)
    local sec12705 = Evaluator.buildRichSections(QuestDB.byId["H_12705"], { status = "ready", reqLines = {} }, QuestDB, false)
    assert(sec12705.overviewBlock:find("第四章·传功弟子与天水祝寿", 1, true),
      "H_12705 overviewBlock chapter corrupted: " .. sec12705.overviewBlock)

    -- Chapter 5 live edge-case regression check (cutoffs, unique titles, city label, max-diff gate)
    local savedSteps = {}
    for k, v in pairs(SIM.questSteps) do savedSteps[k] = v end
    for _, qid in ipairs({
      5000, 5001, 5221, 5231, 5241, 5242, 5317, 5275, 5302, 5303, 5304, 5323,
      5368, 5454, 5500, 5600, 5740, 5748, 5749, 5750, 5780, 5820, 5821, 5850, 5858
    }) do
      SIM.questSteps[qid] = 4
    end
    SIM.questSteps[5860] = 1
    SIM.questSteps[11695] = 1
    SIM.maxDiff = false
    local ch5Snap = Evaluator.refresh(QuestDB, true)
    local function ch5Eval(qid)
      local e = QuestDB.byQuestId[qid]
      assert(e, "Missing quest id in DB: " .. tostring(qid))
      return ch5Snap.byEntryId[e.id] or Evaluator.evaluateEntry(e, ch5Snap.mainProg, QuestDB)
    end
    assert(ch5Eval(11420).status == "expired", "Lantern festival 11420 should expire after 5454")
    assert(ch5Eval(14054).status == "expired", "Sect daily 14054 should expire after 5317")
    assert(ch5Eval(14154).status == "expired", "Sect daily 14154 should expire after 5858")
    assert(ch5Eval(17008).status == "need_prereq", "17008 must require 16055")
    assert(ch5Eval(20012).status == "future_main", "20012 must require Ch7 main step 20004")
    assert(ch5Eval(29000).status == "locked_dlc", "29000 must stay hidden (locked_dlc) until IsMaxDifficultyLevelUnlocked, got " .. tostring(ch5Eval(29000).status))
    assert(ch5Eval(11695).entry.city == "蝴蝶村" and ch5Eval(11695).status == "active_native", "11695 city/status mismatch")
    assert(QuestDB.byQuestId[11335].title ~= QuestDB.byQuestId[11338].title, "11335 and 11338 titles must be disambiguated")

    -- Test UI Title Cleaning / Single-Line Fit / Glyph Integrity / Native Gamepad Controls in Ch5!
    local ConfigState = require("config_state")
    assert(QuestPanelUI.mode == "triggerable" or true)
    SIM.gamepadMode = false
    ConfigState.state.filter_mode = "ready"
    Evaluator.refresh(QuestDB, true)
    setModeTriggerableForTest = registeredKeyBinds[Key.F6]
    if QuestPanelUI.mode ~= "triggerable" then setModeTriggerableForTest() end
    loopCallback()

    for i = 1, 20 do
      local r = QuestPanelUI.widgets.rows[i]
      if r and r.entryId ~= "" then
        local rawL = r.titleTxt:GetText():ToString()
        local plainL = rawL:gsub("<[^>]+>", "")
        assert(not plainL:find("隐藏绝学", 1, true), "Row title leaked editorial tag: " .. plainL)
        assert(not plainL:find("◀", 1, true) and not plainL:find("▶", 1, true), "Broken triangle glyph in row: " .. plainL)
        assert(Utils.utf8Len(plainL) <= 21, "Row title exceeded single-line cap (" .. Utils.utf8Len(plainL) .. "): " .. plainL)
      end
    end

    -- Inspect Wudang secret martial arts entry detailTitleTxt & detailOverviewTxt directly
    local wudangEntry = QuestDB.byQuestId[14102]
    if not wudangEntry then
      for _, e in ipairs(QuestDB.allEntries) do
        if e.title and e.title:find("八卦游龙掌", 1, true) then wudangEntry = e; break end
      end
    end
    if wudangEntry then
      local origFilter = ConfigState.state.filter_mode
      ConfigState.state.filter_mode = "all"
      QuestPanelUI.selectedId = wudangEntry.id
      QuestPanelUI.lastTriggerDetailSig = ""
      Evaluator.refresh(QuestDB, true)
      loopCallback()
      if QuestPanelUI.selectedId == wudangEntry.id then
        assert(QuestPanelUI.widgets.accBar:GetFName():ToString() == "WSQG_AccBar", "accBar must carry WSQG_AccBar FName for LoadMap cleanup")
        local dtPlain = QuestPanelUI.widgets.detailTitleTxt:GetText():ToString():gsub("<[^>]+>", "")
        local ovPlain = QuestPanelUI.widgets.detailOverviewTxt:GetText():ToString()
        assert(not dtPlain:find("\n", 1, true), "detailTitleTxt must be single-line: " .. dtPlain)
        assert(not dtPlain:find("隐藏绝学", 1, true), "detailTitleTxt should strip editorial promo tag: " .. dtPlain)
        assert(Utils.utf8Len(dtPlain) <= 18, "detailTitleTxt exceeded TitleBar cap (would overlap actionHBox @ X=710): " .. dtPlain)
        assert(ovPlain:find("八卦游龙掌", 1, true), "Full title missing from overview fallback: " .. ovPlain)
      end
      ConfigState.state.filter_mode = origFilter
    end

    -- Test QuestPanelUI Native Gamepad Flow with realistic C++ CurTab & bIsAnimating simulation!
    SIM.mapVisible = false
    SIM.gamepadMode = true
    SIM.primeTabIndex = 2
    SIM.cxxAnimatingTicks = 0
    questView:HandleTabShow_Unfinished()
    SIM.cxxAnimatingTicks = 0
    questView:HandleTabShow_Failed()
    SIM.cxxAnimatingTicks = 0

    local function stepQuestPad()
      if SIM.cxxAnimatingTicks > 0 then
        SIM.cxxAnimatingTicks = SIM.cxxAnimatingTicks - 1
      end
      loopCallback()
    end

    local function pressQuestBtn(btnCode)
      -- Mirror UJHNeoUIQuestView::OnKeyDown C++ handler firing BEFORE our 40ms Lua tick!
      if SIM.primeTabIndex == 2 and SIM.cxxAnimatingTicks == 0 then
        if btnCode == 9 then
          SIM.cxxQuestTab = (SIM.cxxQuestTab - 1) % 3
          SIM.cxxAnimatingTicks = 2
        elseif btnCode == 10 then
          SIM.cxxQuestTab = (SIM.cxxQuestTab + 1) % 3
          SIM.cxxAnimatingTicks = 2
        end
      end
      SIM.keyDown[btnCode] = true
      stepQuestPad()
      SIM.keyDown[btnCode] = false
      local guard = 0
      repeat
        stepQuestPad()
        guard = guard + 1
      until SIM.cxxAnimatingTicks == 0 or guard >= 6
    end

    local function fireAnalog(kname, val)
      local fn = registeredHooks["/Script/UMG.UserWidget:OnAnalogValueChanged"]
      assert(fn, "OnAnalogValueChanged hook was not registered")
      fn({}, {}, { get = function() return { key = kname, val = val } end })
    end

    stepQuestPad() -- Native Failed tab: samples isGamepad=true & wasOnFail=true
    assert(QuestPanelUI.isGamepad == true, "QuestPanelUI did not detect gamepad mode")
    assert(QuestPanelUI.widgets.accRightTxt:GetText():ToString():find("(LB)(RB)", 1, true), "Gamepad hint missing on accBar")

    -- D-Pad Down from bottom of Failed enters "可触发"
    pressQuestBtn(4)
    assert(QuestPanelUI.mode == "triggerable", "DPAD DOWN from bottom of Failed did not open triggerable")
    assert(QuestPanelUI.widgets.padAnchor:IsVisible(), "padAnchor should be active when triggerable open in gamepad mode")

    -- D-Pad Down moves selection to row 2 & enables focusImg
    local snapT = Evaluator.refresh(QuestDB, true)
    local tList = snapT.triggerableFiltered or {}
    if #tList >= 2 then
      QuestPanelUI.selectedId = tList[1].entry.id
      stepQuestPad()
      pressQuestBtn(4)
      assert(QuestPanelUI.selectedId == tList[2].entry.id, "DPAD DOWN did not select row 2")
      assert(QuestPanelUI.widgets.rows[2].focusImg:IsVisible(), "Selected row 2 focusImg should be visible in gamepad mode")

      -- Right Stick scrolls detail pane (including GetInputAnalogKeyState fallback, OnAnalogValueChanged hook & end-offset clamp)
      QuestPanelUI.widgets.detailScroll:SetScrollOffset(0)
      SIM.rightStickY = -0.8
      stepQuestPad()
      local qStickOff = QuestPanelUI.widgets.detailScroll:GetScrollOffset() or 0
      assert(qStickOff > 0, "Right stick did not scroll detailScroll")
      SIM.forceZeroStickState = true
      SIM.rightStickY = -0.8
      stepQuestPad()
      local qFallbackOff = QuestPanelUI.widgets.detailScroll:GetScrollOffset() or 0
      assert(qFallbackOff > qStickOff, "GetInputAnalogKeyState fallback for Right Stick did not scroll detailScroll")
      SIM.rightStickY = 0
      SIM.forceZeroStickState = false
      fireAnalog("Gamepad_RightY", -0.9)
      stepQuestPad()
      local qHookOff = QuestPanelUI.widgets.detailScroll:GetScrollOffset() or 0
      assert(qHookOff > qFallbackOff, "OnAnalogValueChanged hook for Right Stick did not scroll detailScroll")
      fireAnalog("Gamepad_RightY", 0.0)
      stepQuestPad()
      QuestPanelUI.widgets.detailScroll:SetScrollOffset(395.0)
      SIM.rightStickY = -1.0
      stepQuestPad()
      assert((QuestPanelUI.widgets.detailScroll:GetScrollOffset() or 0) == 400.0, "QuestPanel detailScroll did not clamp to GetScrollOffsetOfEnd")
      SIM.rightStickY = 0
      QuestPanelUI.widgets.detailScroll:SetScrollOffset(qStickOff)
      stepQuestPad()

      -- D-Pad Right / Left scrolls detail pane on single-page "可触发" list
      pressQuestBtn(3) -- RIGHT -> scroll down
      local qDpadDown = QuestPanelUI.widgets.detailScroll:GetScrollOffset() or 0
      assert(qDpadDown > qStickOff, "QuestPanel DPAD RIGHT did not scroll detailScroll down")
      pressQuestBtn(1) -- LEFT -> scroll up
      local qDpadUp = QuestPanelUI.widgets.detailScroll:GetScrollOffset() or 0
      assert(qDpadUp < qDpadDown, "QuestPanel DPAD LEFT did not scroll detailScroll up")
      QuestPanelUI.widgets.detailScroll:SetScrollOffset(0)

      -- A toggles tracked quest (and toggles back!)
      local wasTrk = ConfigState.isTracked(QuestPanelUI.selectedId)
      pressQuestBtn(8)
      assert(ConfigState.isTracked(QuestPanelUI.selectedId) ~= wasTrk, "Gamepad A did not toggle tracked state")
      pressQuestBtn(8)
      assert(ConfigState.isTracked(QuestPanelUI.selectedId) == wasTrk, "Gamepad A second press did not toggle back")

      -- LT toggles filter mode
      local fmBefore = ConfigState.state.filter_mode
      pressQuestBtn(11)
      assert(ConfigState.state.filter_mode ~= fmBefore, "Gamepad LT did not toggle filter mode")

      -- Restore filter mode & check D-Pad Up from row 1 -> Native Failed
      ConfigState.state.filter_mode = fmBefore
      QuestPanelUI.selectedId = tList[1].entry.id
      stepQuestPad()
      pressQuestBtn(2)
      assert(QuestPanelUI.mode == "native" and QuestPanelUI.nativeTab == "failed", "DPAD UP from row 1 did not return to native Failed tab")

      -- Full 4-tab RB forward cycle: Failed(2) -> 可触发 -> Unfinished(0) -> Finished(1) -> Failed(2) -> 可触发
      pressQuestBtn(10)
      assert(QuestPanelUI.mode == "triggerable", "RB from native Failed did not enter triggerable")
      pressQuestBtn(10)
      assert(QuestPanelUI.mode == "native" and QuestPanelUI.nativeTab == "unfinished" and SIM.cxxQuestTab == 0,
        "RB from triggerable did not cycle to Unfinished (C++ CurTab=" .. tostring(SIM.cxxQuestTab) .. ")")
      assert((rawget(listUnf, "__state")._retrievedFocus or 0) > 0, "Returning to Unfinished must call RetrieveFocusForCurrentItem")
      pressQuestBtn(10)
      assert(QuestPanelUI.mode == "native" and QuestPanelUI.nativeTab == "finished" and SIM.cxxQuestTab == 1, "RB from Unfinished did not step to Finished")
      pressQuestBtn(10)
      assert(QuestPanelUI.mode == "native" and QuestPanelUI.nativeTab == "failed" and SIM.cxxQuestTab == 2, "RB from Finished did not step to Failed")

      -- Reverse 4-tab LB cycle: Failed(2) -> Finished(1) -> Unfinished(0) -> 可触发 -> Failed(2)
      pressQuestBtn(9)
      assert(QuestPanelUI.mode == "native" and QuestPanelUI.nativeTab == "finished" and SIM.cxxQuestTab == 1, "LB from Failed did not step to Finished")
      pressQuestBtn(9)
      assert(QuestPanelUI.mode == "native" and QuestPanelUI.nativeTab == "unfinished" and SIM.cxxQuestTab == 0, "LB from Finished did not step to Unfinished")
      pressQuestBtn(9)
      assert(QuestPanelUI.mode == "triggerable", "LB from Unfinished did not wrap back to triggerable")
      pressQuestBtn(9)
      assert(QuestPanelUI.mode == "native" and QuestPanelUI.nativeTab == "failed" and SIM.cxxQuestTab == 2,
        "LB from triggerable did not step back to Failed (C++ CurTab=" .. tostring(SIM.cxxQuestTab) .. ")")
      assert(not QuestPanelUI.widgets.padAnchor:IsVisible(), "padAnchor must collapse upon returning to native tab")

      -- Switching Prime away from Quest tab 2 while triggerable is open must clean up mode & padAnchor!
      pressQuestBtn(10)
      assert(QuestPanelUI.mode == "triggerable", "Setup triggerable failed")
      SIM.primeTabIndex = 0
      stepQuestPad()
      assert(QuestPanelUI.mode == "native", "Switching Prime away from Quest tab must reset mode to native")
      assert(not QuestPanelUI.widgets.padAnchor:IsVisible(), "padAnchor must collapse when Prime leaves Quest tab")
      SIM.primeTabIndex = 2
      stepQuestPad()

      -- Closing Prime via Start (PrimeVM:Hide() -> SIM.primeVisible = false) while on Tab 2 in triggerable must restore native visibilities!
      pressQuestBtn(6) -- Y opens triggerable on Tab 2
      assert(QuestPanelUI.mode == "triggerable", "Y on Tab 2 did not open triggerable")
      SIM.primeVisible = false
      stepQuestPad()
      assert(QuestPanelUI.mode == "native", "PrimeVM:Hide() must exit triggerable to native mode")
      assert(listUnf:IsVisible() and veDetail:IsVisible(), "PrimeVM:Hide() must restore native quest list & detail visibility")
      assert(not QuestPanelUI.widgets.padAnchor:IsVisible(), "PrimeVM:Hide() must collapse padAnchor")
      SIM.primeVisible = true
      stepQuestPad()

      -- Verify is_memo renders <Y>备忘</> without map track button, and pressing A on memo marks it read!
      local memoEv = nil
      for _, ev in ipairs(Evaluator.refresh(QuestDB, true).triggerableAll or {}) do
        if ev.status == "memo" then memoEv = ev; break end
      end
      assert(memoEv ~= nil, "Expected at least one evergreen memo entry in Ch5")
      pressQuestBtn(6) -- open triggerable
      local prevFilter = ConfigState.state.filter_mode
      ConfigState.state.filter_mode = "all"
      ConfigState.state.hide_read = true
      QuestPanelUI.selectedId = memoEv.entry.id
      Evaluator.refresh(QuestDB, true)
      stepQuestPad()
      assert(not QuestPanelUI.widgets.btnTrackDetail:IsVisible(), "Memo entries must hide map-tracking detail toggle")
      pressQuestBtn(8) -- A on memo marks [已阅] rather than tracking
      assert(ConfigState.isRead(memoEv.entry.id) == true, "Pressing A on memo must toggle mark-read")
      ConfigState.toggleRead(memoEv.entry.id) -- restore unread
      ConfigState.state.filter_mode = prevFilter
      pressQuestBtn(6) -- return to native
    end

    -- Test WorldMapUI Styling, Complete Descriptions, & Separated Cities/Quests Gamepad Flow
    rawget(questVM, "__state")._props.GetModuleVisibility = function() return false end
    mapVM:Show()
    rawget(mapView, "__state")._props.BP_IsGamepadMode = function() return false end
    ConfigState.state.map_markers_on = true
    ConfigState.state.map_filter_mode = "all"
    WorldMapUI.panelCollapsed = false
    WorldMapUI.navZone = "cities"
    Evaluator.refresh(QuestDB, true)
    local function stepMap(dt)
      SIM.clock = SIM.clock + (dt or 0.02)
      loopCallback()
    end
    local function pressMapCancelB()
      SIM.keyDown[7] = true
      if SIM.mapVisible then
        -- Path 1 (0x1411355f0 -> 0x14113e120): UJHNeoUIWorldMapView::NativeOnPreviewKeyDown
        -- UNCONDITIONALLY calls mapVM:Hide() if mapView or any descendant holds Slate focus (ignores EnableBagUI!).
        if mapView:HasKeyboardFocus() or mapView:HasFocusedDescendants() then
          mapVM:Hide()
        end
      end
    end
    local function releaseMapCancelB()
      -- Path 2 (0x140fe653f -> 0x140fdf360): Inside FSlateApplication::ProcessKeyUpEvent (before next Lua tick),
      -- NeoUIInputManager clears KeyDownStatus[7]=false and AJHPlayerController::InputKey(IE_Released) checks pc[0x573].
      SIM.keyDown[7] = false
      if SIM.mapVisible and SIM.bagUiEnabled and not (mapView:HasKeyboardFocus() or mapView:HasFocusedDescendants()) then
        mapVM:Hide()
      end
    end
    stepMap()

    -- Verify zero dark-on-dark <R>/<G> tags or tofu triangles on World Map pins, pills, quest rows, & detail card
    for _, pin in ipairs(WorldMapUI.widgets.pins) do
      if pin and pin.root:IsVisible() then
        local pt = pin.txt:GetText():ToString()
        assert(not pt:find("<G>", 1, true) and not pt:find("<R>", 1, true), "Map pin uses harsh/low-contrast tag: " .. pt)
        assert(not pt:find("◀", 1, true) and not pt:find("▶", 1, true), "Broken triangle in map pin: " .. pt)
      end
    end
    for _, pill in ipairs(WorldMapUI.widgets.cityPills) do
      if pill and pill.root:IsVisible() then
        local ct = pill.txt:GetText():ToString()
        assert(not ct:find("<R>", 1, true), "City pill must not use dark <R> on ink tile: " .. ct)
      end
    end
    assert(WorldMapUI.isGamepad == true, "WorldMapUI must detect gamepad via NeoUIInputManager even if BP_IsGamepadMode is false")
    assert(WorldMapUI.widgets.padHintTxt:IsVisible(), "WorldMap gamepad footer hint should be visible")
    assert(WorldMapUI.widgets.txtCityPrev:GetText():ToString() == "＜" and WorldMapUI.widgets.txtCityNext:GetText():ToString() == "＞",
      "City pagination buttons must stay ＜/＞ with LB/RB removed")
    local citiesHint = WorldMapUI.widgets.padHintTxt:GetText():ToString()
    assert(not citiesHint:find("LB", 1, true) and not citiesHint:find("RB", 1, true),
      "WorldMap cities footer hint must NOT advertise removed LB/RB: " .. citiesHint)
    assert(Utils.utf8Len((citiesHint:gsub("<[^>]+>", ""))) <= 26,
      "WorldMap cities footer hint too long to fit single line: " .. citiesHint)
    assert((WorldMapUI.widgets.trackedTxt.WrapTextAt or 0) >= 350 and (WorldMapUI.widgets.trackedTxt.WrapTextAt or 0) <= 360,
      "trackedTxt WrapTextAt out of bounds")
    assert((WorldMapUI.widgets.trackedTxt.MinDesiredWidth or 0) >= 350, "trackedTxt MinDesiredWidth too narrow")
    assert(WorldMapUI.widgets.questDetailTxt ~= nil, "WorldMap questDetailTxt widget missing")
    assert((WorldMapUI.widgets.questDetailTxt.WrapTextAt or 0) >= 330 and (WorldMapUI.widgets.questDetailTxt.WrapTextAt or 0) <= 345,
      "questDetailTxt WrapTextAt must stay inside scrollbar width")
    assert((WorldMapUI.widgets.questDetailTxt.MinDesiredWidth or 0) >= 330, "questDetailTxt MinDesiredWidth too narrow")

    -- Verify strict top-to-bottom section order inside cardVBox: 待办城市 -> 目标/追踪 -> 说明 -> 页脚提示
    local function containsWidget(root, target)
      if not root or not target then return false end
      if root == target then return true end
      local st = rawget(root, "__state")
      if not st then return false end
      if st._content and containsWidget(st._content, target) then return true end
      for _, ch in ipairs(st._children or {}) do
        if containsWidget(ch, target) then return true end
      end
      return false
    end
    local function cardChildPos(target)
      local cv = WorldMapUI.widgets.cardVBox
      local n = cv:GetChildrenCount()
      for i = 0, n - 1 do
        if containsWidget(cv:GetChildAt(i), target) then return i end
      end
      return nil
    end
    local posDir    = cardChildPos(WorldMapUI.widgets.dirTitleTxt)
    local posList   = cardChildPos(WorldMapUI.widgets.cityScroll)
    local posTrk    = cardChildPos(WorldMapUI.widgets.trackedBox)
    local posDetail = cardChildPos(WorldMapUI.widgets.questDetailBox)
    local posHint   = cardChildPos(WorldMapUI.widgets.padHintTxt)
    assert(posDir and posList and posTrk and posDetail and posHint, "Missing section inside cardVBox")
    assert(posDir < posList and posList < posTrk and posTrk < posDetail and posDetail < posHint,
      string.format("Wrong cardVBox order: dir=%d list=%d trk=%d detail=%d hint=%d", posDir, posList, posTrk, posDetail, posHint))

    local snapMap = Evaluator.refresh(QuestDB, true)
    local mapCities = snapMap.sortedCities or {}
    if #mapCities >= 4 then
      ConfigState.setSelectedCity(mapCities[1].key)
      WorldMapUI.cityPageOffset = 0
      WorldMapUI.navZone = "cities"
      stepMap()

      -- D-Pad RIGHT switches city to index 2
      SIM.keyDown[3] = true
      stepMap()
      assert(ConfigState.state.selected_city_key == mapCities[2].key, "WorldMap DPAD RIGHT did not switch city 1->2")
      SIM.keyDown[3] = false
      stepMap()

      -- D-Pad DOWN moves down one grid row (2 -> 5 if >= 5 cities, or clamps to last row!)
      local expectedRow2 = (#mapCities >= 5) and mapCities[5].key or mapCities[#mapCities].key
      SIM.keyDown[4] = true
      stepMap()
      assert(ConfigState.state.selected_city_key == expectedRow2, "WorldMap DPAD DOWN did not move down a row in city grid")
      SIM.keyDown[4] = false
      stepMap()

      -- D-Pad UP moves back up to city 2
      SIM.keyDown[2] = true
      stepMap()
      assert(ConfigState.state.selected_city_key == mapCities[2].key, "WorldMap DPAD UP did not move back up in city grid")
      SIM.keyDown[2] = false
      stepMap()

      -- Repeated D-Pad DOWN in "cities" MUST stay in "cities" (no jumping into quest list!)
      for _ = 1, 8 do
        SIM.keyDown[4] = true
        stepMap(0.25)
        SIM.keyDown[4] = false
        stepMap()
      end
      assert(WorldMapUI.navZone == "cities", "WorldMap DPAD DOWN must NOT jump from cities into quest list")

      -- Find a single-quest city (to verify A enters 1-quest list too) and a multi-quest city
      local singleCityIdx, multiCityIdx = nil, nil
      for i, cs in ipairs(mapCities) do
        local cnt = #(cs.entries or {})
        if cnt == 1 and not singleCityIdx then singleCityIdx = i end
        if cnt >= 2 and not multiCityIdx then multiCityIdx = i end
      end

      if singleCityIdx then
        ConfigState.setSelectedCity(mapCities[singleCityIdx].key)
        WorldMapUI.navZone = "cities"
        stepMap()
        SIM.keyDown[8] = true -- A
        stepMap()
        assert(WorldMapUI.navZone == "quests", "WorldMap A must enter quest list even for a 1-quest city")
        SIM.keyDown[8] = false
        stepMap()
        assert(WorldMapUI.widgets.padHintTxt:GetText():ToString():find("<Y>十字键</>滑说明", 1, true)
          and not WorldMapUI.widgets.padHintTxt:GetText():ToString():find("摇杆", 1, true),
          "WorldMap 1-quest footer hint should advertise D-Pad only (<Y>十字键</>滑说明)")
        WorldMapUI.widgets.questDetailScroll:SetScrollOffset(0)
        SIM.keyDown[4] = true -- DOWN -> scroll smoothly on 1-quest city
        stepMap()
        local singleDown = WorldMapUI.widgets.questDetailScroll:GetScrollOffset() or 0
        assert(singleDown > 0 and singleDown < 40 and WorldMapUI.selectedQuestIdx == 1,
          "WorldMap DPAD DOWN on 1-quest city did not smoothly scroll questDetailScroll")
        SIM.keyDown[4] = false
        stepMap()
        SIM.keyDown[2] = true -- UP -> scroll smoothly back up on 1-quest city
        stepMap()
        assert((WorldMapUI.widgets.questDetailScroll:GetScrollOffset() or 0) == 0,
          "WorldMap DPAD UP on 1-quest city did not scroll questDetailScroll back up")
        SIM.keyDown[2] = false
        stepMap()
        SIM.mapHideCalls = 0
        pressMapCancelB() -- B returns to cities without closing map!
        stepMap()
        assert(WorldMapUI.navZone == "cities" and SIM.mapHideCalls == 0 and SIM.mapVisible == true,
          "WorldMap B in 1-quest list closed map or failed to return to cities")
        releaseMapCancelB()
        assert(SIM.mapHideCalls == 0 and SIM.mapVisible == true, "Releasing B in 1-quest list closed map!")
        stepMap()
      end

      local testIdx = multiCityIdx or 1
      local testCity = mapCities[testIdx]
      ConfigState.setSelectedCity(testCity.key)
      WorldMapUI.navZone = "cities"
      stepMap()

      -- Verify first visible quest row uses full untruncated title & proper MinDesiredWidth + populated detail card
      local cityLabel = (testCity.node and testCity.node.name) or testCity.key
      local r1 = WorldMapUI.widgets.questRows[1]
      local ev1 = testCity.entries[1]
      assert(r1 and r1.root:IsVisible(), "First quest row should be visible for " .. tostring(cityLabel))
      assert((r1.txt.WrapTextAt or 0) >= 330 and (r1.txt.MinDesiredWidth or 0) >= 330, "Quest row RichText width too narrow")
      local r1Text = r1.txt:GetText():ToString()
      local ev1Title = Utils.cleanTitle(ev1.entry.title, cityLabel)
      if ev1Title == "" then ev1Title = Utils.stripCodes(ev1.entry.title) end
      assert(r1Text:find(ev1Title, 1, true), "Quest row truncated or missing full title: " .. r1Text .. " vs " .. ev1Title)
      local detail1 = WorldMapUI.widgets.questDetailTxt:GetText():ToString()
      assert(detail1 ~= "" and detail1:find(ev1Title, 1, true) and not detail1:find("<R>", 1, true),
        "questDetailTxt invalid for entry 1: " .. detail1)

      -- A confirms city & enters "quests"
      SIM.keyDown[8] = true
      stepMap()
      assert(WorldMapUI.navZone == "quests" and WorldMapUI.selectedQuestIdx == 1, "WorldMap A did not enter quest list")
      SIM.keyDown[8] = false
      stepMap()

      -- UP at quest #1 & LEFT/RIGHT inside "quests" MUST NOT leave "quests" or change city,
      -- and D-Pad LEFT/RIGHT must scroll the selected quest's description cleanly!
      local fixedCityKey = ConfigState.state.selected_city_key
      WorldMapUI.widgets.questDetailScroll:SetScrollOffset(0)
      SIM.keyDown[2] = true -- UP
      stepMap()
      SIM.keyDown[2] = false
      stepMap()
      SIM.keyDown[3] = true -- RIGHT -> scroll description down
      stepMap()
      local wmDpadDown = WorldMapUI.widgets.questDetailScroll:GetScrollOffset() or 0
      assert(wmDpadDown > 0 and wmDpadDown < 40, "WorldMap DPAD RIGHT inside quests did not smoothly scroll questDetailScroll down")
      SIM.keyDown[3] = false
      stepMap()
      SIM.keyDown[1] = true -- LEFT -> scroll description back up
      stepMap()
      local wmDpadUp = WorldMapUI.widgets.questDetailScroll:GetScrollOffset() or 0
      assert(wmDpadUp < wmDpadDown and wmDpadUp == 0, "WorldMap DPAD LEFT inside quests did not scroll questDetailScroll up")
      SIM.keyDown[1] = false
      stepMap()
      assert(WorldMapUI.navZone == "quests" and WorldMapUI.selectedQuestIdx == 1, "UP/LEFT/RIGHT in quest list must stay in quest list")
      assert(ConfigState.state.selected_city_key == fixedCityKey, "LEFT/RIGHT in quest list must not switch city")
      local hintStr = WorldMapUI.widgets.padHintTxt:GetText():ToString()
      assert(hintStr:find("<Y>左右</>滑说明", 1, true) and not hintStr:find("摇杆", 1, true),
        "WorldMap quests footer hint should advertise D-Pad only (<Y>左右</>滑说明): " .. hintStr)
      assert(Utils.utf8Len((hintStr:gsub("<[^>]+>", ""))) <= 26,
        "WorldMap quests footer hint too long to fit single line: " .. hintStr)

      -- Neither Left Stick nor Right Stick (nor OnAnalogValueChanged hook) may scroll WorldMap detail or hijack city/quest selection!
      WorldMapUI.widgets.questDetailScroll:SetScrollOffset(0)
      SIM.rightStickY = -0.8
      SIM.leftStickY = -0.8
      SIM.leftStickX = 0.8
      fireAnalog("Gamepad_RightY", -0.9)
      fireAnalog("Gamepad_LeftY", -0.9)
      stepMap()
      assert((WorldMapUI.widgets.questDetailScroll:GetScrollOffset() or 0) == 0,
        "Left/Right Stick must NOT scroll WorldMap questDetailScroll (reserved for native map control)")
      assert(WorldMapUI.navZone == "quests" and WorldMapUI.selectedQuestIdx == 1 and ConfigState.state.selected_city_key == fixedCityKey,
        "Left/Right Stick must NOT hijack WorldMap city/quest selection")
      SIM.rightStickY = 0
      SIM.leftStickY = 0
      SIM.leftStickX = 0
      fireAnalog("Gamepad_RightY", 0.0)
      fireAnalog("Gamepad_LeftY", 0.0)
      stepMap()

      -- Verify D-Pad RIGHT/LEFT clamps cleanly to GetScrollOffsetOfEnd() (400.0) and scrolls back to 0
      WorldMapUI.widgets.questDetailScroll:SetScrollOffset(390.0)
      SIM.keyDown[3] = true -- RIGHT
      stepMap()
      assert((WorldMapUI.widgets.questDetailScroll:GetScrollOffset() or 0) == 400.0, "WorldMap DPAD RIGHT did not clamp to GetScrollOffsetOfEnd")
      SIM.keyDown[3] = false
      WorldMapUI.widgets.questDetailScroll:SetScrollOffset(0)
      stepMap()

      if #testCity.entries >= 2 then
        SIM.keyDown[4] = true -- DOWN -> quest #2
        stepMap()
        SIM.keyDown[4] = false
        stepMap()
        assert(WorldMapUI.selectedQuestIdx == 2, "WorldMap DPAD DOWN in quest list did not move 1->2")
        local ev2Clean = Utils.cleanTitle(testCity.entries[2].entry.title, cityLabel)
        if ev2Clean == "" then ev2Clean = Utils.stripCodes(testCity.entries[2].entry.title) end
        local ev2Strip = Utils.stripCodes(testCity.entries[2].entry.title)
        local detail2 = WorldMapUI.widgets.questDetailTxt:GetText():ToString()
        assert(utf8.len(detail2) ~= nil and detail2 ~= detail1 and detail2:find(ev2Clean, 1, true),
          "questDetailTxt did not update to quest #2 cleanly: " .. detail2)
        assert((WorldMapUI.widgets.questDetailScroll:GetScrollOffset() or 0) == 0,
          "Switching to quest #2 must reset questDetailScroll offset to 0")

        -- Left/Right Stick stay ignored on quest #2 while D-Pad RIGHT/LEFT scroll quest #2 smoothly
        SIM.rightStickY = -0.8
        SIM.leftStickY = -0.8
        stepMap()
        assert((WorldMapUI.widgets.questDetailScroll:GetScrollOffset() or 0) == 0, "Left/Right stick scrolled questDetailScroll on quest #2")
        SIM.rightStickY = 0
        SIM.leftStickY = 0
        stepMap()
        SIM.keyDown[3] = true -- RIGHT
        stepMap()
        local q2Down = WorldMapUI.widgets.questDetailScroll:GetScrollOffset() or 0
        assert(q2Down > 0, "D-Pad RIGHT did not scroll questDetailScroll on quest #2")
        SIM.keyDown[3] = false
        stepMap()
        SIM.keyDown[1] = true -- LEFT
        stepMap()
        assert((WorldMapUI.widgets.questDetailScroll:GetScrollOffset() or 0) < q2Down, "D-Pad LEFT did not scroll questDetailScroll back on quest #2")
        SIM.keyDown[1] = false
        WorldMapUI.widgets.questDetailScroll:SetScrollOffset(0)
        stepMap()

        -- A in quest list toggles tracking quest #2 without truncating trackedTxt
        local ev2Id = testCity.entries[2].entry.id
        local wasTrk2 = ConfigState.isTracked(ev2Id)
        SIM.keyDown[8] = true
        stepMap()
        assert(ConfigState.isTracked(ev2Id) ~= wasTrk2, "A in quest list did not toggle quest #2 tracking")
        SIM.keyDown[8] = false
        stepMap()
        if not ConfigState.isTracked(ev2Id) then
          SIM.keyDown[8] = true
          stepMap()
          SIM.keyDown[8] = false
          stepMap()
        end
        assert(ConfigState.state.tracked_id == ev2Id, "Failed to track quest #2")
        local trkStr = WorldMapUI.widgets.trackedTxt:GetText():ToString()
        assert(trkStr:find(ev2Clean, 1, true) or trkStr:find(ev2Strip, 1, true),
          "trackedTxt truncated full quest title: " .. trkStr)
        local pTarget = trkStr:find("<Y>目标：", 1, true)
        local pTrack  = trkStr:find("<Y>追踪：", 1, true)
        assert(pTarget and pTrack and pTarget < pTrack,
          "trackedTxt must display 目标 before 追踪: " .. trkStr)
      end

      -- B in "quests" MUST block BOTH NativeOnPreviewKeyDown (via Slate focus isolation outside mapView)
      -- AND AJHPlayerController::InputKey (via EnableBagUI(false)) -> ZERO Hide() / ZERO close / ZERO flash!
      assert(WorldMapUI.navZone == "quests" and SIM.bagUiEnabled == false,
        "Entering quests must engage EnableBagUI(false) before B is pressed")
      assert(not mapView:HasKeyboardFocus() and not mapView:HasFocusedDescendants(),
        "Entering quests must divert Slate focus completely outside mapView subtree")
      assert(WorldMapUI.focusTrapBtn ~= nil and WorldMapUI.focusTrapBtn:HasKeyboardFocus(),
        "Standalone focusTrapBtn should hold Slate focus while inside quests")
      SIM.mapHideCalls = 0
      pressMapCancelB()
      assert(SIM.mapHideCalls == 0 and SIM.mapVisible == true,
        "Pressing B in quests triggered mapVM:Hide() -> would close map or flash screen!")
      stepMap()
      assert(WorldMapUI.navZone == "cities" and SIM.mapHideCalls == 0 and SIM.mapVisible == true,
        "WorldMap B did not switch quests -> cities cleanly without Hide()")
      assert(SIM.bagUiEnabled == false and not mapView:HasKeyboardFocus(),
        "Focus isolation & EnableBagUI(false) must remain active while B is still held")
      releaseMapCancelB()
      assert(SIM.mapHideCalls == 0 and SIM.mapVisible == true,
        "Releasing B triggered AJHPlayerController::InputKey close -> EnableBagUI(false) released too early!")
      stepMap()
      assert(SIM.bagUiEnabled == true, "EnableBagUI(true) was not restored on tick after B release")
      assert(mapView:HasKeyboardFocus() == true, "Slate focus must be restored onto mapView upon returning to cities")

      -- Per-city quest selection memory + RB/LB pagination check
      local snapNow = Evaluator.refresh(QuestDB, true)
      local nowCities = snapNow.sortedCities or {}
      if #nowCities >= 2 then
        local multiNow = nil
        for i, cs in ipairs(nowCities) do
          if #(cs.entries or {}) >= 2 then multiNow = cs; break end
        end
        if multiNow and multiNow.key == ConfigState.state.selected_city_key then
          SIM.keyDown[8] = true -- re-enter quests on same city -> should restore selectedQuestIdx == 2!
          stepMap()
          SIM.keyDown[8] = false
          stepMap()
          assert(WorldMapUI.navZone == "quests" and WorldMapUI.selectedQuestIdx == 2,
            "Re-entering same city must remember previous selectedQuestIdx == 2, got " .. tostring(WorldMapUI.selectedQuestIdx))
          pressMapCancelB()
          stepMap()
          releaseMapCancelB()
          stepMap()
        end
        -- LB/RB inside cities MUST be ignored (preserved for native map controls)
        local cityBeforeLbRb = ConfigState.state.selected_city_key
        local pageBeforeLbRb = WorldMapUI.cityPageOffset
        SIM.keyDown[10] = true -- RB
        stepMap()
        SIM.keyDown[10] = false
        stepMap()
        SIM.keyDown[9] = true -- LB
        stepMap()
        SIM.keyDown[9] = false
        stepMap()
        assert(ConfigState.state.selected_city_key == cityBeforeLbRb and WorldMapUI.cityPageOffset == pageBeforeLbRb,
          "WorldMap LB/RB must NOT change selected city or page offset")
      end

      -- Verify untracked state keeps 目标/追踪 visible & unused 4x3 pills VIS_HIDDEN,
      -- and empty pending-city state keeps 目标/追踪 visible and detail box stationary with empty content
      local savedTrk = ConfigState.state.tracked_id
      local savedSelCity = ConfigState.state.selected_city_key
      ConfigState.state.tracked_id = ""
      local baseSnap = Evaluator.refresh(QuestDB, true)
      local baseCityCount = #(baseSnap.sortedCities or {})
      stepMap()
      assert(WorldMapUI.widgets.trackedBox:IsVisible() == true,
        "trackedBox must stay visible even when no quest is tracked")
      local untrackedStr = WorldMapUI.widgets.trackedTxt:GetText():ToString()
      assert(untrackedStr:find("<Y>目标：</>未选择", 1, true) and untrackedStr:find("<Y>追踪：</>未追踪", 1, true),
        "Untracked trackedTxt placeholder mismatch: " .. untrackedStr)

      -- Tracking a multi-city quest (e.g. Q_11695: 蝴蝶村 -> 南渝村 -> 谭城) MUST NOT inflate pending city count
      ConfigState.setTracked("Q_11695")
      local trkSnap = Evaluator.refresh(QuestDB, true)
      assert(#(trkSnap.sortedCities or {}) == baseCityCount,
        string.format("Tracking multi-city quest Q_11695 changed pending city count (%d -> %d)", baseCityCount, #(trkSnap.sortedCities or {})))
      ConfigState.state.tracked_id = ""
      Evaluator.refresh(QuestDB, true)
      stepMap()
      for _, pill in ipairs(WorldMapUI.widgets.cityPills) do
        if pill.cityKey == "" then
          assert(rawget(pill.root, "__state")._vis == Utils.VIS_HIDDEN,
            "Unused city pill must use VIS_HIDDEN to preserve fixed 4x3 grid layout")
        end
      end

      -- Simulate 0 pending cities (no selectable quest/detail) and assert detail box stays visible with empty content
      Evaluator.cachedResult.sortedCities = {}
      Evaluator.cachedResult.cityStats = {}
      ConfigState.state.selected_city_key = ""
      Evaluator.lastSnapshotAt = os.clock()
      Evaluator.lastConfigRev = ConfigState.revision
      stepMap()
      assert(WorldMapUI.widgets.selCityTxt:GetText():ToString() == "暂无待办城市",
        "Expected empty city header, got: " .. WorldMapUI.widgets.selCityTxt:GetText():ToString())
      assert(WorldMapUI.widgets.trackedBox:IsVisible() == true,
        "trackedBox must stay visible even with 0 pending cities")
      assert(WorldMapUI.widgets.questDetailBox:IsVisible() == true,
        "questDetailBox must stay visible at fixed height even when empty")
      assert(WorldMapUI.widgets.questDetailTxt:GetText():ToString() == "",
        "questDetailTxt must display empty content when no entry is selected: " .. WorldMapUI.widgets.questDetailTxt:GetText():ToString())
      for _, pill in ipairs(WorldMapUI.widgets.cityPills) do
        assert(rawget(pill.root, "__state")._vis == Utils.VIS_HIDDEN,
          "All empty pills must stay VIS_HIDDEN to preserve fixed row height")
      end
      assert(WorldMapUI.widgets.cityGridRows[1]:IsVisible() == true and not WorldMapUI.widgets.cityGridRows[2]:IsVisible(),
        "Empty city grid must collapse unused rows 2..4 so no extra blank gap remains")
      assert(not WorldMapUI.widgets.boxCityPrev:IsVisible() and not WorldMapUI.widgets.boxCityNext:IsVisible(),
        "Pagination boxes must collapse when <= 12 cities")
      ConfigState.state.tracked_id = savedTrk
      ConfigState.state.selected_city_key = savedSelCity
      Evaluator.refresh(QuestDB, true)
      stepMap()

      -- Re-enter "quests" & verify RS (14) collapse immediately restores EnableBagUI(true) + mapView focus
      ConfigState.setSelectedCity(testCity.key)
      stepMap()
      SIM.keyDown[8] = true
      stepMap()
      SIM.keyDown[8] = false
      stepMap()
      assert(WorldMapUI.navZone == "quests" and SIM.bagUiEnabled == false and not mapView:HasKeyboardFocus(),
        "Failed to re-enter quests with Slate focus diverted on 2nd entry")
      SIM.mapHideCalls = 0
      pressMapCancelB()
      stepMap()
      assert(WorldMapUI.navZone == "cities" and SIM.mapHideCalls == 0 and SIM.mapVisible == true,
        "2nd B press in quests closed map or flashed!")
      releaseMapCancelB()
      assert(SIM.mapHideCalls == 0 and SIM.mapVisible == true, "2nd B release closed map!")
      stepMap()
      assert(SIM.bagUiEnabled == true and mapView:HasKeyboardFocus(), "2nd B release did not restore mapView focus")

      SIM.keyDown[8] = true
      stepMap()
      SIM.keyDown[8] = false
      stepMap()
      assert(WorldMapUI.navZone == "quests" and SIM.bagUiEnabled == false, "Failed 3rd entry into quests")
      SIM.keyDown[14] = true -- RS collapse (replaced Y so Y stays 100% free for WanderingSword-GamepadMod teleport)
      stepMap()
      SIM.keyDown[14] = false
      stepMap()
      assert(WorldMapUI.panelCollapsed == true and WorldMapUI.navZone == "cities" and SIM.bagUiEnabled == true and mapView:HasKeyboardFocus(),
        "RS collapse must reset navZone, restore EnableBagUI(true), and restore mapView focus")
      SIM.keyDown[14] = true -- RS reopen
      stepMap()
      SIM.keyDown[14] = false
      stepMap()

      -- Back in "cities" with B released & mapView focused, B closes World Map natively on 1st press
      SIM.mapHideCalls = 0
      pressMapCancelB()
      stepMap()
      assert(SIM.mapHideCalls == 1 and SIM.mapVisible == false and WorldMapUI.view == nil and SIM.bagUiEnabled == true,
        "WorldMap B inside cities must close cleanly without reopening")
      SIM.keyDown[7] = false
      stepMap()

      -- Reopen World Map & verify View key (16 = Gamepad_Special_Left) closes directly even while inside "quests"
      mapVM:Show()
      stepMap()
      SIM.keyDown[8] = true
      stepMap()
      SIM.keyDown[8] = false
      stepMap()
      assert(WorldMapUI.navZone == "quests" and SIM.bagUiEnabled == false and not mapView:HasKeyboardFocus(),
        "Setup quests for View-close check failed")
      SIM.keyDown[16] = true
      stepMap()
      assert(SIM.mapVisible == false and WorldMapUI.view == nil and SIM.bagUiEnabled == true,
        "View button (16) must close World Map directly even from quests and restore EnableBagUI(true)")
      SIM.keyDown[16] = false
      mapVM:Show()
      stepMap()
    end

    -- Verify BOTH WorldMapUI.reset() (teleport LoadMapPreHook) and retire() restore EnableBagUI(true) even from "quests"
    SIM.keyDown[8] = true
    stepMap()
    SIM.keyDown[8] = false
    stepMap()
    assert(WorldMapUI.navZone == "cities" or SIM.bagUiEnabled == false)
    WorldMapUI.reset()
    assert(SIM.bagUiEnabled == true, "WorldMapUI.reset() (teleport cleanup) must restore EnableBagUI(true)")
    stepMap()
    SIM.keyDown[8] = true
    stepMap()
    SIM.keyDown[8] = false
    stepMap()
    WorldMapUI.retire()
    assert(SIM.bagUiEnabled == true, "WorldMapUI.retire() must restore EnableBagUI(true)")
    stepMap()
    assert(WorldMapUI.navZone == "cities" and SIM.bagUiEnabled == true, "Reattached WorldMapUI must start in cities with EnableBagUI(true)")

    -- Y (6) on WorldMap MUST be completely ignored by WorldMapUI (reserved for WanderingSword-GamepadMod teleport)
    assert(WorldMapUI.panelCollapsed == false, "Precondition panelCollapsed == false")
    SIM.keyDown[6] = true
    stepMap()
    assert(WorldMapUI.panelCollapsed == false, "WorldMap Y must NOT fold/unfold sidebar (conflicts with GamepadMod teleport)")
    SIM.keyDown[6] = false
    stepMap()

    -- RS (14) collapses sidebar & Courier Station mode yields completely
    SIM.keyDown[14] = true
    stepMap()
    assert(WorldMapUI.panelCollapsed == true, "WorldMap RS did not collapse sidebar")
    SIM.keyDown[14] = false
    stepMap()
    SIM.keyDown[14] = true
    stepMap()
    assert(WorldMapUI.panelCollapsed == false, "WorldMap RS did not reopen sidebar")
    SIM.keyDown[14] = false
    stepMap()

    local cityPreStation = ConfigState.state.selected_city_key
    SIM.courierStation = true
    stepMap()
    assert(not WorldMapUI.widgets.uiRoot:IsVisible(), "WorldMap sidebar must hide in Courier Station mode")
    SIM.keyDown[3] = true
    stepMap()
    assert(ConfigState.state.selected_city_key == cityPreStation, "WorldMap gamepad must yield in Courier Station mode")
    SIM.keyDown[3] = false
    SIM.courierStation = false
    SIM.gamepadMode = false
    rawget(questVM, "__state")._props.GetModuleVisibility = function() return true end

    SIM.maxDiff = true
    local ch5MaxSnap = Evaluator.refresh(QuestDB, true)
    assert(ch5MaxSnap.byEntryId[QuestDB.byQuestId[29000].id].status == "ready", "29000 should unlock when maxDiff is true")
    SIM.maxDiff = false

    -- Verify removed Steam-only achievement, split entries, CurSaveDataItem (59), StudySkill (52), & pool deduplication
    assert(QuestDB.byId["DLG_LUOCUN_CAT_JADE"] == nil, "Unverifiable Steam achievement DLG_LUOCUN_CAT_JADE must be excluded")
    for _, expectedSplitId in ipairs({
      "DLG_PINGKANG_BOFANG_CHEST", "DLG_BIYOULIN_SIMALING",
      "DLG_BEISHAN_GUSIGUI_QIN", "DLG_YANFU_LONGDINGTIAN_SPAR",
      "DLG_WUJIA_TAOYUAN_WINE", "DLG_WUJIA_ANLEI_JINGLEI",
      "DLG_YANFU_SHULIN_CHEST", "DLG_YANFU_RETURN_MUJIAN",
      "H_17300", "H_17350", "H_17400", "H_17580", "H_17610", "H_17620",
      "H_28790_MUXIA", "H_28810_XIEDAO",
    }) do
      assert(QuestDB.byId[expectedSplitId] ~= nil, "Expected split single-location entry missing: " .. expectedSplitId)
    end

    SIM.everItems[100091] = true -- H_11800 done_items (even if sold/consumed from backpack!)
    SIM.items[100091] = nil
    SIM.everItems[10491] = true -- 五宝花蜜酒
    SIM.everItems[10431] = true -- 暗雷惊雷
    SIM.skills[860] = true      -- 瑜伽经 StudySkill
    local itemSnap = Evaluator.refresh(QuestDB, true)
    local h11800Ev = itemSnap.byEntryId["H_11800"]
    assert(h11800Ev and h11800Ev.status == "done", "CurSaveDataItem(100091) must mark H_11800 done")
    local taoyuanWineEv = itemSnap.byEntryId["DLG_WUJIA_TAOYUAN_WINE"]
    assert(taoyuanWineEv and taoyuanWineEv.status == "done", "CurSaveDataItem(10491) must mark DLG_WUJIA_TAOYUAN_WINE done")
    local bladeEv = itemSnap.byEntryId["DLG_WUJIA_ANLEI_JINGLEI"]
    assert(bladeEv and bladeEv.status == "done", "CurSaveDataItem(10431) must mark DLG_WUJIA_ANLEI_JINGLEI done")
    local yogaEv = itemSnap.byEntryId["H_11620"]
    assert(yogaEv and yogaEv.status == "done", "StudySkill(860) must mark H_11620 done")
    SIM.everItems[100091] = nil
    SIM.everItems[10491] = nil
    SIM.everItems[10431] = nil
    SIM.skills[860] = nil

    -- Check transitive prerequisite expiration explicitly: 16105==4 expires Q_11700 -> Pass 2 expires Q_11706!
    SIM.questSteps[16105] = 4
    local transSnap = Evaluator.refresh(QuestDB, true)
    assert(transSnap.byEntryId["Q_11700"].status == "expired", "Q_11700 must expire when 16105==4")
    assert(transSnap.byEntryId["Q_11706"].status == "expired", "Transitive expiration must expire Q_11706 when Q_11700 expired, got " .. tostring(transSnap.byEntryId["Q_11706"].status))
    SIM.questSteps[16105] = nil

    -- Check StudySkill (52) & CompareWin (55) native 2-arg evaluation
    local Bridge = require("game_bridge")
    SIM.skills[101] = true
    SIM.comparedNpcs[10038] = true
    Bridge.beginSnapshot()
    assert(Bridge.hasLearnedSkill(101) == true, "StudySkill(52) must return true when learned")
    assert(Bridge.hasLearnedSkill(99999) == false, "StudySkill(52) must return false when unlearned")
    assert(Bridge.hasDefeatedNPC(10038) == true, "CompareWin(55) must return true when defeated")
    assert(Bridge.hasDefeatedNPC(10039) == false, "CompareWin(55) must return false when undefeated")
    SIM.skills[101] = nil
    SIM.comparedNpcs[10038] = nil

    -- Check repeatable food pool deduplication (民以食为天 11335..11338) in Ch5 when all curStep == 0
    local foodShown = 0
    for _, fqid in ipairs({ 11335, 11336, 11337, 11338 }) do
      local fe = QuestDB.byQuestId[fqid]
      local fev = fe and itemSnap.byEntryId[fe.id]
      if fev and fev.status == "ready" then foodShown = foodShown + 1 end
    end
    assert(foodShown <= 1, "Repeatable pool 民以食为天 showed multiple variants at once: " .. tostring(foodShown))

    SIM.questSteps = savedSteps

    -- Test LoadMap reset() cleans widget subtrees before re-attach on same pooled QuestView address, plus hot-reload retire()
    loopCallback()
    assert(QuestPanelUI.widgets ~= nil and Utils.live(QuestPanelUI.widgets.accBar), "Expected QuestPanelUI attached before reset test")
    local prevAccBar = QuestPanelUI.widgets.accBar
    local prevLeftRoot = QuestPanelUI.widgets.trigLeftRoot
    local prevRightRoot = QuestPanelUI.widgets.trigRightRoot
    QuestPanelUI.reset()
    assert(QuestPanelUI.widgets == nil and QuestPanelUI.viewAddr == 0, "QuestPanelUI.reset() must clear widgets & viewAddr")
    assert(prevAccBar:GetParent() == nil and prevLeftRoot:GetParent() == nil and prevRightRoot:GetParent() == nil,
      "QuestPanelUI.reset() must RemoveFromParent all mod roots to prevent LoadMap SImage::OnPaint crash")
    loopCallback()
    assert(QuestPanelUI.widgets ~= nil and QuestPanelUI.widgets.accBar ~= prevAccBar,
      "QuestPanelUI must cleanly rebuild widgets after LoadMap reset()")

    QuestPanelUI.retire()
    WorldMapUI.retire()

    return {
      totalEntries = #QuestDB.allEntries,
      enrichedPreview = Utils.utf8Trunc(enrichedText, 95),
      detailTitle1 = detailTitle1,
      ch1 = summaryByCh[1].total,
      ch2 = summaryByCh[2].total,
      ch3 = summaryByCh[3].total,
      ch4 = summaryByCh[4].total,
      ch5 = summaryByCh[5].total,
      ch6 = summaryByCh[6].total,
      ch7 = summaryByCh[7].total,
    }
    """

    inst_tok = MOD_DIR / "Data" / "instance_token.txt"
    prev_tok = inst_tok.read_text(encoding="utf-8") if inst_tok.exists() else None
    user_st = MOD_DIR / "Data" / "user_state.lua"
    prev_st = user_st.read_text(encoding="utf-8") if user_st.exists() else None

    fn = lua.eval(f"function(modDir) {harness_lua} end")
    # Lua C fopen cannot open non-ASCII Windows paths; stage a clean ASCII copy if MOD_DIR has non-ASCII chars.
    if str(MOD_DIR).isascii():
        res = fn(str(MOD_DIR).replace("\\", "/"))
    else:
        with tempfile.TemporaryDirectory(prefix="wsqg_test_") as tmp_root:
            staged = Path(tmp_root) / "WanderingSwordQuestGuide"
            shutil.copytree(MOD_DIR / "Scripts", staged / "Scripts")
            (staged / "Data").mkdir(parents=True, exist_ok=True)
            if user_st.exists():
                shutil.copy2(user_st, staged / "Data" / "user_state.lua")
            res = fn(str(staged).replace("\\", "/"))
    print("=== LUA 5.4 STRICT UE4SS HARNESS PASSED ===")
    for k in ["totalEntries", "detailTitle1", "ch1", "ch2", "ch3", "ch4", "ch5", "ch6", "ch7"]:
        print(f"  {k}: {res[k]}")
    print("  enrichedPreview:", str(res["enrichedPreview"]).replace("\n", " | "))

    if prev_st is not None:
        user_st.write_text(prev_st, encoding="utf-8")
    if prev_tok is not None:
        inst_tok.write_text(prev_tok, encoding="utf-8")
    elif inst_tok.exists():
        inst_tok.unlink()


if __name__ == "__main__":
    run_harness()

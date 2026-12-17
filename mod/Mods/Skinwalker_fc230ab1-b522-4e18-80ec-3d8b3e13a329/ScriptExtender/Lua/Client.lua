local window, body, toast, toastLine

local function hex(code, alpha)
    return { tonumber(code:sub(2, 3), 16) / 255, tonumber(code:sub(4, 5), 16) / 255, tonumber(code:sub(6, 7), 16) / 255,
        alpha or 1 }
end

-- BG3's own look: dark warm panels, gold trim. boss trophies get the legendary gold
local PANEL, PANEL_LIGHT = hex("#17130f"), hex("#2a221a")
local GOLD, GOLD_TEXT, DIM = hex("#c9a45c"), hex("#e8cf8f"), hex("#8a7a5c")
local BOSS_GOLD, PLAIN = hex("#e0a83a"), hex("#e9e1d1")

local function styleWindow(target)
    target:SetColor("WindowBg", PANEL)
    target:SetColor("ChildBg", PANEL)
    target:SetColor("PopupBg", PANEL)
    target:SetColor("TitleBg", PANEL)
    target:SetColor("TitleBgActive", PANEL_LIGHT)
    target:SetColor("TitleBgCollapsed", PANEL)
    target:SetColor("Border", GOLD)
    target:SetColor("Separator", GOLD)
    target:SetColor("Text", GOLD_TEXT)
    target:SetColor("TextDisabled", DIM)
    target:SetColor("FrameBg", PANEL_LIGHT)
    target:SetColor("FrameBgHovered", hex("#3a2f22"))
    target:SetColor("FrameBgActive", hex("#4a3b29"))
    target:SetColor("CheckMark", GOLD)
    target:SetColor("Button", PANEL_LIGHT)
    target:SetColor("ButtonHovered", hex("#4a3b29"))
    target:SetColor("ButtonActive", hex("#5c4a33"))
    target:SetColor("Header", PANEL_LIGHT)
    target:SetColor("HeaderHovered", hex("#3a2f22"))
    target:SetColor("Tab", PANEL_LIGHT)
    target:SetColor("TabHovered", hex("#4a3b29"))
    target:SetColor("TabActive", hex("#5c4a33"))
    target:SetColor("ScrollbarBg", PANEL)
    target:SetColor("ScrollbarGrab", hex("#5c4a33"))
    target:SetStyle("WindowBorderSize", 1.5)
    target:SetStyle("FrameBorderSize", 1)
    target:SetStyle("WindowRounding", 4)
    target:SetStyle("FrameRounding", 2)
    target:SetStyle("WindowPadding", 12, 10)
    target:SetStyle("ItemSpacing", 8, 6)
end

local function trophyName(trophyId)
    return Ext.Loca.GetTranslatedString(SW.Trophies[trophyId].name)
end

local function nameColour(trophyId)
    return SW.Trophies[trophyId].boss and BOSS_GOLD or PLAIN
end

-- hovering the icon or the name says what the trophy does
local function trophyTip(widget, trophyId)
    local trophy = SW.Trophies[trophyId]
    local tooltip = widget:Tooltip()
    tooltip:AddText(trophyName(trophyId)):SetColor("Text", nameColour(trophyId))
    tooltip:AddText(trophy.boss and trophy.slot .. ", boss" or trophy.slot):SetColor("Text", DIM)
    if trophy.hit then
        local hitText = tooltip:AddText(Ext.Loca.GetTranslatedString(trophy.hit))
        hitText:SetColor("Text", GOLD_TEXT)
        hitText.TextWrapPos = 380
    end
    tooltip:AddText(Ext.Loca.GetTranslatedString(trophy.desc)).TextWrapPos = 380
end

-- the name widget goes after it with SameLine
local function trophyLine(parent, trophyId)
    local icon = parent:AddImage(SW.Trophies[trophyId].icon, { 32, 32 })
    trophyTip(icon, trophyId)
end

local HINTS = {
    pick = "Open a slot's tab and tick Wear on a trophy, it goes on straight away. Change it any time outside a fight.",
    view = "You can change what you wear once the fight is over. Fresh Kill puts one on early when you harvest.",
}

local function addBestiary(tab, owned)
    tab:AddText("Every creature you can harvest and what it gives.")
    local byCreature = {}
    for trophyId, trophy in pairs(SW.Trophies) do
        for _, creature in ipairs(trophy.creatures) do
            byCreature[creature] = byCreature[creature] or {}
            table.insert(byCreature[creature], trophyId)
        end
    end
    local creatures = {}
    for creature in pairs(byCreature) do creatures[#creatures + 1] = creature end
    table.sort(creatures, function(a, b) return SW.Creatures[a] < SW.Creatures[b] end)
    local slotOrder = {}
    for i, slot in ipairs(SW.Slots) do slotOrder[slot] = i end
    for _, creature in ipairs(creatures) do
        local trophyIds = byCreature[creature]
        table.sort(trophyIds, function(a, b) return slotOrder[SW.Trophies[a].slot] < slotOrder[SW.Trophies[b].slot] end)
        tab:AddSeparatorText(SW.Creatures[creature])
        for _, trophyId in ipairs(trophyIds) do
            trophyLine(tab, trophyId)
            local label = tab:AddText(string.format("%s  (%s)", trophyName(trophyId), SW.Trophies[trophyId].slot))
            label.SameLine = true
            label:SetColor("Text", nameColour(trophyId))
            trophyTip(label, trophyId)
            local mark = tab:AddText(owned[trophyId] and "on your rack" or "")
            mark.SameLine = true
            mark:SetColor("Text", GOLD)
        end
    end
end

-- the game's own menu sounds, played on the HUD emitter like its context menus
local function uiSound(eventName)
    Ext.Audio.PostEvent("HUD", eventName)
end

local function showRack(data)
    -- a new window starts out Open, so check before making it
    local opening = not window or not window.Open
    if not window then
        window = Ext.IMGUI.NewWindow("Trophy Rack")
        window.Closeable = true
        window.OnClose = function() uiSound("UI_HUD_Shared_Close") end
        styleWindow(window)
    end
    if body then body:Destroy() end
    body = window:AddGroup("rack")
    if opening then
        -- every open, so it doesn't come back at whatever size it was left
        local viewport = Ext.IMGUI.GetViewportSize()
        window:SetSize({ math.max(760, viewport[1] * 0.34), math.max(720, viewport[2] * 0.7) }, "Always")
        uiSound("UI_HUD_ContextMenu_Open")
    end
    window.Open = true

    local worn = {}
    for slot, trophyId in pairs(data.worn) do worn[slot] = trophyId end
    local function wornCount()
        local count = 0
        for _ in pairs(worn) do count = count + 1 end
        return count
    end
    local function bossCount()
        local count = 0
        for _, trophyId in pairs(worn) do
            if SW.Trophies[trophyId].boss then count = count + 1 end
        end
        return count
    end
    local owned = {}
    for _, trophyId in ipairs(data.rack) do owned[trophyId] = true end
    local picking = data.mode ~= "view"

    local counter = body:AddText("")
    counter:SetColor("Text", GOLD)
    local tally = body:AddText(string.format("Hunter's Tally +%d, %d trophies on the rack", data.tally, data.count))
    tally.SameLine = true
    tally:SetColor("Text", DIM)
    local hint = body:AddText(HINTS[data.mode] or HINTS.view)
    hint:SetColor("Text", DIM)
    hint.TextWrapPos = 0
    -- a save can come in over the boss limit (the bulette and displacer beast became bosses), say why
    local warning = body:AddText("")
    warning:SetColor("Text", BOSS_GOLD)
    warning.TextWrapPos = 0
    -- why a tick didn't take
    local note = body:AddText("")
    note:SetColor("Text", BOSS_GOLD)
    note.TextWrapPos = 0
    note.Visible = false

    -- a level-up pick that was already on the rack comes back as a free choice
    if data.spare > 0 then
        body:AddSeparatorText(data.spare > 1 and string.format("Choose a trophy (%d left)", data.spare)
            or "Choose a trophy"):SetColor("Text", GOLD)
        local reason = body:AddText("You picked a trophy you already had, choose another common one.")
        reason:SetColor("Text", DIM)
        local choices = {}
        for trophyId, trophy in pairs(SW.Trophies) do
            if trophy.starter and not owned[trophyId] then choices[#choices + 1] = trophyId end
        end
        -- every common one owned already, then anything that isn't a boss
        if #choices == 0 then
            for trophyId, trophy in pairs(SW.Trophies) do
                if not trophy.boss and not owned[trophyId] then choices[#choices + 1] = trophyId end
            end
        end
        table.sort(choices, function(a, b) return trophyName(a) < trophyName(b) end)
        local names = {}
        for i, trophyId in ipairs(choices) do
            names[i] = trophyName(trophyId) .. " (" .. SW.Trophies[trophyId].slot .. ")"
        end
        local combo = body:AddCombo("##spare")
        combo.Options = names
        combo.SelectedIndex = 0
        local takeButton = body:AddButton("Take it")
        takeButton.SameLine = true
        takeButton.OnClick = function()
            local trophyId = choices[combo.SelectedIndex + 1]
            if trophyId then
                Ext.Net.PostMessageToServer("SW_SparePick", Ext.Json.Stringify({ char = data.char, id = trophyId }))
            end
        end
    end

    local tabs = body:AddTabBar("tabs")
    local wornTab = tabs:AddTabItem("Worn")
    local overview

    -- icon, name in its colour, then the hit line and what it does
    local function describe(cell, trophyId, withDesc)
        local trophy = SW.Trophies[trophyId]
        local nameText = cell:AddText(trophyName(trophyId) .. (trophy.boss and "  (boss)" or ""))
        nameText:SetColor("Text", nameColour(trophyId))
        trophyTip(nameText, trophyId)
        if trophy.hit then
            local hitText = cell:AddText(Ext.Loca.GetTranslatedString(trophy.hit))
            hitText:SetColor("Text", GOLD_TEXT)
            hitText.TextWrapPos = 0
        end
        if withDesc or not trophy.hit then
            local descText = cell:AddText(Ext.Loca.GetTranslatedString(trophy.desc))
            descText:SetColor("Text", DIM)
            descText.TextWrapPos = 0
        end
    end

    local function newTable(parent, tableName, firstHeader)
        local trophyTable = parent:AddTable(tableName, 3)
        -- this SE build has each table flag as its own bool, there's no Flags property
        trophyTable.RowBg = true
        trophyTable.BordersInnerH = true
        trophyTable.PadOuterX = true
        trophyTable:SetColor("TableRowBg", PANEL)
        trophyTable:SetColor("TableRowBgAlt", hex("#1e1913"))
        trophyTable:SetColor("TableBorderLight", hex("#3a2f22"))
        -- no width, it fits the Wear checkbox at any UI scale
        trophyTable:AddColumn(firstHeader, "WidthFixed")
        trophyTable:AddColumn("", "WidthFixed", 44)
        trophyTable:AddColumn("", "WidthStretch")
        return trophyTable
    end

    local function fillOverview()
        if overview then overview:Destroy() end
        overview = newTable(wornTab, "worn", "")
        for _, slot in ipairs(SW.Slots) do
            local row = overview:AddRow()
            row.MinHeight = 44
            row:AddCell():AddText(slot):SetColor("Text", GOLD)
            local iconCell, infoCell = row:AddCell(), row:AddCell()
            local trophyId = worn[slot]
            if trophyId then
                trophyTip(iconCell:AddImage(SW.Trophies[trophyId].icon, { 40, 40 }), trophyId)
                describe(infoCell, trophyId, false)
            else
                local hasSpare = false
                for _, otherId in ipairs(data.rack) do
                    if SW.Trophies[otherId] and SW.Trophies[otherId].slot == slot then hasSpare = true end
                end
                infoCell:AddText(hasSpare and string.format("empty, pick one in the %s tab", slot) or "empty")
                    :SetColor("Text", DIM)
            end
        end
    end

    local function refresh()
        counter.Label = string.format("Wearing %d of %d", wornCount(), data.cap)
        local bosses = bossCount()
        if bosses <= data.bossCap then
            warning.Label = ""
        elseif data.mode == "view" then
            warning.Label = string.format("You wear %d boss trophies but the limit is %d. The bulette and the displacer "
                .. "beast are boss trophies now, take one off once the fight is over.", bosses, data.bossCap)
        else
            warning.Label = string.format("%d boss trophies, the limit is %d. The bulette and the displacer beast are "
                .. "boss trophies now, untick one.", bosses, data.bossCap)
        end
        warning.Visible = warning.Label ~= ""
        fillOverview()
    end

    local allBoxes = {}
    for _, slot in ipairs(SW.Slots) do
        local trophyIds = {}
        for _, trophyId in ipairs(data.rack) do
            if SW.Trophies[trophyId] and SW.Trophies[trophyId].slot == slot then trophyIds[#trophyIds + 1] = trophyId end
        end
        table.sort(trophyIds, function(a, b) return trophyName(a) < trophyName(b) end)
        local tab = tabs:AddTabItem(slot)
        if #trophyIds == 0 then
            local noneText = tab:AddText(string.format("No %s trophies yet. The Bestiary tab shows which creatures have them.",
                slot:lower()))
            noneText:SetColor("Text", DIM)
            noneText.TextWrapPos = 0
        else
            local trophyTable = newTable(tab, slot, "")
            local boxes = {}
            for _, trophyId in ipairs(trophyIds) do
                local row = trophyTable:AddRow()
                row.MinHeight = 44
                local pickCell = row:AddCell()
                trophyTip(row:AddCell():AddImage(SW.Trophies[trophyId].icon, { 40, 40 }), trophyId)
                describe(row:AddCell(), trophyId, true)
                if picking then
                    local checkbox = pickCell:AddCheckbox("Wear##" .. trophyId, worn[slot] == trophyId)
                    boxes[trophyId] = checkbox
                    allBoxes[trophyId] = checkbox
                    checkbox.OnChange = function(changed)
                        note.Visible = false
                        if changed.Checked then
                            if not worn[slot] and wornCount() >= data.cap then
                                changed.Checked = false
                                uiSound("UI_HUD_Shared_Close")
                                note.Label = string.format("You're already wearing %d of %d. Untick one in another "
                                    .. "slot first (the Worn tab shows which).", data.cap, data.cap)
                                note.Visible = true
                                return
                            end
                            if worn[slot] and boxes[worn[slot]] then boxes[worn[slot]].Checked = false end
                            -- one boss trophy at a time (two with apex predator), at the limit a new one drops an old one
                            if SW.Trophies[trophyId].boss then
                                local bosses = 0
                                for otherSlot, wornId in pairs(worn) do
                                    if otherSlot ~= slot and SW.Trophies[wornId].boss then bosses = bosses + 1 end
                                end
                                for otherSlot, wornId in pairs(worn) do
                                    if bosses >= data.bossCap and otherSlot ~= slot and SW.Trophies[wornId].boss then
                                        worn[otherSlot] = nil
                                        bosses = bosses - 1
                                        if allBoxes[wornId] then allBoxes[wornId].Checked = false end
                                    end
                                end
                            end
                            worn[slot] = trophyId
                            uiSound("UI_HUD_Learn_Spell")
                        elseif worn[slot] == trophyId then
                            worn[slot] = nil
                            uiSound("UI_HUD_ContextMenu_Select")
                        end
                        Ext.Net.PostMessageToServer("SW_Wear", Ext.Json.Stringify({ char = data.char, worn = worn }))
                        refresh()
                    end
                elseif worn[slot] == trophyId then
                    pickCell:AddText("worn"):SetColor("Text", GOLD)
                end
            end
        end
    end

    addBestiary(tabs:AddTabItem("Bestiary"), owned)
    refresh()
end

Ext.RegisterNetListener("SW_Rack", function(_, payload)
    showRack(Ext.Json.Parse(payload))
end)

Ext.RegisterNetListener("SW_Close", function()
    if window then window.Open = false end
end)

-- the pick after casting harvest. closing it any way but a pick sends a cancel, which refunds the cast
local picker, pickBody, pickMsg

-- a newer message keeps the window up for its own full time
local toastCount = 0

local function showToast(text, colour, duration)
    if not toast then
        toast = Ext.IMGUI.NewWindow("Skinwalker")
        toast.Closeable = true
        styleWindow(toast)
        toastLine = toast:AddText("")
        toastLine.TextWrapPos = 420
    end
    toastLine.Label = text
    toastLine:SetColor("Text", colour or GOLD_TEXT)
    toast:SetSize({ 0, 0 })
    toast.Open = true
    toastCount = toastCount + 1
    local thisToast = toastCount
    Ext.Timer.WaitFor(duration or 5000, function()
        if toastCount == thisToast then toast.Open = false end
    end)
end

Ext.RegisterNetListener("SW_Toast", function(_, payload)
    showToast(Ext.Json.Parse(payload).text, nil, 8000)
end)

local AFTER = {
    worn = "New trophy: %s. You're wearing it now.",
    later = "New trophy: %s. You'll wear it once the fight is over.",
    rack = "New trophy: %s. It's on your rack, open Trophy Rack to wear it.",
    fresh = "Fresh Kill: you're wearing %s now.",
}

Ext.RegisterNetListener("SW_Harvested", function(_, payload)
    local message = Ext.Json.Parse(payload)
    -- the server has settled it, so the popup has nothing left to answer
    if picker then
        pickMsg = nil
        picker.Open = false
    end
    if message.id then
        showToast(string.format(AFTER[message.result] or AFTER.rack, trophyName(message.id)), nameColour(message.id),
            6000)
    else
        showToast(message.nothing and "Nothing left to harvest." or "Nothing new to take from this body.", nil, 4000)
    end
end)

-- putOnNow = fresh kill, on straight away in a fight. the server checks it's still there
local function answerPick(trophyId, wear, putOnNow)
    if not pickMsg then return end
    uiSound(trophyId and "UI_HUD_ContextMenu_Select" or "UI_HUD_Shared_Close")
    Ext.Net.PostMessageToServer("SW_HarvestChoice", Ext.Json.Stringify({ char = pickMsg.char, corpse = pickMsg.corpse,
        id = trophyId, wear = wear == true, now = putOnNow == true }))
    pickMsg = nil
    picker.Open = false
end

Ext.RegisterNetListener("SW_HarvestPick", function(_, payload)
    local message = Ext.Json.Parse(payload)
    if not picker then
        picker = Ext.IMGUI.NewWindow("Harvest##pick")
        picker.Closeable = true
        styleWindow(picker)
        picker.OnClose = function() answerPick(nil) end
    end
    if pickBody then pickBody:Destroy() end
    pickBody = picker:AddGroup("pick")
    pickMsg = message

    local title = pickBody:AddSeparatorText(message.name ~= "" and message.name or "Corpse")
    title:SetColor("Text", GOLD)
    local anyNew = false
    for _, offer in ipairs(message.offers) do
        if not offer.owned then anyNew = true end
    end
    local intro = pickBody:AddText(anyNew and "Take one trophy:"
        or "Nothing new on this body, but Fresh Kill can put on one you have:")
    intro.TextWrapPos = 480
    if message.freshKill and anyNew then
        local readyText = pickBody:AddText("Fresh Kill is ready: one trophy from this body can go on right now, "
            .. "a new one or one you already have.")
        readyText:SetColor("Text", DIM)
        readyText.TextWrapPos = 480
    end
    for _, offer in ipairs(message.offers) do
        local trophy = SW.Trophies[offer.id]
        local icon = pickBody:AddImage(trophy.icon, { 40, 40 })
        -- owned ones only light up when fresh kill can put them on
        local greyed = offer.owned and not (message.freshKill and offer.fits)
        local suffix = offer.worn and "  (wearing)" or offer.owned and "  (on your rack)" or ""
        local nameText = pickBody:AddText(trophyName(offer.id) .. suffix)
        nameText.SameLine = true
        nameText:SetColor("Text", greyed and DIM or nameColour(offer.id))
        trophyTip(nameText, offer.id)
        if greyed then icon.Tint = { 0.5, 0.5, 0.5, 0.6 } end
        local slotText = pickBody:AddText(trophy.boss and trophy.slot .. ", boss" or trophy.slot)
        slotText.SameLine = true
        slotText:SetColor("Text", greyed and DIM or GOLD)
        -- claws and jaws all open with the same natural weapon sentence, their own hit says more
        local effect = pickBody:AddText(Ext.Loca.GetTranslatedString(trophy.hit or trophy.desc))
        effect:SetColor("Text", greyed and DIM or GOLD_TEXT)
        -- a bit under the window width, a late scrollbar ate the end of 520-wide lines
        effect.TextWrapPos = 480
        -- say what each button does to what she's wearing, so the rack never has to be opened just for this
        if offer.fits and offer.replaces and not greyed then
            local swapText = pickBody:AddText("Wearing it takes off " .. trophyName(offer.replaces) .. ".")
            swapText:SetColor("Text", DIM)
        end
        if message.freshKill and offer.fits then
            local nowButton = pickBody:AddButton("Wear now (Fresh Kill)##n" .. offer.id)
            nowButton.OnClick = function() answerPick(offer.id, true, true) end
        end
        if not offer.owned then
            local afterFight = message.fight and " after the fight" or ""
            -- the takes-off line sits above on its own, a long name pushed Keep on rack off the window
            if offer.fits and offer.replaces then
                local wearButton = pickBody:AddButton(string.format("Take and wear%s##w%s", afterFight, offer.id))
                wearButton.OnClick = function() answerPick(offer.id, true) end
                local keepButton = pickBody:AddButton("Keep on rack##k" .. offer.id)
                keepButton.SameLine = true
                keepButton.OnClick = function() answerPick(offer.id, false) end
            elseif offer.fits then
                local wearButton = pickBody:AddButton(string.format("Take and wear%s##w%s", afterFight, offer.id))
                wearButton.OnClick = function() answerPick(offer.id, true) end
            else
                local keepButton = pickBody:AddButton("Take##k" .. offer.id)
                keepButton.OnClick = function() answerPick(offer.id, false) end
                local reason = pickBody:AddText("Goes on your rack, no room to wear it right now.")
                reason.SameLine = true
                reason:SetColor("Text", DIM)
            end
        end
        pickBody:AddSpacing()
    end
    pickBody:AddSeparator()
    local cancelButton = pickBody:AddButton("Cancel")
    cancelButton.OnClick = function() answerPick(nil) end

    -- middle of the screen, a bit high so it stays clear of the hotbar
    local viewport = Ext.IMGUI.GetViewportSize()
    -- fixed width, 0 height makes imgui fit the height to what's in it. it measures last frame's content, so fit again
    -- once the new rows have been drawn
    picker:SetSize({ 520, 0 })
    picker:SetPos({ viewport[1] / 2, viewport[2] * 0.42 }, nil, { 0.5, 0.5 })
    uiSound("UI_HUD_ContextMenu_Open")
    picker.Open = true
    -- twice, wrapped lines can take another frame to settle
    for _, delay in ipairs({ 100, 300 }) do
        Ext.Timer.WaitFor(delay, function()
            picker:SetSize({ 520, 0 })
            picker:SetPos({ viewport[1] / 2, viewport[2] * 0.42 }, nil, { 0.5, 0.5 })
        end)
    end
end)

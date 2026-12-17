local window, body, toast, toastLine

local function hex(s, alpha)
    return { tonumber(s:sub(2, 3), 16) / 255, tonumber(s:sub(4, 5), 16) / 255, tonumber(s:sub(6, 7), 16) / 255, alpha or 1 }
end

-- BG3's own look: dark warm panels, gold trim. boss trophies get the legendary gold
local PANEL, PANEL_LIGHT = hex("#17130f"), hex("#2a221a")
local GOLD, GOLD_TEXT, DIM = hex("#c9a45c"), hex("#e8cf8f"), hex("#8a7a5c")
local BOSS_GOLD, PLAIN = hex("#e0a83a"), hex("#e9e1d1")

local function styleWindow(win)
    win:SetColor("WindowBg", PANEL)
    win:SetColor("ChildBg", PANEL)
    win:SetColor("PopupBg", PANEL)
    win:SetColor("TitleBg", PANEL)
    win:SetColor("TitleBgActive", PANEL_LIGHT)
    win:SetColor("TitleBgCollapsed", PANEL)
    win:SetColor("Border", GOLD)
    win:SetColor("Separator", GOLD)
    win:SetColor("Text", GOLD_TEXT)
    win:SetColor("TextDisabled", DIM)
    win:SetColor("FrameBg", PANEL_LIGHT)
    win:SetColor("FrameBgHovered", hex("#3a2f22"))
    win:SetColor("FrameBgActive", hex("#4a3b29"))
    win:SetColor("CheckMark", GOLD)
    win:SetColor("Button", PANEL_LIGHT)
    win:SetColor("ButtonHovered", hex("#4a3b29"))
    win:SetColor("ButtonActive", hex("#5c4a33"))
    win:SetColor("Header", PANEL_LIGHT)
    win:SetColor("HeaderHovered", hex("#3a2f22"))
    win:SetColor("Tab", PANEL_LIGHT)
    win:SetColor("TabHovered", hex("#4a3b29"))
    win:SetColor("TabActive", hex("#5c4a33"))
    win:SetColor("ScrollbarBg", PANEL)
    win:SetColor("ScrollbarGrab", hex("#5c4a33"))
    win:SetStyle("WindowBorderSize", 1.5)
    win:SetStyle("FrameBorderSize", 1)
    win:SetStyle("WindowRounding", 4)
    win:SetStyle("FrameRounding", 2)
    win:SetStyle("WindowPadding", 12, 10)
    win:SetStyle("ItemSpacing", 8, 6)
end

local function trophyName(id)
    return Ext.Loca.GetTranslatedString(SW.Trophies[id].name)
end

local function nameColour(id)
    return SW.Trophies[id].boss and BOSS_GOLD or PLAIN
end

-- hovering the icon or the name says what the trophy does
local function trophyTip(widget, id)
    local t = SW.Trophies[id]
    local tip = widget:Tooltip()
    tip:AddText(trophyName(id)):SetColor("Text", nameColour(id))
    tip:AddText(t.boss and t.slot .. ", boss" or t.slot):SetColor("Text", DIM)
    if t.hit then
        local hit = tip:AddText(Ext.Loca.GetTranslatedString(t.hit))
        hit:SetColor("Text", GOLD_TEXT)
        hit.TextWrapPos = 380
    end
    tip:AddText(Ext.Loca.GetTranslatedString(t.desc)).TextWrapPos = 380
end

-- the name widget goes after it with SameLine
local function trophyLine(parent, id)
    local icon = parent:AddImage(SW.Trophies[id].icon, { 32, 32 })
    trophyTip(icon, id)
end

local HINTS = {
    pick = "Open a slot's tab and tick Wear on a trophy, it goes on straight away. Change it any time outside a fight.",
    view = "You can change what you wear once the fight is over. Fresh Kill puts one on early when you harvest.",
}

local function addBestiary(tab, owned)
    tab:AddText("Every creature you can harvest and what it gives.")
    local byCreature = {}
    for id, t in pairs(SW.Trophies) do
        for _, creature in ipairs(t.creatures) do
            byCreature[creature] = byCreature[creature] or {}
            table.insert(byCreature[creature], id)
        end
    end
    local creatures = {}
    for creature in pairs(byCreature) do creatures[#creatures + 1] = creature end
    table.sort(creatures, function(a, b) return SW.Creatures[a] < SW.Creatures[b] end)
    local slotOrder = {}
    for i, slot in ipairs(SW.Slots) do slotOrder[slot] = i end
    for _, creature in ipairs(creatures) do
        local ids = byCreature[creature]
        table.sort(ids, function(a, b) return slotOrder[SW.Trophies[a].slot] < slotOrder[SW.Trophies[b].slot] end)
        tab:AddSeparatorText(SW.Creatures[creature])
        for _, id in ipairs(ids) do
            trophyLine(tab, id)
            local label = tab:AddText(string.format("%s  (%s)", trophyName(id), SW.Trophies[id].slot))
            label.SameLine = true
            label:SetColor("Text", nameColour(id))
            trophyTip(label, id)
            local mark = tab:AddText(owned[id] and "on your rack" or "")
            mark.SameLine = true
            mark:SetColor("Text", GOLD)
        end
    end
end

-- the game's own menu sounds, played on the HUD emitter like its context menus
local function uiSound(name)
    Ext.Audio.PostEvent("HUD", name)
end

local function showRack(data)
    if not window then
        window = Ext.IMGUI.NewWindow("Trophy Rack")
        window.Closeable = true
        window.OnClose = function() uiSound("UI_HUD_Shared_Close") end
        window:SetSize({760, 720})
        styleWindow(window)
    end
    if body then body:Destroy() end
    body = window:AddGroup("rack")
    if not window.Open then uiSound("UI_HUD_ContextMenu_Open") end
    window.Open = true

    local worn = {}
    for slot, id in pairs(data.worn) do worn[slot] = id end
    local function wornCount()
        local n = 0
        for _ in pairs(worn) do n = n + 1 end
        return n
    end
    local function bossCount()
        local n = 0
        for _, id in pairs(worn) do
            if SW.Trophies[id].boss then n = n + 1 end
        end
        return n
    end
    local owned = {}
    for _, id in ipairs(data.rack) do owned[id] = true end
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
        local why = body:AddText("You picked a trophy you already had, choose another common one.")
        why:SetColor("Text", DIM)
        local choices = {}
        for id, t in pairs(SW.Trophies) do
            if t.starter and not owned[id] then choices[#choices + 1] = id end
        end
        -- every common one owned already, then anything that isn't a boss
        if #choices == 0 then
            for id, t in pairs(SW.Trophies) do
                if not t.boss and not owned[id] then choices[#choices + 1] = id end
            end
        end
        table.sort(choices, function(a, b) return trophyName(a) < trophyName(b) end)
        local names = {}
        for i, id in ipairs(choices) do names[i] = trophyName(id) .. " (" .. SW.Trophies[id].slot .. ")" end
        local combo = body:AddCombo("##spare")
        combo.Options = names
        combo.SelectedIndex = 0
        local take = body:AddButton("Take it")
        take.SameLine = true
        take.OnClick = function()
            local id = choices[combo.SelectedIndex + 1]
            if id then Ext.Net.PostMessageToServer("SW_SparePick", Ext.Json.Stringify({ char = data.char, id = id })) end
        end
    end

    local tabs = body:AddTabBar("tabs")
    local wornTab = tabs:AddTabItem("Worn")
    local overview

    -- icon, name in its colour, then the hit line and what it does
    local function describe(cell, id, full)
        local t = SW.Trophies[id]
        local name = cell:AddText(trophyName(id) .. (t.boss and "  (boss)" or ""))
        name:SetColor("Text", nameColour(id))
        trophyTip(name, id)
        if t.hit then
            local hit = cell:AddText(Ext.Loca.GetTranslatedString(t.hit))
            hit:SetColor("Text", GOLD_TEXT)
            hit.TextWrapPos = 0
        end
        if full or not t.hit then
            local desc = cell:AddText(Ext.Loca.GetTranslatedString(t.desc))
            desc:SetColor("Text", DIM)
            desc.TextWrapPos = 0
        end
    end

    local function newTable(parent, name, first)
        local tbl = parent:AddTable(name, 3)
        -- this SE build has each table flag as its own bool, there's no Flags property
        tbl.RowBg = true
        tbl.BordersInnerH = true
        tbl.PadOuterX = true
        tbl:SetColor("TableRowBg", PANEL)
        tbl:SetColor("TableRowBgAlt", hex("#1e1913"))
        tbl:SetColor("TableBorderLight", hex("#3a2f22"))
        tbl:AddColumn(first, "WidthFixed", 70)
        tbl:AddColumn("", "WidthFixed", 44)
        tbl:AddColumn("", "WidthStretch")
        return tbl
    end

    local function fillOverview()
        if overview then overview:Destroy() end
        overview = newTable(wornTab, "worn", "")
        for _, slot in ipairs(SW.Slots) do
            local row = overview:AddRow()
            row.MinHeight = 44
            row:AddCell():AddText(slot):SetColor("Text", GOLD)
            local iconCell, info = row:AddCell(), row:AddCell()
            local id = worn[slot]
            if id then
                trophyTip(iconCell:AddImage(SW.Trophies[id].icon, { 40, 40 }), id)
                describe(info, id, false)
            else
                local spare = false
                for _, other in ipairs(data.rack) do
                    if SW.Trophies[other] and SW.Trophies[other].slot == slot then spare = true end
                end
                info:AddText(spare and string.format("empty, pick one in the %s tab", slot) or "empty")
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
        local ids = {}
        for _, id in ipairs(data.rack) do
            if SW.Trophies[id] and SW.Trophies[id].slot == slot then ids[#ids + 1] = id end
        end
        table.sort(ids, function(a, b) return trophyName(a) < trophyName(b) end)
        local tab = tabs:AddTabItem(slot)
        if #ids == 0 then
            local none = tab:AddText(string.format("No %s trophies yet. The Bestiary tab shows which creatures have them.",
                slot:lower()))
            none:SetColor("Text", DIM)
            none.TextWrapPos = 0
        else
            local tbl = newTable(tab, slot, "")
            local boxes = {}
            for _, id in ipairs(ids) do
                local row = tbl:AddRow()
                row.MinHeight = 44
                local pick = row:AddCell()
                trophyTip(row:AddCell():AddImage(SW.Trophies[id].icon, { 40, 40 }), id)
                describe(row:AddCell(), id, true)
                if picking then
                    local box = pick:AddCheckbox("Wear##" .. id, worn[slot] == id)
                    boxes[id] = box
                    allBoxes[id] = box
                    box.OnChange = function(b)
                        note.Visible = false
                        if b.Checked then
                            if not worn[slot] and wornCount() >= data.cap then
                                b.Checked = false
                                uiSound("UI_HUD_Shared_Close")
                                note.Label = string.format("You're already wearing %d of %d. Untick one in another "
                                    .. "slot first (the Worn tab shows which).", data.cap, data.cap)
                                note.Visible = true
                                return
                            end
                            if worn[slot] and boxes[worn[slot]] then boxes[worn[slot]].Checked = false end
                            -- one boss trophy at a time (two with apex predator), at the limit a new one drops an old one
                            if SW.Trophies[id].boss then
                                local bosses = 0
                                for other, wornId in pairs(worn) do
                                    if other ~= slot and SW.Trophies[wornId].boss then bosses = bosses + 1 end
                                end
                                for other, wornId in pairs(worn) do
                                    if bosses >= data.bossCap and other ~= slot and SW.Trophies[wornId].boss then
                                        worn[other] = nil
                                        bosses = bosses - 1
                                        if allBoxes[wornId] then allBoxes[wornId].Checked = false end
                                    end
                                end
                            end
                            worn[slot] = id
                            uiSound("UI_HUD_Learn_Spell")
                        elseif worn[slot] == id then
                            worn[slot] = nil
                            uiSound("UI_HUD_ContextMenu_Select")
                        end
                        Ext.Net.PostMessageToServer("SW_Wear", Ext.Json.Stringify({ char = data.char, worn = worn }))
                        refresh()
                    end
                elseif worn[slot] == id then
                    pick:AddText("worn"):SetColor("Text", GOLD)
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

local function showToast(text, colour, ms)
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
    local mine = toastCount
    Ext.Timer.WaitFor(ms or 5000, function()
        if toastCount == mine then toast.Open = false end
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
    local msg = Ext.Json.Parse(payload)
    -- the server has settled it, so the popup has nothing left to answer
    if picker then
        pickMsg = nil
        picker.Open = false
    end
    if msg.id then
        showToast(string.format(AFTER[msg.result] or AFTER.rack, trophyName(msg.id)), nameColour(msg.id), 6000)
    else
        showToast(msg.nothing and "Nothing left to harvest." or "Nothing new to take from this body.", nil, 4000)
    end
end)

-- now = fresh kill, on straight away in a fight. the server checks it's still there
local function answerPick(id, wear, now)
    if not pickMsg then return end
    uiSound(id and "UI_HUD_ContextMenu_Select" or "UI_HUD_Shared_Close")
    Ext.Net.PostMessageToServer("SW_HarvestChoice", Ext.Json.Stringify({ char = pickMsg.char, corpse = pickMsg.corpse,
        id = id, wear = wear == true, now = now == true }))
    pickMsg = nil
    picker.Open = false
end

Ext.RegisterNetListener("SW_HarvestPick", function(_, payload)
    local msg = Ext.Json.Parse(payload)
    if not picker then
        picker = Ext.IMGUI.NewWindow("Harvest##pick")
        picker.Closeable = true
        styleWindow(picker)
        picker.OnClose = function() answerPick(nil) end
    end
    if pickBody then pickBody:Destroy() end
    pickBody = picker:AddGroup("pick")
    pickMsg = msg

    local title = pickBody:AddSeparatorText(msg.name ~= "" and msg.name or "Corpse")
    title:SetColor("Text", GOLD)
    local anyNew = false
    for _, offer in ipairs(msg.offers) do
        if not offer.owned then anyNew = true end
    end
    local intro = pickBody:AddText(anyNew and "Take one trophy:"
        or "Nothing new on this body, but Fresh Kill can put on one you have:")
    intro.TextWrapPos = 480
    if msg.freshKill and anyNew then
        local ready = pickBody:AddText("Fresh Kill is ready: one trophy from this body can go on right now, "
            .. "a new one or one you already have.")
        ready:SetColor("Text", DIM)
        ready.TextWrapPos = 480
    end
    for _, offer in ipairs(msg.offers) do
        local t = SW.Trophies[offer.id]
        local icon = pickBody:AddImage(t.icon, { 40, 40 })
        -- owned ones only light up when fresh kill can put them on
        local greyed = offer.owned and not (msg.freshKill and offer.fits)
        local tag = offer.worn and "  (wearing)" or offer.owned and "  (on your rack)" or ""
        local name = pickBody:AddText(trophyName(offer.id) .. tag)
        name.SameLine = true
        name:SetColor("Text", greyed and DIM or nameColour(offer.id))
        trophyTip(name, offer.id)
        if greyed then icon.Tint = { 0.5, 0.5, 0.5, 0.6 } end
        local slot = pickBody:AddText(t.boss and t.slot .. ", boss" or t.slot)
        slot.SameLine = true
        slot:SetColor("Text", greyed and DIM or GOLD)
        -- claws and jaws all open with the same natural weapon sentence, their own hit says more
        local effect = pickBody:AddText(Ext.Loca.GetTranslatedString(t.hit or t.desc))
        effect:SetColor("Text", greyed and DIM or GOLD_TEXT)
        -- a bit under the window width, a late scrollbar ate the end of 520-wide lines
        effect.TextWrapPos = 480
        -- say what each button does to what she's wearing, so the rack never has to be opened just for this
        if offer.fits and offer.replaces and not greyed then
            local swap = pickBody:AddText("Wearing it takes off " .. trophyName(offer.replaces) .. ".")
            swap:SetColor("Text", DIM)
        end
        if msg.freshKill and offer.fits then
            local now = pickBody:AddButton("Wear now (Fresh Kill)##n" .. offer.id)
            now.OnClick = function() answerPick(offer.id, true, true) end
        end
        if not offer.owned then
            local later = msg.fight and " after the fight" or ""
            -- the takes-off line sits above on its own, a long name pushed Keep on rack off the window
            if offer.fits and offer.replaces then
                local wear = pickBody:AddButton(string.format("Take and wear%s##w%s", later, offer.id))
                wear.OnClick = function() answerPick(offer.id, true) end
                local keep = pickBody:AddButton("Keep on rack##k" .. offer.id)
                keep.SameLine = true
                keep.OnClick = function() answerPick(offer.id, false) end
            elseif offer.fits then
                local wear = pickBody:AddButton(string.format("Take and wear%s##w%s", later, offer.id))
                wear.OnClick = function() answerPick(offer.id, true) end
            else
                local keep = pickBody:AddButton("Take##k" .. offer.id)
                keep.OnClick = function() answerPick(offer.id, false) end
                local why = pickBody:AddText("Goes on your rack, no room to wear it right now.")
                why.SameLine = true
                why:SetColor("Text", DIM)
            end
        end
        pickBody:AddSpacing()
    end
    pickBody:AddSeparator()
    local cancel = pickBody:AddButton("Cancel")
    cancel.OnClick = function() answerPick(nil) end

    -- middle of the screen, a bit high so it stays clear of the hotbar
    local view = Ext.IMGUI.GetViewportSize()
    -- fixed width, 0 height makes imgui fit the height to what's in it. it measures last frame's content, so fit again
    -- once the new rows have been drawn
    picker:SetSize({ 520, 0 })
    picker:SetPos({ view[1] / 2, view[2] * 0.42 }, nil, { 0.5, 0.5 })
    uiSound("UI_HUD_ContextMenu_Open")
    picker.Open = true
    -- twice, wrapped lines can take another frame to settle
    for _, ms in ipairs({ 100, 300 }) do
        Ext.Timer.WaitFor(ms, function()
            picker:SetSize({ 520, 0 })
            picker:SetPos({ view[1] / 2, view[2] * 0.42 }, nil, { 0.5, 0.5 })
        end)
    end
end)

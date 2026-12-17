local RANGER = "36be18ba-23db-4dff-bfa6-ae105ce43144"
local FRESH_MS = 180000 -- 3 minutes, 30 turns

-- creature stats name -> slot -> trophy id. one per slot (check_data.py fails the build otherwise).
-- boss trophies get their own table, the matriarch offers phase spider parts as well as her own
local offers, apexOffers = {}, {}
for id, t in pairs(SW.Trophies) do
    local list = t.boss and apexOffers or offers
    for _, name in ipairs(t.creatures) do
        list[name] = list[name] or {}
        list[name][t.slot] = id
    end
end

local function vars()
    PersistentVars = PersistentVars or {}
    local pv = PersistentVars
    pv.rack = pv.rack or {}
    pv.worn = pv.worn or {}
    pv.fresh = pv.fresh or {}
    pv.starters = pv.starters or {}
    pv.spare = pv.spare or {}
    -- quick change's old counter, fresh kill took its place
    pv.quickUsed = nil
    pv.freshUsed = pv.freshUsed or {}
    pv.afterFight = pv.afterFight or {}
    pv.heartLeft = pv.heartLeft or {}
    pv.warmHeart = pv.warmHeart or {}
    return pv
end

local function rackOf(guid)
    local pv = vars()
    pv.rack[guid] = pv.rack[guid] or {}
    return pv.rack[guid]
end

local function rangerLevel(guid)
    local ent = Ext.Entity.Get(guid)
    if not ent or not ent.Classes then return 0, false end
    for _, c in ipairs(ent.Classes.Classes) do
        if tostring(c.ClassUUID) == RANGER then
            return c.Level, tostring(c.SubClassUUID) == SW.Subclass
        end
    end
    return 0, false
end

local function wearCap(level)
    if level >= 11 then return 6 elseif level >= 9 then return 5 elseif level >= 7 then return 4
    elseif level >= 5 then return 3 end
    return 2
end

local function bossCap(guid)
    return Osi.HasPassive(guid, "SW_ApexPredator") == 1 and 2 or 1
end

-- what you wear changes freely outside a fight. in one, only fresh kill puts something on
local function rackMode(guid)
    return Osi.IsInCombat(guid) == 1 and "view" or "pick"
end

-- fresh kill (level 7, still under quick change's passive id): once per short rest, a harvest in a fight
-- can put a trophy from that body on straight away
local function freshKillReady(guid)
    return Osi.IsInCombat(guid) == 1 and Osi.HasPassive(guid, "SW_QuickChange") == 1 and not vars().freshUsed[guid]
end

-- what they'd wear with this trophy put on, or nil if the cap or the boss limit is in the way.
-- replace lets it push out whatever is in that slot now
local function withTrophy(guid, id, replace)
    local t = SW.Trophies[id]
    local worn = vars().worn[guid] or {}
    if worn[t.slot] == id then return worn end
    if worn[t.slot] and not replace then return nil end
    local new, count, bosses = {}, 0, 0
    for slot, other in pairs(worn) do
        if slot ~= t.slot then
            new[slot] = other
            count = count + 1
            if SW.Trophies[other].boss then bosses = bosses + 1 end
        end
    end
    if count >= wearCap(rangerLevel(guid)) or (t.boss and bosses >= bossCap(guid)) then return nil end
    new[t.slot] = id
    return new
end

-- the resource stays listed with no entries once the last heart comes off
local function heartRes(guid)
    local res = Ext.Entity.Get(guid).ActionResources.Resources[SW.HeartCharge]
    return res and res[1]
end

local function heartLeft(guid)
    local res = heartRes(guid)
    return res and res.Amount
end

local function tallyBonus(guid)
    local count = 0
    for _ in pairs(rackOf(guid)) do count = count + 1 end
    return count >= 30 and 3 or count >= 20 and 2 or count >= 10 and 1 or 0, count
end

-- walks the stats "using" chain, so DEN_Worg finds Worg and Bear_Cave finds Bear_Black.
-- a boss can match both: the matriarch is a Spider_Phase further up
local function creatureOf(guid)
    local ent = Ext.Entity.Get(guid)
    local name = ent and ent.Data and ent.Data.StatsId
    -- Dog_Ghost inherits from Dog but is undead, DisplacerBeast_Illusion and Cloaker_Phantasm are only copies.
    -- Qudenos in act 3 is a red dragon stat block in a dragonborn body, and that one talks
    if not name or name:find("Wildshape") or name:find("Ghost") or name:find("Illusion") or name:find("Phantasm")
        or name:find("Dragonborn") or name:find("^Companion_") or name:find("^Familiar_") then
        return nil
    end
    local creature, apex
    -- the raw stats have a few entries that inherit from themselves, so cap the walk
    local depth = 0
    while name and name ~= "" and not creature and depth < 20 do
        if apexOffers[name] and not apex then
            apex = name
            -- the colossa is an Alioramus further up, but only gives her own
            if SW.BossOnly[name] then break end
        end
        if offers[name] then creature = name end
        local stat = Ext.Stats.Get(name, nil, false)
        name = stat and stat.Using
        depth = depth + 1
    end
    return creature, apex
end

local function partyGuids()
    local list = {}
    for _, row in ipairs(Osi.DB_Players:Get(nil)) do list[#list + 1] = row[1]:sub(-36) end
    return list
end

local function spoil(corpse)
    vars().fresh[corpse] = nil
    -- temporary spawns can be gone by the time the timer fires
    if not Ext.Entity.Get(corpse) then return end
    for _, tag in pairs(SW.Tags) do Osi.ClearTag(corpse, tag) end
end

local function spoilLater(corpse)
    Ext.Timer.WaitFor(FRESH_MS, function()
        local f = vars().fresh[corpse]
        if f and not f.combat then spoil(corpse) end
    end)
end

local sendRack

-- makes the character's passives match what they wear. also handles first hunt and hunter's memory
-- picks, respecs and losing the subclass, so it's safe to call any time.
-- the boss limit is only forced here after a respec. a save that went over it some other way (the bulette and
-- displacer beast turning into bosses) keeps what it wears, SW_Wear just won't let it add another
local function sync(guid, respec)
    local pv = vars()
    local level, isSkinwalker = rangerLevel(guid)
    local worn = pv.worn[guid] or {}
    local want = {}
    if isSkinwalker then
        local rack = rackOf(guid)
        pv.starters[guid] = pv.starters[guid] or {}
        local cap, wornCount = wearCap(level), 0
        for _ in pairs(worn) do wornCount = wornCount + 1 end
        -- the level-up picker only greys what was picked at a level-up, a harvested trophy can't be
        -- marked as known from here. picking one you already have gives a spare pick in the rack window
        local spares = 0
        for id, t in pairs(SW.Trophies) do
            if not t.boss and not pv.starters[guid][id] and Osi.HasPassive(guid, "SW_Start_" .. id) == 1 then
                pv.starters[guid][id] = true
                if rack[id] then
                    spares = spares + 1
                else
                    rack[id] = true
                    -- straight into an empty slot if there's room under the cap
                    if not worn[t.slot] and wornCount < cap then
                        worn[t.slot] = id
                        wornCount = wornCount + 1
                    end
                end
            end
        end
        if spares > 0 then
            pv.spare[guid] = (pv.spare[guid] or 0) + spares
            Ext.Timer.WaitFor(500, function() sendRack(guid, rackMode(guid)) end)
        end
        -- a respec to a lower level can leave too many worn, or a second boss without apex predator
        local count, bosses, maxBosses = 0, 0, bossCap(guid)
        for _, slot in ipairs(SW.Slots) do
            local id = worn[slot]
            if id then
                count = count + 1
                local boss = SW.Trophies[id].boss
                if boss then bosses = bosses + 1 end
                if count > cap or (respec and boss and bosses > maxBosses) then
                    worn[slot] = nil
                    count = count - 1
                    if boss then bosses = bosses - 1 end
                end
            end
        end
        if bosses > maxBosses then
            print(string.format("[Skinwalker] %s wears %d boss trophies, limit %d. kept until they change it",
                guid, bosses, maxBosses))
        end
        pv.worn[guid] = worn
        for slot, id in pairs(worn) do
            want["SW_T_" .. id] = true
            if level >= 7 then want["SW_Know_" .. SW.Trophies[id].tag] = true end
            -- heart charges: 1, then one more at 7, 11 and 15
            if slot == "Heart" and SW.Trophies[id].charge then
                for n, need in ipairs({ 7, 11, 15 }) do
                    if level >= need then want["SW_HeartExtra_" .. n] = true end
                end
            end
        end
        local bonus = tallyBonus(guid)
        if bonus > 0 then want["SW_Tally_" .. bonus] = true end
    end

    local managed = {"SW_Tally_1", "SW_Tally_2", "SW_Tally_3", "SW_HeartExtra_1", "SW_HeartExtra_2", "SW_HeartExtra_3"}
    for id in pairs(SW.Trophies) do managed[#managed + 1] = "SW_T_" .. id end
    for _, tag in ipairs(SW.KnowTags) do managed[#managed + 1] = "SW_Know_" .. tag end
    local heartSwapped = false
    for _, passive in ipairs(managed) do
        local has = Osi.HasPassive(guid, passive) == 1
        if (want[passive] == true) ~= has then
            local trophy = SW.Trophies[passive:match("^SW_T_(.+)") or ""]
            if trophy and trophy.slot == "Heart" then
                -- with a heart on, the live count. with none (taken off earlier), what was left back then
                pv.heartLeft[guid] = heartLeft(guid) or pv.heartLeft[guid]
                heartSwapped = true
            end
            if want[passive] then Osi.AddPassive(guid, passive) else Osi.RemovePassive(guid, passive) end
        end
    end
    -- aura statuses (blindsight, web sense, pack alert), sorted out after the swaps so Bat Ears -> Echolocation
    -- doesn't strip the one they share
    local auras = {}
    for id, trophy in pairs(SW.Trophies) do
        if trophy.sight then auras[trophy.sight] = auras[trophy.sight] or want["SW_T_" .. id] == true end
    end
    for aura, on in pairs(auras) do
        local has = Osi.HasActiveStatus(guid, aura) == 1
        if on and not has then
            Osi.ApplyStatus(guid, aura, -1, 1, guid)
        elseif has and not on then
            Osi.RemoveStatus(guid, aura)
        end
    end
    -- a heart coming back on gets its charge boost again, which would refill what was spent. boosts land a
    -- moment later, so clamp after that. heartLeft is forgotten on any rest
    if heartSwapped then
        Ext.Timer.WaitFor(300, function()
            local left, res = pv.heartLeft[guid], heartRes(guid)
            if left and res and res.Amount > left then
                res.Amount = left
                Ext.Entity.Get(guid):Replicate("ActionResources")
            end
        end)
    end
end

-- PostMessageToClient only finds the character the player has selected right now, so a ranger
-- who isn't selected at a long rest never got the window. go through the player who owns her
local function postTo(guid, channel, payload)
    Ext.Net.PostMessageToUser(Ext.Entity.Get(guid).UserReservedFor.UserID, channel, payload)
end

function sendRack(guid, mode)
    local level = rangerLevel(guid)
    local list = {}
    for id in pairs(rackOf(guid)) do list[#list + 1] = id end
    table.sort(list)
    local bonus, count = tallyBonus(guid)
    postTo(guid, "SW_Rack", Ext.Json.Stringify({
        char = guid, mode = mode, cap = wearCap(level), rack = list,
        worn = vars().worn[guid] or {}, tally = bonus, count = count,
        spare = vars().spare[guid] or 0, bossCap = bossCap(guid),
    }))
end

local function toast(guid, text)
    postTo(guid, "SW_Toast", Ext.Json.Stringify({ text = text }))
end

-- still warm's free heart use is an extra charge on top of what she had. warmHeart keeps that count, so if
-- the charge is still there when it runs out it goes back
local function coolHeart(guid)
    local before = vars().warmHeart[guid]
    if not before then return end
    vars().warmHeart[guid] = nil
    local res = heartRes(guid)
    if res and res.Amount > before then
        res.Amount = res.Amount - 1
        Ext.Entity.Get(guid):Replicate("ActionResources")
    end
end

-- still warm belongs to the trophy, not the slot. call before sync, so a heart's charge is back first
local function coolSlot(guid, slot)
    local status = "SW_WARM_" .. slot:upper()
    if Osi.HasActiveStatus(guid, status) ~= 1 then return end
    if slot == "Heart" then coolHeart(guid) end
    Osi.RemoveStatus(guid, status)
end

local function stillWarm(guid, slot)
    if slot == "Heart" then
        -- hearts that never had a charge get nothing out of it
        local res = heartRes(guid)
        if not res then return end
        vars().warmHeart[guid] = res.Amount
        res.Amount = res.Amount + 1
        Ext.Entity.Get(guid):Replicate("ActionResources")
    end
    Osi.ApplyStatus(guid, "SW_WARM_" .. slot:upper(), 18, 1, guid)
end

local function wearNow(guid, id, wearing)
    local pv, slot = vars(), SW.Trophies[id].slot
    pv.worn[guid] = wearing
    pv.freshUsed[guid] = true
    if pv.afterFight[guid] then pv.afterFight[guid][slot] = nil end
    sync(guid)
    -- after sync's own heart clamp has gone through
    if Osi.HasPassive(guid, "SW_PerfectPredator") == 1 then
        Ext.Timer.WaitFor(600, function() stillWarm(guid, slot) end)
    end
end

-- empty slots and something on the rack that would fit one: say so, she had 3 empty for a whole session
local function nudge(guid)
    local level, isSkinwalker = rangerLevel(guid)
    if not isSkinwalker or Osi.IsInCombat(guid) == 1 then return end
    local worn, count = vars().worn[guid] or {}, 0
    for _ in pairs(worn) do count = count + 1 end
    local free = wearCap(level) - count
    if free < 1 then return end
    for id in pairs(rackOf(guid)) do
        local t = SW.Trophies[id]
        if t and not worn[t.slot] then
            toast(guid, string.format("You have %d empty trophy %s. Open Trophy Rack on your hotbar to fill %s.",
                free, free > 1 and "slots" or "slot", free > 1 and "them" or "it"))
            return
        end
    end
end

-- prone guard (DESIGN.md, balance guards): whoever gets up from a skinwalker's knockdown gets SW_PRONE_GUARD
-- from that ranger, and the knockdown statuses check it. it comes off at the ranger's next turn
local knockedBy, guarded = {}, {}
Ext.Osiris.RegisterListener("StatusApplied", 4, "after", function(target, status, causee)
    if SW.KnockStatuses[status] then knockedBy[target:sub(-36)] = causee:sub(-36) end
end)
Ext.Osiris.RegisterListener("StatusRemoved", 4, "after", function(target, status)
    local guid = target:sub(-36)
    if status == "SW_WARM_HEART" then
        coolHeart(guid)
    elseif status == "PRONE" and knockedBy[guid] then
        local ranger = knockedBy[guid]
        knockedBy[guid] = nil
        if Osi.IsDead(guid) == 1 then return end
        -- 2 turns as a fallback, the ranger's TurnStarted normally takes it off first
        Osi.ApplyStatus(guid, "SW_PRONE_GUARD", 12, 1, ranger)
        guarded[ranger] = guarded[ranger] or {}
        guarded[ranger][guid] = true
    end
end)
Ext.Osiris.RegisterListener("TurnStarted", 1, "after", function(object)
    local ranger = object:sub(-36)
    for guid in pairs(guarded[ranger] or {}) do Osi.RemoveStatus(guid, "SW_PRONE_GUARD") end
    guarded[ranger] = nil
    -- knockdowns that never turned into a prone (immune, saved by the guard) shouldn't linger
    for guid, by in pairs(knockedBy) do
        if by == ranger and Osi.HasActiveStatus(guid, "PRONE") ~= 1 then knockedBy[guid] = nil end
    end
end)

-- paranoia's advantage against stun, paralysis and fear. its tags only count where a save asks for them (no stun
-- does, hold person doesn't), so a failed save gets the second roll here. AfterExecuteFunctor comes while the
-- status is still queued: taking it off then means it never lands and concentration isn't broken
local PARANOIA_GROUPS = { SG_Stunned = true, SG_Paralyzed = true, SG_Frightened = true }
local scaryStatus = {}

local function isScary(status)
    if scaryStatus[status] == nil then
        scaryStatus[status] = false
        local stat = Ext.Stats.Get(status)
        for _, group in ipairs(stat and stat.StatusGroups or {}) do
            if PARANOIA_GROUPS[group] then scaryStatus[status] = true end
        end
    end
    return scaryStatus[status]
end

Ext.Events.AfterExecuteFunctor:Subscribe(function(e)
    local params = e.Params
    if params.Type ~= "AttackTarget" or not params.Target then return end
    local statuses = {}
    for _, functor in ipairs(e.Functor.FunctorList) do
        if functor.TypeId == "ApplyStatus" and isScary(functor.StatusId) then statuses[#statuses + 1] = functor.StatusId end
    end
    local uuid = params.Target.Uuid
    if #statuses == 0 or not uuid or Osi.HasPassive(uuid.EntityUuid, "SW_T_Paranoia") ~= 1 then return end
    local save
    for _, hit in ipairs({ e.Hit.Hit, params.Hit }) do
        for _, roll in ipairs(hit.ConditionRolls) do
            if tostring(roll.RollType):find("SavingThrow") and roll.Roll.Result.Total < roll.Difficulty then save = roll end
        end
    end
    -- advantage means the tags already did it. with disadvantage it should come out as a straight roll, but the
    -- other die isn't kept anywhere, so that one stays as rolled
    if not save or save.Roll.Roll.Advantage or save.Roll.Roll.Disadvantage then return end
    local result = save.Roll.Result
    if Ext.Math.Random(1, 20) + result.Total - result.NaturalRoll < save.Difficulty then return end
    local guid = uuid.EntityUuid
    for _, status in ipairs(statuses) do
        -- already on from before this save, not ours to take off
        if Osi.HasActiveStatus(guid, status) ~= 1 then Osi.RemoveStatus(guid, status) end
    end
    Osi.ApplyStatus(guid, "SW_PARANOIA_SAVED", 0, 1, guid)
end)

-- deaths that leave nothing to skin: blown apart, dust, ash, fell in a chasm, summons running out
local NO_BODY = { Explode = true, Disintegrate = true, Incinerate = true, Chasm = true, Lifetime = true }

local function hasBody(corpse)
    local ent = Ext.Entity.Get(corpse)
    if not ent or Osi.IsOnStage(corpse) ~= 1 or Osi.IsInvisible(corpse) == 1 then return false end
    if ent.Death and NO_BODY[tostring(ent.Death.DeathType)] then return false end
    return Osi.HasActiveStatus(corpse, "PETRIFIED") ~= 1
end

Ext.Osiris.RegisterListener("Died", 1, "after", function(character)
    local corpse = character:sub(-36)
    if Osi.IsPartyMember(corpse, 1) == 1 or Osi.IsSummon(corpse) == 1 or not hasBody(corpse) then return end
    local creature, apex = creatureOf(corpse)
    if not creature and not apex then return end
    Osi.SetTag(corpse, SW.Tags.Harvestable)
    -- the dead are already out of the fight by now, so go by a party member fighting nearby
    local combat = Osi.CombatGetGuidFor(corpse)
    for _, guid in ipairs(partyGuids()) do
        if not combat and Osi.IsInCombat(guid) == 1 and Osi.GetDistanceTo(guid, corpse) < 30 then
            combat = Osi.CombatGetGuidFor(guid)
        end
    end
    vars().fresh[corpse] = { creature = creature, apex = apex, combat = combat }
    if not combat then spoilLater(corpse) end
end)

-- the fight's corpses stay fresh until it ends, then get the usual 3 minutes
Ext.Osiris.RegisterListener("CombatEnded", 1, "after", function(combat)
    for corpse, f in pairs(vars().fresh) do
        if f.combat == combat then
            f.combat = nil
            spoilLater(corpse)
        end
    end
end)

local INSECT_BLOOD = { Spider_Giant = true, Spider_Phase = true, Spider_Phase_Queen = true, Spider_Sword = true,
    Ettercap = true, HookHorror = true, HookHorror_boss = true, Bulette = true }

-- vanilla's lootable "Viscera", same meshes the game swaps an exploded corpse to
local VISCERA = {
    small = "657be618-be77-4d1a-b47e-97f01c2446f8",
    medium = "aa4f61e6-1267-43b1-a428-555317b0b188",
    large = "7f1f7ed7-04ed-4f86-b620-edadc10e1302",
}

-- a harvested body bursts into a pile of viscera that holds its loot. the entity stays (off stage)
-- in case a quest or speak with dead wants it
local function goop(corpse, fresh)
    local x, y, z = Osi.GetPosition(corpse)
    local ent = Ext.Entity.Get(corpse)
    -- the game gives an exploded wolf (size 1) the medium pile
    local size = ent.ObjectSize and ent.ObjectSize.Size or 1
    local pile = Osi.CreateAt(size == 0 and VISCERA.small or size >= 3 and VISCERA.large or VISCERA.medium,
        x, y, z, 0, 0, "")
    local inv = ent.InventoryOwner and ent.InventoryOwner.PrimaryInventory
    local items = {}
    if inv and inv.InventoryContainer then
        for _, slot in pairs(inv.InventoryContainer.Items) do items[#items + 1] = slot.Item.Uuid.EntityUuid end
    end
    -- a pile made this same tick doesn't take items yet, and -1 for "the whole stack" moves nothing
    Ext.Timer.WaitFor(300, function()
        for _, item in ipairs(items) do Osi.ToInventory(item, pile, Osi.GetStackAmount(item), 0, 0) end
    end)
    -- there's no green blood surface (green spiders leave poison, which hurts), vanilla's green bleeders
    -- use the normal blood one too
    local green = INSECT_BLOOD[fresh.creature] or INSECT_BLOOD[fresh.apex]
    Osi.PlayEffectAtPosition(green and "VFX_Combat_Death_Explode_Blood_Green_Medium_01"
        or "VFX_Combat_Death_Explode_Blood_Red_Medium_01", x, y, z, 1)
    -- on the pile, the corpse goes off stage right after and would cut it short
    Osi.PlaySound(pile, "CrSpell_Impact_RipAndShred")
    Osi.CreateSurfaceAtPosition(x, y, z, "SurfaceBlood", 1.2, -1)
    Osi.SetOnStage(corpse, 0)
end

-- harvest is one spell, the trophy gets picked in a popup on the caster's client. the bonus action is
-- paid on the cast, cancelling or a body with nothing new gives it back
local harvestTarget, pending = {}, {}

local function refund(hunter)
    Osi.ApplyStatus(hunter, "SW_REFUND", 0, 1, hunter)
end

-- the target only comes with UsingSpellOnTarget, but the cost is only paid by CastedSpell
Ext.Osiris.RegisterListener("UsingSpellOnTarget", 6, "after", function(caster, target, spell)
    if spell == "Target_SW_Harvest" then harvestTarget[caster:sub(-36)] = target:sub(-36) end
end)

-- tressym glide: any spell that lands you 3m or more lower than where you cast it sets up a dive.
-- the jump can still be in the air at CastedSpell, so wait for the height to stop changing
local diveFrom = {}
Ext.Osiris.RegisterListener("UsingSpell", 5, "after", function(caster)
    local guid = caster:sub(-36)
    if Osi.HasPassive(guid, "SW_T_TressymLanding") == 1 then
        local _, height = Osi.GetPosition(guid)
        diveFrom[guid] = height
    end
end)

local function waitForLanding(guid, startHeight, lastHeight, polls)
    Ext.Timer.WaitFor(250, function()
        local _, height = Osi.GetPosition(guid)
        if polls < 12 and (polls < 2 or math.abs(height - lastHeight) > 0.05) then
            return waitForLanding(guid, startHeight, height, polls + 1)
        end
        if startHeight - height >= 3 then Osi.ApplyStatus(guid, "SW_GLIDE_DIVE", 6, 1, guid) end
    end)
end

Ext.Osiris.RegisterListener("CastedSpell", 5, "after", function(caster, spell)
    local hunter = caster:sub(-36)
    if diveFrom[hunter] then
        local _, height = Osi.GetPosition(hunter)
        waitForLanding(hunter, diveFrom[hunter], height, 0)
        diveFrom[hunter] = nil
    end
    -- a heart spell ate the free charge, so still warm's heart part is done. a later Become the Beast refill
    -- would otherwise look like it was never spent
    local before = vars().warmHeart[hunter]
    if before and (heartLeft(hunter) or 0) <= before then
        vars().warmHeart[hunter] = nil
        Osi.RemoveStatus(hunter, "SW_WARM_HEART")
    end
    if spell == "Shout_SW_TrophyRack" then
        sendRack(hunter, rackMode(hunter))
        return
    end
    -- from the spell itself the disguise came off straight away, the cast counts as an attack for RemoveEvents
    if spell == "Shout_SW_Disguise" then
        Osi.ApplyStatus(hunter, "SW_DISGUISED", 60, 1, hunter)
        return
    end
    if spell == "Shout_SW_ShadowyRetreat" then
        Osi.ApplyStatus(hunter, "SW_SHADOWY_RETREAT", 60, 1, hunter)
        return
    end
    -- SpellProperties on a jump never run (no target), so the dive bonus goes on here
    if spell == "Projectile_SW_Dive" then
        Osi.ApplyStatus(hunter, "SW_DIVE", 6, 1, hunter)
        return
    end
    if spell ~= "Target_SW_Harvest" then return end
    local corpse = harvestTarget[hunter]
    harvestTarget[hunter] = nil
    -- a popup still open from an earlier cast counts as cancelled
    if pending[hunter] then refund(hunter) end
    pending[hunter] = nil

    local fresh = corpse and vars().fresh[corpse]
    if not fresh or not hasBody(corpse) then
        if corpse and Ext.Entity.Get(corpse) then spoil(corpse) end
        refund(hunter)
        postTo(hunter, "SW_Harvested", Ext.Json.Stringify({ nothing = "left" }))
        return
    end
    -- looked up again, a corpse saved before a trophy moved to the boss table still has the old split
    fresh.creature, fresh.apex = creatureOf(corpse)
    local rack, list, anyNew = rackOf(hunter), {}, false
    for _, slot in ipairs(SW.Slots) do
        local id = fresh.creature and offers[fresh.creature][slot]
        if id then
            list[#list + 1] = { id = id, owned = rack[id] == true }
            if not rack[id] then anyNew = true end
        end
    end
    if fresh.apex then
        for _, slot in ipairs(SW.Slots) do
            local id = apexOffers[fresh.apex][slot]
            if id then
                list[#list + 1] = { id = id, owned = rack[id] == true }
                if not rack[id] then anyNew = true end
            end
        end
    end
    -- the popup says per trophy whether it goes straight on, replaces something or only goes on the rack.
    -- with fresh kill up, the owned ones can be put on as well
    local freshKill = freshKillReady(hunter)
    local worn, canWear = vars().worn[hunter] or {}, false
    for _, offer in ipairs(list) do
        local slot = SW.Trophies[offer.id].slot
        if worn[slot] == offer.id then
            offer.worn = true
        elseif not offer.owned or freshKill then
            offer.replaces = worn[slot]
            offer.fits = withTrophy(hunter, offer.id, true) ~= nil
            if offer.owned and offer.fits then canWear = true end
        end
    end
    if not anyNew and not canWear then
        refund(hunter)
        postTo(hunter, "SW_Harvested", "{}")
        return
    end
    pending[hunter] = { corpse = corpse, list = list }
    local name = Ext.Loca.GetTranslatedString(Osi.GetDisplayName(corpse))
    postTo(hunter, "SW_HarvestPick", Ext.Json.Stringify({ char = hunter, corpse = corpse, name = name, offers = list,
        fight = Osi.IsInCombat(hunter) == 1, freshKill = freshKill }))
end)

Ext.RegisterNetListener("SW_HarvestChoice", function(_, payload)
    local msg = Ext.Json.Parse(payload)
    local hunter = msg.char
    local p = pending[hunter]
    if not p or p.corpse ~= msg.corpse then return end
    pending[hunter] = nil
    local offer
    for _, o in ipairs(p.list) do
        if o.id == msg.id then offer = o end
    end
    -- someone else may have used the body up while the popup was open
    if not offer or not vars().fresh[p.corpse] or not hasBody(p.corpse) then
        refund(hunter)
        return
    end
    local now = msg.now and freshKillReady(hunter)
    -- fresh kill on one she already has: it goes on and the harvest is spent, the body stays for a new part later
    if offer.owned then
        local wearing = now and rackOf(hunter)[offer.id] and withTrophy(hunter, offer.id, true)
        if not wearing or (vars().worn[hunter] or {})[SW.Trophies[offer.id].slot] == offer.id then
            refund(hunter)
            return
        end
        wearNow(hunter, offer.id, wearing)
        postTo(hunter, "SW_Harvested", Ext.Json.Stringify({ id = offer.id, result = "fresh" }))
        return
    end
    if rackOf(hunter)[offer.id] then
        refund(hunter)
        return
    end
    local fresh = vars().fresh[p.corpse]
    spoil(p.corpse)
    goop(p.corpse, fresh)
    rackOf(hunter)[offer.id] = true
    -- wear it if asked, and an empty slot under the cap fills itself. in a fight it waits for the fight to end,
    -- unless fresh kill puts it on now
    local pv, slot = vars(), SW.Trophies[offer.id].slot
    local wearing = withTrophy(hunter, offer.id, msg.wear or now)
    local result = "rack"
    if wearing and now then
        wearNow(hunter, offer.id, wearing)
        postTo(hunter, "SW_Harvested", Ext.Json.Stringify({ id = offer.id, result = "worn" }))
        return
    elseif wearing and Osi.IsInCombat(hunter) == 1 then
        pv.afterFight[hunter] = pv.afterFight[hunter] or {}
        pv.afterFight[hunter][slot] = offer.id
        result = "later"
    elseif wearing then
        pv.worn[hunter] = wearing
        result = "worn"
    end
    postTo(hunter, "SW_Harvested", Ext.Json.Stringify({ id = offer.id, result = result }))
    sync(hunter)
end)

Ext.Osiris.RegisterListener("LeftCombat", 2, "after", function(object)
    local guid = object:sub(-36)
    local pv = vars()
    local queued = pv.afterFight[guid]
    if queued then
        pv.afterFight[guid] = nil
        local names = {}
        for slot, id in pairs(queued) do
            local wearing = withTrophy(guid, id, true)
            if wearing then
                if (pv.worn[guid] or {})[slot] ~= id then coolSlot(guid, slot) end
                pv.worn[guid] = wearing
                names[#names + 1] = Ext.Loca.GetTranslatedString(SW.Trophies[id].name)
            end
        end
        sync(guid)
        if #names > 0 then
            toast(guid, "Now wearing " .. table.concat(names, ", ") .. ".")
            return
        end
    end
    -- a moment later, so the reminder doesn't land in the middle of the end-of-fight noise
    Ext.Timer.WaitFor(1500, function() nudge(guid) end)
end)

Ext.Osiris.RegisterListener("LongRestFinished", 0, "after", function()
    vars().freshUsed = {}
    vars().heartLeft = {}
    vars().warmHeart = {}
end)

-- the rest refilled the charges, so a still warm heart has nothing to take back
Ext.Osiris.RegisterListener("ShortRested", 1, "after", function(character)
    local guid = character:sub(-36)
    vars().freshUsed[guid] = nil
    vars().heartLeft[guid] = nil
    vars().warmHeart[guid] = nil
end)

Ext.Osiris.RegisterListener("TurnStarted", 1, "after", function(character)
    if Osi.HasActiveStatus(character, "SW_RIDER_USED") == 1 then
        Osi.RemoveStatus(character, "SW_RIDER_USED")
    end
    -- early riser crows: SW_WAKE_UP strips the sleep statuses, it does nothing to anyone awake
    if Osi.HasPassive(character, "SW_T_EarlyRiser") == 1 then
        local ranger = character:sub(-36)
        for _, ally in ipairs(partyGuids()) do
            if ally ~= ranger and Osi.GetDistanceTo(character, ally) <= 3 then
                Osi.ApplyStatus(ally, "SW_WAKE_UP", 0, 1, character)
            end
        end
    end
end)

-- an open rack window was opened for picking, a fight changes what's allowed
Ext.Osiris.RegisterListener("EnteredCombat", 2, "after", function(object)
    local guid = object:sub(-36)
    if Osi.IsPartyMember(guid, 1) == 1 and select(2, rangerLevel(guid)) then
        postTo(guid, "SW_Close", "")
    end
end)

Ext.RegisterNetListener("SW_Wear", function(_, payload)
    local msg = Ext.Json.Parse(payload)
    local guid = msg.char
    local pv = vars()
    if rackMode(guid) == "view" then return end
    local rack, old = rackOf(guid), pv.worn[guid] or {}
    local worn, count, bosses, oldBosses = {}, 0, 0, 0
    for _, id in pairs(old) do
        if SW.Trophies[id].boss then oldBosses = oldBosses + 1 end
    end
    for slot, id in pairs(msg.worn or {}) do
        local t = SW.Trophies[id]
        if t and t.slot == slot and rack[id] then
            worn[slot] = id
            count = count + 1
            if t.boss then bosses = bosses + 1 end
        end
    end
    -- a save already over the boss limit can still change its other slots, just not add to it
    if count > wearCap(rangerLevel(guid)) or bosses > math.max(bossCap(guid), oldBosses) then
        sendRack(guid, "pick")
        return
    end
    for _, slot in ipairs(SW.Slots) do
        if old[slot] ~= worn[slot] then coolSlot(guid, slot) end
    end
    pv.worn[guid] = worn
    sync(guid)
end)

-- a first hunt pick that was already on the rack. another common one, or any non-boss once those are all owned
Ext.RegisterNetListener("SW_SparePick", function(_, payload)
    local msg = Ext.Json.Parse(payload)
    local guid, t = msg.char, SW.Trophies[msg.id]
    local pv = vars()
    local level, isSkinwalker = rangerLevel(guid)
    if not isSkinwalker or (pv.spare[guid] or 0) < 1 or not t or t.boss or rackOf(guid)[msg.id] then
        return
    end
    if not t.starter then
        for id, other in pairs(SW.Trophies) do
            if other.starter and not rackOf(guid)[id] then return end
        end
    end
    pv.spare[guid] = pv.spare[guid] - 1
    if pv.spare[guid] == 0 then pv.spare[guid] = nil end
    rackOf(guid)[msg.id] = true
    local worn = pv.worn[guid] or {}
    local wornCount = 0
    for _ in pairs(worn) do wornCount = wornCount + 1 end
    if not worn[t.slot] and wornCount < wearCap(level) then
        worn[t.slot] = msg.id
        pv.worn[guid] = worn
    end
    sync(guid)
    sendRack(guid, rackMode(guid))
end)

local function syncParty()
    for _, guid in ipairs(partyGuids()) do sync(guid) end
end

-- the level's passives (trophy picks) aren't on yet when LeveledUp fires. a respec straight to 15
-- puts on 14 picks at once, so look again a bit later in case some came in late
local function syncSoon(character, respec)
    local guid = character:sub(-36)
    Ext.Timer.WaitFor(1000, function() sync(guid, respec) end)
    Ext.Timer.WaitFor(4000, function()
        sync(guid, respec)
        -- levels 5 to 11 each open a new slot
        nudge(guid)
    end)
end
Ext.Osiris.RegisterListener("LeveledUp", 1, "after", function(character) syncSoon(character) end)
Ext.Osiris.RegisterListener("RespecCompleted", 1, "after", function(character) syncSoon(character, true) end)

-- become the beast moved from level 12 to 11. anyone who was exactly 11 when it moved never gets the
-- 12 row, so hand it over on load. only on load: on a level-up the row's own passive can land late
local function catchUp(guid)
    local level, isSkinwalker = rangerLevel(guid)
    if not isSkinwalker then return end
    -- the heart features came out after some skinwalkers were already 15, the charges themselves come from sync
    local late = { SW_StrongHeart = 7, SW_StrongerHeart = 11, SW_MightyHeart = 15, SW_FeralFlurry = 11,
        SW_FeralFlurry_2 = 11 }
    for passive, need in pairs(late) do
        if level >= need and Osi.HasPassive(guid, passive) == 0 then Osi.AddPassive(guid, passive) end
    end
    if level < 11 then return end
    if Osi.HasPassive(guid, "SW_BecomeTheBeast") == 0 then
        Osi.AddPassive(guid, "SW_BecomeTheBeast")
        print("[Skinwalker] gave Become the Beast to " .. guid)
    end
    if Osi.HasSpell(guid, "Shout_SW_BecomeTheBeast") == 0 then
        Osi.AddSpell(guid, "Shout_SW_BecomeTheBeast", 0, 1)
        print("[Skinwalker] gave the Become the Beast spell to " .. guid)
    end
end

Ext.Osiris.RegisterListener("LevelGameplayStarted", 2, "after", function()
    syncParty()
    for _, guid in ipairs(partyGuids()) do catchUp(guid) end
    -- timers don't survive a reload. corpses from a fight still running wait for CombatEnded
    local fighting = false
    for _, guid in ipairs(partyGuids()) do
        if Osi.IsInCombat(guid) == 1 then fighting = true end
    end
    for corpse, f in pairs(vars().fresh) do
        if not fighting then f.combat = nil end
        if not f.combat then spoilLater(corpse) end
    end
    -- passives added this early don't all stick (the heart extras went missing on every load), and the client UI
    -- isn't up yet either. go again a few seconds in
    Ext.Timer.WaitFor(5000, function()
        syncParty()
        for _, guid in ipairs(partyGuids()) do nudge(guid) end
    end)
end)

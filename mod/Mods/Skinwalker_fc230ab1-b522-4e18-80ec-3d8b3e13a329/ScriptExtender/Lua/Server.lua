local RANGER = "36be18ba-23db-4dff-bfa6-ae105ce43144"
local FRESH_MS = 180000 -- 3 minutes, 30 turns

-- creature stats name -> slot -> trophy id. one per slot (check_data.py fails the build otherwise).
-- boss trophies get their own table, the matriarch offers phase spider parts as well as her own
local offers, apexOffers = {}, {}
for trophyId, trophy in pairs(SW.Trophies) do
    local offerTable = trophy.boss and apexOffers or offers
    for _, creature in ipairs(trophy.creatures) do
        offerTable[creature] = offerTable[creature] or {}
        offerTable[creature][trophy.slot] = trophyId
    end
end

local function vars()
    PersistentVars = PersistentVars or {}
    local stored = PersistentVars
    stored.rack = stored.rack or {}
    stored.worn = stored.worn or {}
    stored.fresh = stored.fresh or {}
    stored.starters = stored.starters or {}
    stored.spare = stored.spare or {}
    -- quick change's old counter, fresh kill took its place
    stored.quickUsed = nil
    stored.freshUsed = stored.freshUsed or {}
    stored.afterFight = stored.afterFight or {}
    stored.heartLeft = stored.heartLeft or {}
    stored.warmHeart = stored.warmHeart or {}
    return stored
end

local function rackOf(charGuid)
    local stored = vars()
    stored.rack[charGuid] = stored.rack[charGuid] or {}
    return stored.rack[charGuid]
end

local function rangerLevel(charGuid)
    local entity = Ext.Entity.Get(charGuid)
    if not entity or not entity.Classes then return 0, false end
    for _, classInfo in ipairs(entity.Classes.Classes) do
        if tostring(classInfo.ClassUUID) == RANGER then
            return classInfo.Level, tostring(classInfo.SubClassUUID) == SW.Subclass
        end
    end
    return 0, false
end

local function wearCap(level)
    if level >= 11 then return 6 elseif level >= 9 then return 5 elseif level >= 7 then return 4
    elseif level >= 5 then return 3 end
    return 2
end

local function bossCap(charGuid)
    return Osi.HasPassive(charGuid, "SW_ApexPredator") == 1 and 2 or 1
end

-- what you wear changes freely outside a fight. in one, only fresh kill puts something on
local function rackMode(charGuid)
    return Osi.IsInCombat(charGuid) == 1 and "view" or "pick"
end

-- fresh kill (level 7, still under quick change's passive id): once per short rest, a harvest in a fight
-- can put a trophy from that body on straight away
local function freshKillReady(charGuid)
    return Osi.IsInCombat(charGuid) == 1 and Osi.HasPassive(charGuid, "SW_QuickChange") == 1 and not vars().freshUsed[charGuid]
end

-- what they'd wear with this trophy put on, or nil if the cap or the boss limit is in the way.
-- replace lets it push out whatever is in that slot now
local function withTrophy(charGuid, trophyId, replace)
    local trophy = SW.Trophies[trophyId]
    local worn = vars().worn[charGuid] or {}
    if worn[trophy.slot] == trophyId then return worn end
    if worn[trophy.slot] and not replace then return nil end
    local newWorn, count, bosses = {}, 0, 0
    for slot, otherId in pairs(worn) do
        if slot ~= trophy.slot then
            newWorn[slot] = otherId
            count = count + 1
            if SW.Trophies[otherId].boss then bosses = bosses + 1 end
        end
    end
    if count >= wearCap(rangerLevel(charGuid)) or (trophy.boss and bosses >= bossCap(charGuid)) then return nil end
    newWorn[trophy.slot] = trophyId
    return newWorn
end

-- the resource stays listed with no entries once the last heart comes off
local function heartResource(charGuid)
    local resources = Ext.Entity.Get(charGuid).ActionResources.Resources[SW.HeartCharge]
    return resources and resources[1]
end

local function heartLeft(charGuid)
    local resource = heartResource(charGuid)
    return resource and resource.Amount
end

local function tallyBonus(charGuid)
    local count = 0
    for _ in pairs(rackOf(charGuid)) do count = count + 1 end
    return count >= 30 and 3 or count >= 20 and 2 or count >= 10 and 1 or 0, count
end

-- walks the stats "using" chain, so DEN_Worg finds Worg and Bear_Cave finds Bear_Black.
-- a boss can match both: the matriarch is a Spider_Phase further up
local function creatureOf(bodyGuid)
    local entity = Ext.Entity.Get(bodyGuid)
    local statName = entity and entity.Data and entity.Data.StatsId
    -- Dog_Ghost inherits from Dog but is undead, DisplacerBeast_Illusion and Cloaker_Phantasm are only copies.
    -- Qudenos in act 3 is a red dragon stat block in a dragonborn body, and that one talks
    if not statName or statName:find("Wildshape") or statName:find("Ghost") or statName:find("Illusion")
        or statName:find("Phantasm") or statName:find("Dragonborn") or statName:find("^Companion_")
        or statName:find("^Familiar_") then
        return nil
    end
    local creature, apex
    -- the raw stats have a few entries that inherit from themselves, so cap the walk
    local depth = 0
    while statName and statName ~= "" and not creature and depth < 20 do
        if apexOffers[statName] and not apex then
            apex = statName
            -- the colossa is an Alioramus further up, but only gives her own
            if SW.BossOnly[statName] then break end
        end
        if offers[statName] then creature = statName end
        local statEntry = Ext.Stats.Get(statName, nil, false)
        statName = statEntry and statEntry.Using
        depth = depth + 1
    end
    return creature, apex
end

local function partyGuids()
    local members = {}
    for _, row in ipairs(Osi.DB_Players:Get(nil)) do members[#members + 1] = row[1]:sub(-36) end
    return members
end

local function spoilBody(bodyGuid)
    vars().fresh[bodyGuid] = nil
    -- temporary spawns can be gone by the time the timer fires
    if not Ext.Entity.Get(bodyGuid) then return end
    for _, tagId in pairs(SW.Tags) do Osi.ClearTag(bodyGuid, tagId) end
end

local function spoilLater(bodyGuid)
    Ext.Timer.WaitFor(FRESH_MS, function()
        local fresh = vars().fresh[bodyGuid]
        if fresh and not fresh.combat then spoilBody(bodyGuid) end
    end)
end

local sendRack

-- makes the character's passives match what they wear. also handles first hunt and hunter's memory
-- picks, respecs and losing the subclass, so it's safe to call any time.
-- the boss limit is only forced here after a respec. a save that went over it some other way (the bulette and
-- displacer beast turning into bosses) keeps what it wears, SW_Wear just won't let it add another
local function syncTrophies(charGuid, respec)
    local stored = vars()
    local level, isSkinwalker = rangerLevel(charGuid)
    local worn = stored.worn[charGuid] or {}
    local wanted = {}
    if isSkinwalker then
        local rack = rackOf(charGuid)
        stored.starters[charGuid] = stored.starters[charGuid] or {}
        local maxWorn, wornCount = wearCap(level), 0
        for _ in pairs(worn) do wornCount = wornCount + 1 end
        -- the level-up picker only greys what was picked at a level-up, a harvested trophy can't be
        -- marked as known from here. picking one you already have gives a spare pick in the rack window
        local spares = 0
        for trophyId, trophy in pairs(SW.Trophies) do
            if not trophy.boss and not stored.starters[charGuid][trophyId]
                and Osi.HasPassive(charGuid, "SW_Start_" .. trophyId) == 1 then
                stored.starters[charGuid][trophyId] = true
                if rack[trophyId] then
                    spares = spares + 1
                else
                    rack[trophyId] = true
                    -- straight into an empty slot if there's room under the cap
                    if not worn[trophy.slot] and wornCount < maxWorn then
                        worn[trophy.slot] = trophyId
                        wornCount = wornCount + 1
                    end
                end
            end
        end
        if spares > 0 then
            stored.spare[charGuid] = (stored.spare[charGuid] or 0) + spares
            Ext.Timer.WaitFor(500, function() sendRack(charGuid, rackMode(charGuid)) end)
        end
        -- a respec to a lower level can leave too many worn, or a second boss without apex predator
        local count, bosses, maxBosses = 0, 0, bossCap(charGuid)
        for _, slot in ipairs(SW.Slots) do
            local trophyId = worn[slot]
            if trophyId then
                count = count + 1
                local isBoss = SW.Trophies[trophyId].boss
                if isBoss then bosses = bosses + 1 end
                if count > maxWorn or (respec and isBoss and bosses > maxBosses) then
                    worn[slot] = nil
                    count = count - 1
                    if isBoss then bosses = bosses - 1 end
                end
            end
        end
        if bosses > maxBosses then
            print(string.format("[Skinwalker] %s wears %d boss trophies, limit %d. kept until they change it",
                charGuid, bosses, maxBosses))
        end
        stored.worn[charGuid] = worn
        for slot, trophyId in pairs(worn) do
            wanted["SW_T_" .. trophyId] = true
            if level >= 7 then wanted["SW_Know_" .. SW.Trophies[trophyId].tag] = true end
            -- heart charges: 1, then one more at 7, 11 and 15
            if slot == "Heart" and SW.Trophies[trophyId].charge then
                for extra, minLevel in ipairs({ 7, 11, 15 }) do
                    if level >= minLevel then wanted["SW_HeartExtra_" .. extra] = true end
                end
            end
        end
        local bonus = tallyBonus(charGuid)
        if bonus > 0 then wanted["SW_Tally_" .. bonus] = true end
    end

    local managed = {"SW_Tally_1", "SW_Tally_2", "SW_Tally_3", "SW_HeartExtra_1", "SW_HeartExtra_2", "SW_HeartExtra_3"}
    for trophyId in pairs(SW.Trophies) do managed[#managed + 1] = "SW_T_" .. trophyId end
    for _, knowTag in ipairs(SW.KnowTags) do managed[#managed + 1] = "SW_Know_" .. knowTag end
    local heartSwapped = false
    for _, passive in ipairs(managed) do
        local hasPassive = Osi.HasPassive(charGuid, passive) == 1
        if (wanted[passive] == true) ~= hasPassive then
            local trophy = SW.Trophies[passive:match("^SW_T_(.+)") or ""]
            if trophy and trophy.slot == "Heart" then
                -- with a heart on, the live count. with none (taken off earlier), what was left back then
                stored.heartLeft[charGuid] = heartLeft(charGuid) or stored.heartLeft[charGuid]
                heartSwapped = true
            end
            if wanted[passive] then Osi.AddPassive(charGuid, passive) else Osi.RemovePassive(charGuid, passive) end
        end
    end
    -- aura statuses (blindsight, web sense, pack alert), sorted out after the swaps so Bat Ears -> Echolocation
    -- doesn't strip the one they share
    local auras = {}
    for trophyId, trophy in pairs(SW.Trophies) do
        if trophy.sight then auras[trophy.sight] = auras[trophy.sight] or wanted["SW_T_" .. trophyId] == true end
    end
    for aura, shouldHave in pairs(auras) do
        local hasAura = Osi.HasActiveStatus(charGuid, aura) == 1
        if shouldHave and not hasAura then
            Osi.ApplyStatus(charGuid, aura, -1, 1, charGuid)
        elseif hasAura and not shouldHave then
            Osi.RemoveStatus(charGuid, aura)
        end
    end
    -- a heart coming back on gets its charge boost again, which would refill what was spent. boosts land a
    -- moment later, so clamp after that. heartLeft is forgotten on any rest
    if heartSwapped then
        Ext.Timer.WaitFor(300, function()
            local chargesLeft, resource = stored.heartLeft[charGuid], heartResource(charGuid)
            if chargesLeft and resource and resource.Amount > chargesLeft then
                resource.Amount = chargesLeft
                Ext.Entity.Get(charGuid):Replicate("ActionResources")
            end
        end)
    end
end

-- PostMessageToClient only finds the character the player has selected right now, so a ranger
-- who isn't selected at a long rest never got the window. go through the player who owns her
local function postTo(charGuid, channel, payload)
    Ext.Net.PostMessageToUser(Ext.Entity.Get(charGuid).UserReservedFor.UserID, channel, payload)
end

function sendRack(charGuid, mode)
    local level = rangerLevel(charGuid)
    local trophyIds = {}
    for trophyId in pairs(rackOf(charGuid)) do trophyIds[#trophyIds + 1] = trophyId end
    table.sort(trophyIds)
    local bonus, count = tallyBonus(charGuid)
    postTo(charGuid, "SW_Rack", Ext.Json.Stringify({
        char = charGuid, mode = mode, cap = wearCap(level), rack = trophyIds,
        worn = vars().worn[charGuid] or {}, tally = bonus, count = count,
        spare = vars().spare[charGuid] or 0, bossCap = bossCap(charGuid),
    }))
end

local function sendToast(charGuid, text)
    postTo(charGuid, "SW_Toast", Ext.Json.Stringify({ text = text }))
end

-- still warm's free heart use is an extra charge on top of what she had. warmHeart keeps that count, so if
-- the charge is still there when it runs out it goes back
local function coolHeart(charGuid)
    local before = vars().warmHeart[charGuid]
    if not before then return end
    vars().warmHeart[charGuid] = nil
    local resource = heartResource(charGuid)
    if resource and resource.Amount > before then
        resource.Amount = resource.Amount - 1
        Ext.Entity.Get(charGuid):Replicate("ActionResources")
    end
end

-- still warm belongs to the trophy, not the slot. call before syncTrophies, so a heart's charge is back first
local function coolSlot(charGuid, slot)
    local status = "SW_WARM_" .. slot:upper()
    if Osi.HasActiveStatus(charGuid, status) ~= 1 then return end
    if slot == "Heart" then coolHeart(charGuid) end
    Osi.RemoveStatus(charGuid, status)
end

local function stillWarm(charGuid, slot)
    if slot == "Heart" then
        -- hearts that never had a charge get nothing out of it
        local resource = heartResource(charGuid)
        if not resource then return end
        vars().warmHeart[charGuid] = resource.Amount
        resource.Amount = resource.Amount + 1
        Ext.Entity.Get(charGuid):Replicate("ActionResources")
    end
    Osi.ApplyStatus(charGuid, "SW_WARM_" .. slot:upper(), 18, 1, charGuid)
end

local function wearNow(charGuid, trophyId, wearing)
    local stored, slot = vars(), SW.Trophies[trophyId].slot
    stored.worn[charGuid] = wearing
    stored.freshUsed[charGuid] = true
    if stored.afterFight[charGuid] then stored.afterFight[charGuid][slot] = nil end
    syncTrophies(charGuid)
    -- after syncTrophies' own heart clamp has gone through
    if Osi.HasPassive(charGuid, "SW_PerfectPredator") == 1 then
        Ext.Timer.WaitFor(600, function() stillWarm(charGuid, slot) end)
    end
end

-- empty slots and something on the rack that would fit one: say so, she had 3 empty for a whole session
local function nudge(charGuid)
    local level, isSkinwalker = rangerLevel(charGuid)
    if not isSkinwalker or Osi.IsInCombat(charGuid) == 1 then return end
    local worn, count = vars().worn[charGuid] or {}, 0
    for _ in pairs(worn) do count = count + 1 end
    local freeSlots = wearCap(level) - count
    if freeSlots < 1 then return end
    for trophyId in pairs(rackOf(charGuid)) do
        local trophy = SW.Trophies[trophyId]
        if trophy and not worn[trophy.slot] then
            sendToast(charGuid, string.format("You have %d empty trophy %s. Open Trophy Rack on your hotbar to fill %s.",
                freeSlots, freeSlots > 1 and "slots" or "slot", freeSlots > 1 and "them" or "it"))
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
    local charGuid = target:sub(-36)
    if status == "SW_WARM_HEART" then
        coolHeart(charGuid)
    elseif status == "PRONE" and knockedBy[charGuid] then
        local ranger = knockedBy[charGuid]
        knockedBy[charGuid] = nil
        if Osi.IsDead(charGuid) == 1 then return end
        -- 2 turns as a fallback, the ranger's TurnStarted normally takes it off first
        Osi.ApplyStatus(charGuid, "SW_PRONE_GUARD", 12, 1, ranger)
        guarded[ranger] = guarded[ranger] or {}
        guarded[ranger][charGuid] = true
    end
end)
Ext.Osiris.RegisterListener("TurnStarted", 1, "after", function(object)
    local ranger = object:sub(-36)
    for charGuid in pairs(guarded[ranger] or {}) do Osi.RemoveStatus(charGuid, "SW_PRONE_GUARD") end
    guarded[ranger] = nil
    -- knockdowns that never turned into a prone (immune, saved by the guard) shouldn't linger
    for charGuid, knocker in pairs(knockedBy) do
        if knocker == ranger and Osi.HasActiveStatus(charGuid, "PRONE") ~= 1 then knockedBy[charGuid] = nil end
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
        local statEntry = Ext.Stats.Get(status)
        for _, group in ipairs(statEntry and statEntry.StatusGroups or {}) do
            if PARANOIA_GROUPS[group] then scaryStatus[status] = true end
        end
    end
    return scaryStatus[status]
end

Ext.Events.AfterExecuteFunctor:Subscribe(function(event)
    local params = event.Params
    if params.Type ~= "AttackTarget" or not params.Target then return end
    local statuses = {}
    for _, functor in ipairs(event.Functor.FunctorList) do
        if functor.TypeId == "ApplyStatus" and isScary(functor.StatusId) then statuses[#statuses + 1] = functor.StatusId end
    end
    local targetUuid = params.Target.Uuid
    if #statuses == 0 or not targetUuid or Osi.HasPassive(targetUuid.EntityUuid, "SW_T_Paranoia") ~= 1 then return end
    local failedSave
    for _, hit in ipairs({ event.Hit.Hit, params.Hit }) do
        for _, roll in ipairs(hit.ConditionRolls) do
            if tostring(roll.RollType):find("SavingThrow") and roll.Roll.Result.Total < roll.Difficulty then
                failedSave = roll
            end
        end
    end
    -- advantage means the tags already did it. with disadvantage it should come out as a straight roll, but the
    -- other die isn't kept anywhere, so that one stays as rolled
    if not failedSave or failedSave.Roll.Roll.Advantage or failedSave.Roll.Roll.Disadvantage then return end
    local result = failedSave.Roll.Result
    if Ext.Math.Random(1, 20) + result.Total - result.NaturalRoll < failedSave.Difficulty then return end
    local charGuid = targetUuid.EntityUuid
    for _, status in ipairs(statuses) do
        -- already on from before this save, not ours to take off
        if Osi.HasActiveStatus(charGuid, status) ~= 1 then Osi.RemoveStatus(charGuid, status) end
    end
    Osi.ApplyStatus(charGuid, "SW_PARANOIA_SAVED", 0, 1, charGuid)
end)

-- deaths that leave nothing to skin: blown apart, dust, ash, fell in a chasm, summons running out
local NO_BODY = { Explode = true, Disintegrate = true, Incinerate = true, Chasm = true, Lifetime = true }

local function hasBody(bodyGuid)
    local entity = Ext.Entity.Get(bodyGuid)
    if not entity or Osi.IsOnStage(bodyGuid) ~= 1 or Osi.IsInvisible(bodyGuid) == 1 then return false end
    if entity.Death and NO_BODY[tostring(entity.Death.DeathType)] then return false end
    return Osi.HasActiveStatus(bodyGuid, "PETRIFIED") ~= 1
end

Ext.Osiris.RegisterListener("Died", 1, "after", function(character)
    local bodyGuid = character:sub(-36)
    if Osi.IsPartyMember(bodyGuid, 1) == 1 or Osi.IsSummon(bodyGuid) == 1 or not hasBody(bodyGuid) then return end
    local creature, apex = creatureOf(bodyGuid)
    if not creature and not apex then return end
    Osi.SetTag(bodyGuid, SW.Tags.Harvestable)
    -- the dead are already out of the fight by now, so go by a party member fighting nearby
    local combat = Osi.CombatGetGuidFor(bodyGuid)
    for _, member in ipairs(partyGuids()) do
        if not combat and Osi.IsInCombat(member) == 1 and Osi.GetDistanceTo(member, bodyGuid) < 30 then
            combat = Osi.CombatGetGuidFor(member)
        end
    end
    vars().fresh[bodyGuid] = { creature = creature, apex = apex, combat = combat }
    if not combat then spoilLater(bodyGuid) end
end)

-- the fight's corpses stay fresh until it ends, then get the usual 3 minutes
Ext.Osiris.RegisterListener("CombatEnded", 1, "after", function(combat)
    for bodyGuid, fresh in pairs(vars().fresh) do
        if fresh.combat == combat then
            fresh.combat = nil
            spoilLater(bodyGuid)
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
local function burstBody(bodyGuid, fresh)
    local x, y, z = Osi.GetPosition(bodyGuid)
    local entity = Ext.Entity.Get(bodyGuid)
    -- the game gives an exploded wolf (size 1) the medium pile
    local size = entity.ObjectSize and entity.ObjectSize.Size or 1
    local pile = Osi.CreateAt(size == 0 and VISCERA.small or size >= 3 and VISCERA.large or VISCERA.medium,
        x, y, z, 0, 0, "")
    local inventory = entity.InventoryOwner and entity.InventoryOwner.PrimaryInventory
    local items = {}
    if inventory and inventory.InventoryContainer then
        for _, invSlot in pairs(inventory.InventoryContainer.Items) do
            items[#items + 1] = invSlot.Item.Uuid.EntityUuid
        end
    end
    -- a pile made this same tick doesn't take items yet, and -1 for "the whole stack" moves nothing
    Ext.Timer.WaitFor(300, function()
        for _, item in ipairs(items) do Osi.ToInventory(item, pile, Osi.GetStackAmount(item), 0, 0) end
    end)
    -- there's no green blood surface (green spiders leave poison, which hurts), vanilla's green bleeders
    -- use the normal blood one too
    local greenBlood = INSECT_BLOOD[fresh.creature] or INSECT_BLOOD[fresh.apex]
    Osi.PlayEffectAtPosition(greenBlood and "VFX_Combat_Death_Explode_Blood_Green_Medium_01"
        or "VFX_Combat_Death_Explode_Blood_Red_Medium_01", x, y, z, 1)
    -- on the pile, the corpse goes off stage right after and would cut it short
    Osi.PlaySound(pile, "CrSpell_Impact_RipAndShred")
    Osi.CreateSurfaceAtPosition(x, y, z, "SurfaceBlood", 1.2, -1)
    Osi.SetOnStage(bodyGuid, 0)
end

-- harvest is one spell, the trophy gets picked in a popup on the caster's client. the bonus action is
-- paid on the cast, cancelling or a body with nothing new gives it back
local harvestTarget, pending = {}, {}

local function refundHarvest(hunter)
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
    local charGuid = caster:sub(-36)
    if Osi.HasPassive(charGuid, "SW_T_TressymLanding") == 1 then
        local _, height = Osi.GetPosition(charGuid)
        diveFrom[charGuid] = height
    end
end)

local function waitForLanding(charGuid, startHeight, lastHeight, polls)
    Ext.Timer.WaitFor(250, function()
        local _, height = Osi.GetPosition(charGuid)
        if polls < 12 and (polls < 2 or math.abs(height - lastHeight) > 0.05) then
            return waitForLanding(charGuid, startHeight, height, polls + 1)
        end
        if startHeight - height >= 3 then Osi.ApplyStatus(charGuid, "SW_GLIDE_DIVE", 6, 1, charGuid) end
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
    local bodyGuid = harvestTarget[hunter]
    harvestTarget[hunter] = nil
    -- a popup still open from an earlier cast counts as cancelled
    if pending[hunter] then refundHarvest(hunter) end
    pending[hunter] = nil

    local fresh = bodyGuid and vars().fresh[bodyGuid]
    if not fresh or not hasBody(bodyGuid) then
        if bodyGuid and Ext.Entity.Get(bodyGuid) then spoilBody(bodyGuid) end
        refundHarvest(hunter)
        postTo(hunter, "SW_Harvested", Ext.Json.Stringify({ nothing = "left" }))
        return
    end
    -- looked up again, a corpse saved before a trophy moved to the boss table still has the old split
    fresh.creature, fresh.apex = creatureOf(bodyGuid)
    local rack, offerList, anyNew = rackOf(hunter), {}, false
    for _, slot in ipairs(SW.Slots) do
        local trophyId = fresh.creature and offers[fresh.creature][slot]
        if trophyId then
            offerList[#offerList + 1] = { id = trophyId, owned = rack[trophyId] == true }
            if not rack[trophyId] then anyNew = true end
        end
    end
    if fresh.apex then
        for _, slot in ipairs(SW.Slots) do
            local trophyId = apexOffers[fresh.apex][slot]
            if trophyId then
                offerList[#offerList + 1] = { id = trophyId, owned = rack[trophyId] == true }
                if not rack[trophyId] then anyNew = true end
            end
        end
    end
    -- the popup says per trophy whether it goes straight on, replaces something or only goes on the rack.
    -- with fresh kill up, the owned ones can be put on as well
    local freshKill = freshKillReady(hunter)
    local worn, canWear = vars().worn[hunter] or {}, false
    for _, offer in ipairs(offerList) do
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
        refundHarvest(hunter)
        postTo(hunter, "SW_Harvested", "{}")
        return
    end
    pending[hunter] = { corpse = bodyGuid, list = offerList }
    local name = Ext.Loca.GetTranslatedString(Osi.GetDisplayName(bodyGuid))
    postTo(hunter, "SW_HarvestPick", Ext.Json.Stringify({ char = hunter, corpse = bodyGuid, name = name, offers = offerList,
        fight = Osi.IsInCombat(hunter) == 1, freshKill = freshKill }))
end)

Ext.RegisterNetListener("SW_HarvestChoice", function(_, payload)
    local message = Ext.Json.Parse(payload)
    local hunter = message.char
    local pick = pending[hunter]
    if not pick or pick.corpse ~= message.corpse then return end
    pending[hunter] = nil
    local offer
    for _, option in ipairs(pick.list) do
        if option.id == message.id then offer = option end
    end
    -- someone else may have used the body up while the popup was open
    if not offer or not vars().fresh[pick.corpse] or not hasBody(pick.corpse) then
        refundHarvest(hunter)
        return
    end
    local putOnNow = message.now and freshKillReady(hunter)
    -- fresh kill on one she already has: it goes on and the harvest is spent, the body stays for a new part later
    if offer.owned then
        local wearing = putOnNow and rackOf(hunter)[offer.id] and withTrophy(hunter, offer.id, true)
        if not wearing or (vars().worn[hunter] or {})[SW.Trophies[offer.id].slot] == offer.id then
            refundHarvest(hunter)
            return
        end
        wearNow(hunter, offer.id, wearing)
        postTo(hunter, "SW_Harvested", Ext.Json.Stringify({ id = offer.id, result = "fresh" }))
        return
    end
    if rackOf(hunter)[offer.id] then
        refundHarvest(hunter)
        return
    end
    local fresh = vars().fresh[pick.corpse]
    spoilBody(pick.corpse)
    burstBody(pick.corpse, fresh)
    rackOf(hunter)[offer.id] = true
    -- wear it if asked, and an empty slot under the cap fills itself. in a fight it waits for the fight to end,
    -- unless fresh kill puts it on now
    local stored, slot = vars(), SW.Trophies[offer.id].slot
    local wearing = withTrophy(hunter, offer.id, message.wear or putOnNow)
    local result = "rack"
    if wearing and putOnNow then
        wearNow(hunter, offer.id, wearing)
        postTo(hunter, "SW_Harvested", Ext.Json.Stringify({ id = offer.id, result = "worn" }))
        return
    elseif wearing and Osi.IsInCombat(hunter) == 1 then
        stored.afterFight[hunter] = stored.afterFight[hunter] or {}
        stored.afterFight[hunter][slot] = offer.id
        result = "later"
    elseif wearing then
        stored.worn[hunter] = wearing
        result = "worn"
    end
    postTo(hunter, "SW_Harvested", Ext.Json.Stringify({ id = offer.id, result = result }))
    syncTrophies(hunter)
end)

Ext.Osiris.RegisterListener("LeftCombat", 2, "after", function(object)
    local charGuid = object:sub(-36)
    local stored = vars()
    local queued = stored.afterFight[charGuid]
    if queued then
        stored.afterFight[charGuid] = nil
        local names = {}
        for slot, trophyId in pairs(queued) do
            local wearing = withTrophy(charGuid, trophyId, true)
            if wearing then
                if (stored.worn[charGuid] or {})[slot] ~= trophyId then coolSlot(charGuid, slot) end
                stored.worn[charGuid] = wearing
                names[#names + 1] = Ext.Loca.GetTranslatedString(SW.Trophies[trophyId].name)
            end
        end
        syncTrophies(charGuid)
        if #names > 0 then
            sendToast(charGuid, "Now wearing " .. table.concat(names, ", ") .. ".")
            return
        end
    end
    -- a moment later, so the reminder doesn't land in the middle of the end-of-fight noise
    Ext.Timer.WaitFor(1500, function() nudge(charGuid) end)
end)

Ext.Osiris.RegisterListener("LongRestFinished", 0, "after", function()
    vars().freshUsed = {}
    vars().heartLeft = {}
    vars().warmHeart = {}
end)

-- the rest refilled the charges, so a still warm heart has nothing to take back
Ext.Osiris.RegisterListener("ShortRested", 1, "after", function(character)
    local charGuid = character:sub(-36)
    vars().freshUsed[charGuid] = nil
    vars().heartLeft[charGuid] = nil
    vars().warmHeart[charGuid] = nil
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
    local charGuid = object:sub(-36)
    if Osi.IsPartyMember(charGuid, 1) == 1 and select(2, rangerLevel(charGuid)) then
        postTo(charGuid, "SW_Close", "")
    end
end)

Ext.RegisterNetListener("SW_Wear", function(_, payload)
    local message = Ext.Json.Parse(payload)
    local charGuid = message.char
    local stored = vars()
    if rackMode(charGuid) == "view" then return end
    local rack, oldWorn = rackOf(charGuid), stored.worn[charGuid] or {}
    local worn, count, bosses, oldBosses = {}, 0, 0, 0
    for _, trophyId in pairs(oldWorn) do
        if SW.Trophies[trophyId].boss then oldBosses = oldBosses + 1 end
    end
    for slot, trophyId in pairs(message.worn or {}) do
        local trophy = SW.Trophies[trophyId]
        if trophy and trophy.slot == slot and rack[trophyId] then
            worn[slot] = trophyId
            count = count + 1
            if trophy.boss then bosses = bosses + 1 end
        end
    end
    -- a save already over the boss limit can still change its other slots, just not add to it
    if count > wearCap(rangerLevel(charGuid)) or bosses > math.max(bossCap(charGuid), oldBosses) then
        sendRack(charGuid, "pick")
        return
    end
    for _, slot in ipairs(SW.Slots) do
        if oldWorn[slot] ~= worn[slot] then coolSlot(charGuid, slot) end
    end
    stored.worn[charGuid] = worn
    syncTrophies(charGuid)
end)

-- a first hunt pick that was already on the rack. another common one, or any non-boss once those are all owned
Ext.RegisterNetListener("SW_SparePick", function(_, payload)
    local message = Ext.Json.Parse(payload)
    local charGuid, trophy = message.char, SW.Trophies[message.id]
    local stored = vars()
    local level, isSkinwalker = rangerLevel(charGuid)
    if not isSkinwalker or (stored.spare[charGuid] or 0) < 1 or not trophy or trophy.boss
        or rackOf(charGuid)[message.id] then
        return
    end
    if not trophy.starter then
        for otherId, other in pairs(SW.Trophies) do
            if other.starter and not rackOf(charGuid)[otherId] then return end
        end
    end
    stored.spare[charGuid] = stored.spare[charGuid] - 1
    if stored.spare[charGuid] == 0 then stored.spare[charGuid] = nil end
    rackOf(charGuid)[message.id] = true
    local worn = stored.worn[charGuid] or {}
    local wornCount = 0
    for _ in pairs(worn) do wornCount = wornCount + 1 end
    if not worn[trophy.slot] and wornCount < wearCap(level) then
        worn[trophy.slot] = message.id
        stored.worn[charGuid] = worn
    end
    syncTrophies(charGuid)
    sendRack(charGuid, rackMode(charGuid))
end)

local function syncParty()
    for _, member in ipairs(partyGuids()) do syncTrophies(member) end
end

-- the level's passives (trophy picks) aren't on yet when LeveledUp fires. a respec straight to 15
-- puts on 14 picks at once, so look again a bit later in case some came in late
local function syncSoon(character, respec)
    local charGuid = character:sub(-36)
    Ext.Timer.WaitFor(1000, function() syncTrophies(charGuid, respec) end)
    Ext.Timer.WaitFor(4000, function()
        syncTrophies(charGuid, respec)
        -- levels 5 to 11 each open a new slot
        nudge(charGuid)
    end)
end
Ext.Osiris.RegisterListener("LeveledUp", 1, "after", function(character) syncSoon(character) end)
Ext.Osiris.RegisterListener("RespecCompleted", 1, "after", function(character) syncSoon(character, true) end)

-- become the beast moved from level 12 to 11. anyone who was exactly 11 when it moved never gets the
-- 12 row, so hand it over on load. only on load: on a level-up the row's own passive can land late
local function catchUp(charGuid)
    local level, isSkinwalker = rangerLevel(charGuid)
    if not isSkinwalker then return end
    -- the heart features came out after some skinwalkers were already 15. the charges themselves come
    -- from syncTrophies
    local latePassives = { SW_StrongHeart = 7, SW_StrongerHeart = 11, SW_MightyHeart = 15, SW_FeralFlurry = 11,
        SW_FeralFlurry_2 = 11 }
    for passive, minLevel in pairs(latePassives) do
        if level >= minLevel and Osi.HasPassive(charGuid, passive) == 0 then Osi.AddPassive(charGuid, passive) end
    end
    if level < 11 then return end
    if Osi.HasPassive(charGuid, "SW_BecomeTheBeast") == 0 then
        Osi.AddPassive(charGuid, "SW_BecomeTheBeast")
        print("[Skinwalker] gave Become the Beast to " .. charGuid)
    end
    if Osi.HasSpell(charGuid, "Shout_SW_BecomeTheBeast") == 0 then
        Osi.AddSpell(charGuid, "Shout_SW_BecomeTheBeast", 0, 1)
        print("[Skinwalker] gave the Become the Beast spell to " .. charGuid)
    end
end

Ext.Osiris.RegisterListener("LevelGameplayStarted", 2, "after", function()
    syncParty()
    for _, member in ipairs(partyGuids()) do catchUp(member) end
    -- timers don't survive a reload. corpses from a fight still running wait for CombatEnded
    local fighting = false
    for _, member in ipairs(partyGuids()) do
        if Osi.IsInCombat(member) == 1 then fighting = true end
    end
    for bodyGuid, fresh in pairs(vars().fresh) do
        if not fighting then fresh.combat = nil end
        if not fresh.combat then spoilLater(bodyGuid) end
    end
    -- passives added this early don't all stick (the heart extras went missing on every load), and the client UI
    -- isn't up yet either. go again a few seconds in
    Ext.Timer.WaitFor(5000, function()
        syncParty()
        for _, member in ipairs(partyGuids()) do nudge(member) end
    end)
end)

import json, os, re, sys, uuid

# writes everything data-side for Skinwalker: stats, lsx, loca and Lua/Trophies.lua.
# rerun after changing a trophy, don't hand-edit the output
MOD = "fc230ab1-b522-4e18-80ec-3d8b3e13a329"
NS = uuid.UUID("78a106c3-53a6-4457-b7ae-74d34685e3c9")
FOLDER = "Skinwalker_" + MOD
RANGER = "36be18ba-23db-4dff-bfa6-ae105ce43144"
root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "mod")

def uid(key):
    return str(uuid.uuid5(NS, key))

loca = {}
def text(key, value):
    loca_handle = "h" + uid("loca:" + key).replace("-", "g")
    loca[loca_handle] = value
    return loca_handle + ";1"

SLOTS = ["Claws", "Jaws", "Hide", "Senses", "Legs", "Heart"]
SAVE_STR = "not SavingThrow(Ability.Strength, SourceSpellDC())"
SAVE_CON = "not SavingThrow(Ability.Constitution, SourceSpellDC())"
SAVE_DEX = "not SavingThrow(Ability.Dexterity, SourceSpellDC())"
NO_SURPRISE = "StatusImmunity(SURPRISED)"
MORE_HP = "IncreaseMaxHP(ClassLevel(Ranger))"
# no condition for "moved 6m this turn", so half your movement used stands in for it
MOVED = "not HasActionResource('Movement',50,0,true,false,context.Source)"
BEARS = ["Bear_Black", "Bear_Cave"]
OWLBEARS = ["Owlbear", "FOR_Owlbear"]
BLINDSIGHT = "Tag(BLINDSIGHT);StatusImmunity(SG_Blinded);DarkvisionRangeMin(3)"
# the BLINDSIGHT tag only gets you past Blur, it never shows anything invisible. sight=N puts on a See Invisibility
# aura cut down to N m (SW_BLINDSIGHT_N), and the poltergeists in Jannath's estate drop theirs on its reveal too
REVEAL = "invisible enemies within {}m make a Dexterity save or are revealed"

def upfirst(phrase):
    return phrase[:1].upper() + phrase[1:]
SEE_DARK = "DarkvisionRangeMin(24)"
# vanilla Devil's Sight minus its character light. IgnoreSurfaceCover has no range, so it can't stop at 12m
DEVILS_SIGHT = "DarkvisionRangeMin(12);StatusImmunity(BLINDED_DARKNESS);IgnoreSurfaceCover(SurfaceDarknessCloud)"
FASTER = "ActionResource(Movement,3,0)"
# bleeding immunity is a per-creature list (PersonalStatusImmunities) that only names vanilla ids, so a new
# bleed has to skip the bloodless types itself
CAN_BLEED = " and ".join(f"not Tagged('{tag}',context.Target)" for tag in ("UNDEAD", "CONSTRUCT", "ELEMENTAL", "PLANT", "OOZE"))
DARK = "not HasObscuredState(ObscuredState.Clear,context.{})"
# sneak attack's check, no incapacitated allies. the owner doesn't count as its own ally
HERD_NEAR = "HasAllyWithinRange('SG_Incapacitated',2,nil,nil,context.Source,context.Source)"

# every trophy prone goes through SW_KNOCKDOWN (or one of the combo statuses), so the guard is one rule:
# whatever got up from this ranger's prone can't go down to the same ranger again before their next turn.
# Lua puts SW_PRONE_GUARD on when PRONE comes off. the guard check in front skips a pointless save
NO_GUARD = "not HasStatus('SW_PRONE_GUARD',context.Target,context.Source)"
KNOCK = "ApplyStatus(SW_KNOCKDOWN,100,0)"
GUARDED_PRONE = f"IF({NO_GUARD}):ApplyStatus(PRONE,100,1)"
KNOCK_STATUSES = ["SW_KNOCKDOWN", "SW_TALONS_REND", "SW_HOOKED", "SW_GORED", "SW_LASHED", "SW_COLOSSA_BITTEN", "SW_MAULED"]
PRONE_STR = (f"{NO_GUARD} and {SAVE_STR}", KNOCK, "The target makes a Strength save or is knocked Prone.")

# one rider a turn across claws, bites and barbed shots. the first hit that gets to roll its rider marks the
# ranger, Lua clears the mark on turn start. the check goes first so a spent turn doesn't roll a save.
# still warm (perfect predator) lifts the limit for 3 turns on the claws or jaws put on with fresh kill
def rider_free(slot):
    return f"(not HasStatus('SW_RIDER_USED',context.Source) or HasStatus('SW_WARM_{slot.upper()}',context.Source))"
RIDER_MARK = "ApplyStatus(SELF,SW_RIDER_USED,100,1)"
ONE_RIDER = "Only your first claw, bite or Barbed Shots hit each turn carries its extra effect."

# bonus rider dice go through a hidden status so a save in front of them is only rolled once
extra_dice = set()
def extra(die, damage_type):
    extra_dice.add((die, damage_type))
    return f"ApplyStatus(SW_EXTRA_{damage_type}_{die},100,0)"

# one row per trophy. adding a trophy = adding a row here (plus TROPHIES.md).
# creatures are character stats names; Lua walks the stats "using" chain until one matches.
# claws/jaws: die, damage type, rider (condition or None, functor, text). others: boosts or a spell to unlock
TROPHIES = [
    dict(id="WolfJaws", name="Wolf Bite", slot="Jaws", creatures=["Wolf"], tag="BEAST",
         die="1d6", dmg="Piercing",
         rider=PRONE_STR),
    dict(id="WolfNose", name="Wolf Nose", slot="Senses", creatures=["Wolf"], tag="BEAST",
         boosts="Advantage(Skill,Perception)",
         desc="You have Advantage on Perception checks."),
    dict(id="BoarHide", name="Boar Hide", slot="Hide", creatures=["Boar"], tag="BEAST",
         boosts="AC(1)", desc="+1 Armour Class. Stacks with armour."),
    dict(id="BearClaws", name="Bear Claws", slot="Claws", creatures=BEARS, tag="BEAST",
         die="1d10", dmg="Slashing",
         rider=(SAVE_STR, "Force(3)", "The target makes a Strength save or is shoved 3m away.")),
    dict(id="SpiderEyes", name="Spider Eyes", slot="Senses", creatures=["Spider_Giant"], tag="BEAST",
         boosts="DarkvisionRangeMin(12)", aura="SW_WEB_SENSE",
         desc="You have Darkvision out to 12m. Web Sense: invisible enemies standing in a web within 18m make a "
              "Dexterity save or are revealed."),
    dict(id="HyenaLope", name="Hyena Lope", slot="Legs", creatures=["Hyena"], tag="BEAST",
         boosts=FASTER, desc="Your movement speed increases by 3m."),
    # black bears used to share this one, they have Hive Hide now. same id for saves
    dict(id="BearHide", name="Bear Hide", slot="Hide", creatures=["Bear_Cave"], tag="BEAST",
         boosts=MORE_HP,
         desc="Your hit point maximum increases by 1 for every Ranger level."),
    dict(id="HiveHide", name="Hive Hide", slot="Hide", creatures=["Bear_Black"], tag="BEAST",
         passive={"StatsFunctorContext": "OnDamaged", "Conditions": "IsMeleeAttack() and not IsRedirectedDamage()",
                  "StatsFunctors": "DealDamage(SWAP,1d4,Piercing,Magical)"},
         desc="Bees nest in the fur. When a melee attack hits you, the attacker takes 1d4 piercing damage."),
    dict(id="SpiderJaws", name="Spider Fangs", slot="Jaws", creatures=["Spider_Giant"], tag="BEAST",
         die="1d6", dmg="Piercing",
         rider=(SAVE_CON, "ApplyStatus(POISONED,100,2)", "The target makes a Constitution save or is Poisoned for 2 turns.")),
    dict(id="SpiderLegs", name="Scuttle", slot="Legs", creatures=["Spider_Giant"], tag="BEAST",
         spell="Projectile_SW_Scuttle",
         desc="You gain Scuttle: a bonus action leap of up to 9m, up walls and onto ledges."),
    dict(id="OwlbearClaws", name="Owlbear Talons", slot="Claws", creatures=["Owlbear", "FOR_Owlbear"], tag="MONSTROSITY",
         die="1d10", dmg="Slashing",
         rider=(SAVE_STR, "ApplyStatus(SW_MAULED,100,0)", "The target makes a Strength save or is shoved 3m away and knocked Prone.")),
    dict(id="PhaseHeart", name="Phase Step", slot="Heart", creatures=["Spider_Phase"], tag="BEAST",
         spell="Target_SW_PhaseStep",
         desc="You gain Phase Step: teleport up to 9m as a bonus action, once per short rest."),
    dict(id="EttercapHeart", name="Ettercap Web", slot="Heart", creatures=["Ettercap"], tag="MONSTROSITY",
         spell="Target_SW_EttercapWeb",
         desc="You gain Ettercap Web: cast Web without a spell slot, once per short rest."),
    # stage 4a, wildlife
    dict(id="PackHowl", name="Pack Howl", slot="Heart", creatures=["Wolf"], tag="BEAST", spell="Shout_SW_PackHowl",
         desc="You gain Pack Howl: as a bonus action, allies within 9m add 1d4 to their attack rolls for 2 turns."),
    # the pack bonus is part of the bite, not a rider, so it isn't on arrows and doesn't use up the turn's rider
    dict(id="DireBite", name="Dire Bite", slot="Jaws", creatures=["Wolf_Dire"], tag="BEAST", die="1d8", dmg="Piercing",
         rider=PRONE_STR,
         bonus=("HasAllyWithinRange('SG_Incapacitated',2)", extra("1d4", "Piercing"),
                "Deals an extra 1d4 piercing if one of your allies is next to the target.", "+1d4 with an ally next to it")),
    dict(id="PackAlert", name="Pack Alert", slot="Senses", creatures=["Wolf_Dire"], tag="BEAST",
         boosts=NO_SURPRISE, aura="SW_PACK_ALERT", desc="You and allies within 9m can't be Surprised."),
    dict(id="AlphaHowl", name="Alpha Howl", slot="Heart", creatures=["Wolf_Dire"], tag="BEAST", spell="Shout_SW_AlphaHowl",
         desc="You gain Alpha Howl: enemies within 6m make a Wisdom save or are Frightened for 1 turn."),
    # was Hibernate, the ids stay for saves
    dict(id="Hibernate", name="Honey Feast", slot="Heart", creatures=["Bear_Black"], tag="BEAST", spell="Shout_SW_Hibernate",
         desc="You gain Honey Feast: as a bonus action, heal 1d10 + your Ranger level and end Poisoned on yourself."),
    dict(id="Maul", name="Maul", slot="Heart", creatures=["Bear_Cave"], tag="BEAST", spell="Target_SW_Maul",
         desc="You gain Maul: an action that strikes twice like a bear, 1d8 slashing each. After the first hit the target "
              "makes a Strength save or is knocked Prone."),
    dict(id="BoarCharge", name="Boar Charge", slot="Legs", creatures=["Boar"], tag="BEAST", spell="Rush_SW_BoarCharge",
         desc="You gain Boar Charge: rush up to 6m in a line and gore an enemy for 1d6 piercing. It makes a Strength save "
              "or is knocked Prone."),
    dict(id="Relentless", name="Relentless", slot="Heart", creatures=["Boar"], tag="BEAST", charge=False,
         passive={"Properties": "OncePerLongRest", "StatsFunctorContext": "OnCreate;OnLongRest",
                  "StatsFunctors": "ApplyStatus(SELF,RELENTLESS_ENDURANCE,100,-1)"},
         desc="Once per long rest, when you would drop to 0 hit points you drop to 1 instead."),
    dict(id="Hellhide", name="Hellhide", slot="Hide", creatures=["Boar_Hell"], tag="BEAST",
         boosts="Resistance(Fire,Resistant)", desc="You resist Fire damage."),
    dict(id="BurningTusks", name="Burning Tusks", slot="Jaws", creatures=["Boar_Hell"], tag="BEAST", die="1d6", dmg="Piercing",
         rider=(SAVE_DEX, "ApplyStatus(BURNING,100,1)", "The target makes a Dexterity save or catches fire.")),
    dict(id="HellfireCharge", name="Hellfire Charge", slot="Legs", creatures=["Boar_Hell"], tag="BEAST",
         spell="Rush_SW_HellfireCharge",
         desc="You gain Hellfire Charge: a Boar Charge that leaves the ground burning where you stop."),
    dict(id="DiggingClaws", name="Digging Claws", slot="Claws", creatures=["Badger_Giant"], tag="BEAST",
         die="1d10", dmg="Slashing",
         rider=(SAVE_DEX, "ApplyStatus(SW_HOBBLED,100,1)", "The target makes a Dexterity save or loses 3m of movement.")),
    dict(id="DigIn", name="Dig In", slot="Legs", creatures=["Badger_Giant"], tag="BEAST",
         passive={"StatsFunctorContext": "OnTurn", "StatsFunctors": "ApplyStatus(SELF,SW_DUG_IN,100,1)"},
         desc="In combat, until you move on your turn you can't be knocked Prone or pushed."),
    dict(id="ScavengerBite", name="Scavenger Bite", slot="Jaws", creatures=["Hyena"], tag="BEAST", die="1d6", dmg="Piercing",
         rider=("HasHPPercentageLessThan(50,context.Target)", extra("1d4", "Piercing"),
                "Deals an extra 1d4 piercing to a target below half its hit points.")),
    dict(id="Rampage", name="Rampage", slot="Heart", creatures=["Hyena"], tag="BEAST",
         passive={"StatsFunctorContext": "OnDamage",
                  "Conditions": "IsMeleeAttack() and IsKillingBlow() and HasActionResource('SW_HeartCharge',1,0,false,false,context.Source)",
                  "StatsFunctors": "ApplyStatus(SELF,SW_RAMPAGE,100,1);ApplyStatus(SELF,SW_JAWS_READY,100,1)"},
         desc="Once per short rest, when your melee attack kills a creature you gain 4.5m of movement and an extra bonus "
              "action for a bite."),
    dict(id="SmellWeakness", name="Smell Weakness", slot="Senses", creatures=["Hyena"], tag="BEAST",
         boosts="IF(HasStatus('BLEEDING',context.Target) or HasStatus('SW_GAPING_WOUND',context.Target)):RollBonus(Attack,2)",
         desc="+2 to attack rolls against Bleeding creatures (a Gaping Wound counts)."),
    dict(id="Pounce", name="Pounce", slot="Legs", creatures=["DisplacerBeast"], tag="MONSTROSITY", boss=True, oldpick=True,
         passive={"Properties": "OncePerTurn", "StatsFunctorContext": "OnDamage",
                  "Conditions": f"IsMeleeAttack() and HasDamageEffectFlag(DamageFlags.Hit) and {MOVED}",
                  "StatsFunctors": f"DealDamage(1d8,Slashing,Magical);IF({NO_GUARD} and {SAVE_STR}):{KNOCK}"},
         desc="Once you've used half your movement in a turn, your first melee hit deals an extra 1d8 slashing and the "
              "target makes a Strength save or falls Prone."),
    dict(id="DarkPelt", name="Dark Pelt", slot="Hide", creatures=["Worg"], tag="MONSTROSITY",
         boosts="Advantage(Skill,Stealth)", desc="You have Advantage on Stealth checks."),
    # "can't move away from you" doesn't exist in the game, so the hold is a plain can't move
    dict(id="HoundBite", name="Hound Bite", slot="Jaws", creatures=["Mastiff", "Dog"], tag="BEAST", die="1d6", dmg="Piercing",
         rider=(SAVE_STR, "ApplyStatus(SW_HELD,100,1)",
                "The target makes a Strength save or is held: it can't move until your next turn.")),
    dict(id="Watchdog", name="Watchdog", slot="Senses", creatures=["Mastiff", "Dog"], tag="BEAST",
         boosts=NO_SURPRISE, desc="You can't be Surprised."),
    dict(id="BatEars", name="Bat Ears", slot="Senses", creatures=["Bat"], tag="BEAST",
         boosts=BLINDSIGHT, sight=3,
         desc="Blindsight 3m: you can't be Blinded, and " + REVEAL.format(3) + "."),
    dict(id="BloodBite", name="Blood Bite", slot="Jaws", creatures=["Bat"], tag="BEAST", die="1d8", dmg="Piercing",
         rider=(None, "ApplyStatus(SELF,SW_BLOOD_BITE,100,0)", "You regain 1 hit point.")),
    dict(id="Distract", name="Distract", slot="Heart", creatures=["Raven"], tag="BEAST", spell="Projectile_SW_Distract",
         desc="You gain Distract: as a bonus action, a creature within 9m has Disadvantage on its attacks until the end of its "
              "next turn."),
    dict(id="RavenEyes", name="Raven Eyes", slot="Senses", creatures=["Raven"], tag="BEAST",
         boosts="Skill(Perception,2)", desc="+2 to Perception."),
    dict(id="EyePeck", name="Eye Peck", slot="Jaws", creatures=["Raven_Dire"], tag="BEAST", die="1d8", dmg="Piercing",
         rider=(SAVE_DEX, "ApplyStatus(SW_DISTRACTED,100,1)",
                "The target makes a Dexterity save or has Disadvantage on its next attack.")),
    dict(id="TakeWing", name="Take Wing", slot="Heart", creatures=["Raven_Dire"], tag="BEAST", spell="Projectile_SW_TakeWing",
         desc="You gain Take Wing: as a bonus action, fly up to 9m. Flying doesn't provoke opportunity attacks."),
    dict(id="ShadowEyes", name="Shadow Eyes", slot="Senses", creatures=["Raven_ShadowCursed"], tag="BEAST",
         boosts=DEVILS_SIGHT,
         desc="Devil's Sight: you see normally in magical darkness, and in the dark up to 12m."),
    dict(id="CursedFeathers", name="Cursed Feathers", slot="Hide", creatures=["Raven_ShadowCursed"], tag="BEAST",
         boosts="Resistance(Necrotic,Resistant)", desc="You resist Necrotic damage."),
    dict(id="EagleEye", name="Eagle Eye", slot="Senses", creatures=["Eagle", "GiantEagle"], tag="BEAST",
         boosts="RollBonus(RangedWeaponAttack,1)", desc="+1 to ranged weapon attack rolls."),
    dict(id="Dive", name="Dive", slot="Legs", creatures=["Eagle", "GiantEagle"], tag="BEAST", spell="Projectile_SW_Dive",
         desc="You gain Dive: jump up to 9m, and your next attack this turn deals an extra 1d4."),
    dict(id="CarrionSense", name="Carrion Sense", slot="Senses", creatures=["Raven_Dire"], tag="BEAST",
         # same Harvest button, just longer reach
         boosts="UnlockSpellVariant(SpellId('Target_SW_Harvest'),ModifyTargetRadius(Override,9))",
         desc="Harvest works on bodies up to 9m away."),
    dict(id="FilthyBite", name="Filthy Bite", slot="Jaws", creatures=["Rat_Giant", "Rat"], tag="BEAST", die="1d6", dmg="Piercing",
         rider=(SAVE_CON, "ApplyStatus(POISONED,100,1)", "The target makes a Constitution save or is Poisoned.")),
    dict(id="SewerHide", name="Sewer Hide", slot="Hide", creatures=["Rat_Giant", "Rat"], tag="BEAST",
         boosts="Resistance(Poison,Resistant)", desc="You resist Poison damage."),
    dict(id="ViperFangs", name="Viper Fangs", slot="Jaws", creatures=["Snake_Viper"], tag="BEAST", die="1d6", dmg="Piercing",
         rider=(SAVE_CON, extra("1d4", "Poison"), "The target makes a Constitution save or takes an extra 1d4 poison damage.")),
    dict(id="ShedSkin", name="Shed Skin", slot="Heart", creatures=["Snake_Viper"], tag="BEAST", spell="Shout_SW_ShedSkin",
         desc="You gain Shed Skin: as a bonus action, end Poisoned, Restrained and Webbed on yourself."),
    dict(id="FrogLegs", name="Frog Legs", slot="Legs", creatures=["Frog"], tag="BEAST",
         boosts="JumpMaxDistanceBonus(4.5)", desc="You jump 4.5m further."),
    dict(id="SlickSkin", name="Slick Skin", slot="Hide", creatures=["Frog"], tag="BEAST",
         boosts="Tag(RESTRAINED_ADV)", desc="You have Advantage on saves against being Restrained or Webbed."),
    dict(id="CrabShell", name="Crab Shell", slot="Hide", creatures=["Crab"], tag="BEAST",
         boosts="Resistance(Bludgeoning,Resistant)", desc="You resist Bludgeoning damage."),
    dict(id="Pincer", name="Pincer", slot="Claws", creatures=["Crab"], tag="BEAST", die="1d6", dmg="Bludgeoning",
         rider=(SAVE_STR, "ApplyStatus(SW_PINNED,100,1)", "The target makes a Strength save or can't move on its next turn.")),
    # PRONE_FALLEN is what a fall knocks you into
    dict(id="CatLanding", name="Cat's Landing", slot="Legs", creatures=["Cat"], tag="BEAST",
         boosts="FallDamageMultiplier(0.5);StatusImmunity(PRONE_FALLEN)",
         desc="Falls never knock you Prone, and you take half falling damage."),
    dict(id="CatEyes", name="Cat Eyes", slot="Senses", creatures=["Cat"], tag="BEAST",
         boosts=f"DarkvisionRangeMin(12);IF({DARK.format('Source')}):Advantage(Skill,Stealth)",
         desc="You have Darkvision out to 12m, and Advantage on Stealth checks while you're in darkness or shadow."),
    dict(id="TressymEyes", name="Tressym Eyes", slot="Senses", creatures=["Tressym"], tag="BEAST",
         boosts="Tag(BLINDSIGHT)", sight=6, desc=upfirst(REVEAL.format(6)) + "."),
    # the dive is Server.lua, it compares your height before and after a spell that moves you
    dict(id="TressymLanding", name="Tressym Glide", slot="Legs", creatures=["Tressym"], tag="BEAST",
         boosts="IgnoreFallDamage()",
         desc="You take no falling damage. When a jump or leap drops you 3m or more, you have Advantage on your next "
              "melee attack this turn."),
    dict(id="ChickenHeart", name="Chicken Heart", slot="Heart", creatures=["Chicken"], tag="BEAST",
         passive={"Properties": "OncePerTurn", "StatsFunctorContext": "OnDamaged",
                  "Conditions": "Enemy() and HasHPPercentageLessThan(50,context.Target) and "
                                "HasActionResource('SW_HeartCharge',1,0,false,false,context.Target)",
                  "StatsFunctors": "ApplyStatus(SW_FLEE,100,1)"},
         desc="Once per short rest, when an enemy's hit drops you below half your hit points you Disengage for free."),
    # the elf's Fey Ancestry boosts. the wake-up call is in Server.lua on turn start
    dict(id="EarlyRiser", name="Early Riser", slot="Senses", creatures=["Chicken"], tag="BEAST",
         boosts="StatusImmunity(SLEEP);StatusImmunity(SG_Sleeping_Magical)",
         desc="Magic can't put you to sleep, and at the start of your turn you wake sleeping allies within 3m."),
    dict(id="SureFooted", name="Sure-Footed", slot="Legs", creatures=["Ox"], tag="BEAST",
         boosts="Tag(SLIPPING_ADV);Skill(Athletics,3)",
         # shoving in the 2024 rules is a Str/Dex save, athletics doesn't come into it
         desc="You have Advantage on saves against slipping Prone, and +3 to Athletics."),
    dict(id="OxHide", name="Ox Hide", slot="Hide", creatures=["Ox"], tag="BEAST",
         boosts="Advantage(SavingThrow,Constitution)",
         desc="You have Advantage on Constitution saves, concentration included."),
    dict(id="TruffleSnout", name="Truffle Snout", slot="Senses", creatures=["Pig"], tag="BEAST",
         boosts="IF(Item()):Advantage(Skill,Perception)",
         desc="You have Advantage on Perception checks to find hidden objects and traps."),
    dict(id="ThickFat", name="Thick Fat", slot="Hide", creatures=["Pig"], tag="BEAST",
         boosts="Resistance(Cold,Resistant)", desc="You resist Cold damage."),
    dict(id="RotheCharge", name="Rothe Charge", slot="Legs", creatures=["Deep_Rothe"], tag="BEAST", spell="Rush_SW_RotheCharge",
         desc="You gain Rothe Charge: rush up to 6m in a line and gore an enemy for 1d6 piercing. It makes a Strength save "
              "or is knocked Prone."),
    # an IF() on AC in the passive itself wouldn't follow allies walking around, so it's a status that gets
    # checked whenever you move or start a turn (same trick as the mastiff alpha's Shadow Veil)
    dict(id="RotheHide", name="Rothe Hide", slot="Hide", creatures=["Deep_Rothe"], tag="BEAST",
         passive={"StatsFunctorContext": "OnCreate;OnTurn;OnMovedDistance;OnCombatStarted",
                  "Conditions": f"{HERD_NEAR} and not HasStatus('SW_HERD',context.Source)",
                  "StatsFunctors": "ApplyStatus(SELF,SW_HERD,100,-1)"},
         desc="+1 Armour Class (+2 with Perfect Predator) while an ally is within 2m of you. Stacks with armour."),
    # no range on the darkness immunity either, so this is the inside-the-cloud half of Devil's Sight
    dict(id="UnderdarkEyes", name="Underdark Eyes", slot="Senses", creatures=["Deep_Rothe"], tag="BEAST",
         boosts="DarkvisionRangeMin(12);StatusImmunity(BLINDED_DARKNESS)",
         desc="You have Darkvision out to 12m, and magical darkness doesn't blind you while you're inside it."),
    # stage 4a, spiders and creepers
    dict(id="SpringLegs", name="Spring Legs", slot="Legs", creatures=["Spider_Phase"], tag="BEAST",
         boosts="JumpMaxDistanceMultiplier(2)", desc="You jump twice as far."),
    dict(id="PhaseFangs", name="Phase Fangs", slot="Jaws", creatures=["Spider_Phase"], tag="BEAST", die="1d6", dmg="Piercing",
         rider=(None, extra("1d4", "Psychic"), "Deals an extra 1d4 psychic damage, no save: the bite reaches through the Ethereal.")),
    dict(id="EtherealSight", name="Ethereal Sight", slot="Senses", creatures=["Spider_Phase"], tag="BEAST",
         boosts="Tag(BLINDSIGHT)", sight=3, desc=upfirst(REVEAL.format(3)) + "."),
    dict(id="BladeLegs", name="Blade Legs", slot="Legs", creatures=["Spider_Sword"], tag="BEAST",
         spell="Projectile_SW_Scuttle", boosts="IgnoreFallDamage()",
         desc="You gain Scuttle: a bonus action leap of up to 9m, up walls and onto ledges. You also take no falling damage."),
    dict(id="BladeLimbs", name="Blade Limbs", slot="Claws", creatures=["Spider_Sword"], tag="BEAST", die="1d8", dmg="Slashing",
         rider=(SAVE_CON, "ApplyStatus(BLEEDING,100,2)", "The target makes a Constitution save or starts Bleeding for 2 turns.")),
    # same shape as Sticky Skin, the save is rolled here against your DC
    dict(id="SpiderPlates", name="Spider Plates", slot="Hide", creatures=["Spider_Sword"], tag="BEAST",
         passive={"Properties": "OncePerTurn", "StatsFunctorContext": "OnDamaged", "Conditions": "IsMeleeAttack()",
                  "StatsFunctors": "IF(not SavingThrow(Ability.Dexterity,SourceSpellDC(10,context.Target),false,false,"
                                   "context.Source)):ApplyStatus(SELF,SW_SILKED,100,2)"},
         desc="Silk-lined plates. Once per turn, when a melee attack hits you, the attacker makes a Dexterity save or "
              "can't move until the end of its next turn."),
    dict(id="EttercapClaws", name="Ettercap Claws", slot="Claws", creatures=["Ettercap"], tag="MONSTROSITY",
         die="1d8", dmg="Slashing",
         rider=(SAVE_CON, "ApplyStatus(POISONED,100,1)", "The target makes a Constitution save or is Poisoned.")),
    dict(id="WebWalker", name="Web Walker", slot="Legs", creatures=["Ettercap"], tag="MONSTROSITY",
         boosts="StatusImmunity(WEB);StatusImmunity(DIFFICULT_TERRAIN_WEB)", desc="Webs don't stick to you or slow you down."),
    # stage 4b, underdark and monsters
    dict(id="OwlbearHide", name="Owlbear Hide", slot="Hide", creatures=OWLBEARS, tag="MONSTROSITY",
         boosts="Resistance(Slashing,Resistant)", desc="You resist Slashing damage."),
    dict(id="RendingHug", name="Rending Hug", slot="Heart", creatures=OWLBEARS, tag="MONSTROSITY",
         spell="Target_SW_RendingHug",
         desc="You gain Rending Hug: grab a creature next to you. It makes a Strength save or is Restrained for 1 turn."),
    dict(id="Tumble", name="Tumble", slot="Legs", creatures=["Owlbear_Cub"], tag="MONSTROSITY",
         passive={"StatsFunctorContext": "OnStatusRemoved", "Conditions": "StatusId('PRONE')",
                  "StatsFunctors": "RestoreResource(SELF,Movement,50%,0)"},
         desc="Getting up from Prone doesn't cost you any movement."),
    dict(id="CubNip", name="Cub Nip", slot="Jaws", creatures=["Owlbear_Cub"], tag="MONSTROSITY", die="1d6", dmg="Piercing",
         rider=(SAVE_STR, "Force(1.5)", "The target makes a Strength save or is shoved 1.5m away.")),
    dict(id="WorgBite", name="Worg Bite", slot="Jaws", creatures=["Worg"], tag="MONSTROSITY", die="1d6", dmg="Piercing",
         rider=(SAVE_CON, "ApplyStatus(BLEEDING,100,1)", "The target makes a Constitution save or starts Bleeding.")),
    dict(id="WorgSenses", name="Worg Senses", slot="Senses", creatures=["Worg"], tag="MONSTROSITY",
         boosts=f"IF({DARK.format('Target')}):RollBonus(Attack,1);IF({DARK.format('Source')}):Advantage(Skill,Perception)",
         desc="A night hunter's senses: +1 to attack rolls against Lightly or Heavily Obscured creatures, and Advantage "
              "on Perception checks while you're in the dark."),
    dict(id="RunDown", name="Run Down", slot="Legs", creatures=["Worg"], tag="MONSTROSITY",
         passive={"Properties": "OncePerTurn", "StatsFunctorContext": "OnDamage",
                  "Conditions": "IsMeleeAttack() and HasDamageEffectFlag(DamageFlags.Hit)",
                  "StatsFunctors": "ApplyStatus(SELF,SW_RUN_DOWN,100,1)"},
         desc="After you hit with a melee attack you gain 3m of movement this turn."),
    dict(id="Hooks", name="Hooks", slot="Claws", creatures=["HookHorror"], tag="MONSTROSITY", die="1d8", dmg="Piercing",
         rider=(SAVE_STR, "ApplyStatus(SW_HOOKED,100,0)",
                "The target makes a Strength save or is pulled 1.5m towards you and knocked Prone.")),
    dict(id="Echolocation", name="Echolocation", slot="Senses", creatures=["HookHorror"], tag="MONSTROSITY",
         boosts=BLINDSIGHT, sight=3, desc="Blindsight 3m: you can't be Blinded, and " + REVEAL.format(3) + "."),
    dict(id="HookShell", name="Hook Horror Shell", slot="Hide", creatures=["HookHorror"], tag="MONSTROSITY",
         boosts="Resistance(Piercing,Resistant)", desc="You resist Piercing damage."),
    # the bulette and the displacer beast were normal trophies until the boss upgrade (2026-12-13).
    # oldpick keeps their SW_Start_ passives around for saves that picked them at a level-up
    dict(id="DeadlyLeap", name="Deadly Leap", slot="Legs", creatures=["Bulette"], tag="MONSTROSITY", boss=True, oldpick=True,
         spell="Projectile_SW_DeadlyLeap",
         desc="You gain Deadly Leap: once per short rest, leap up to 9m as a bonus action. Enemies within 3m of where you "
              "land take 2d8 bludgeoning damage and are knocked Prone, or half the damage and stay up on a Dexterity save."),
    dict(id="BulettePlates", name="Bulette Plates", slot="Hide", creatures=["Bulette"], tag="MONSTROSITY", boss=True, oldpick=True,
         boosts="AC(2)", desc="+2 Armour Class. Stacks with armour."),
    # blind fighting's boosts already make you immune to Blinded, so the boss bump is the perception
    dict(id="Tremorsense", name="Tremorsense", slot="Senses", creatures=["Bulette"], tag="MONSTROSITY", boss=True, oldpick=True,
         boosts=BLINDSIGHT + ";" + NO_SURPRISE + ";Advantage(Skill,Perception)", sight=3,
         desc="You feel movement through the ground: you can't be Blinded or Surprised and have Advantage on Perception "
              "checks. " + upfirst(REVEAL.format(3)) + "."),
    dict(id="BuletteBite", name="Bulette Bite", slot="Jaws", creatures=["Bulette"], tag="MONSTROSITY", boss=True, oldpick=True,
         die="1d10", dmg="Piercing", rider=PRONE_STR),
    dict(id="GoreCharge", name="Gore Charge", slot="Legs", creatures=["Minotaur"], tag="MONSTROSITY", spell="Rush_SW_GoreCharge",
         desc="You gain Gore Charge: rush up to 6m in a line and gore an enemy for 1d6 piercing. It makes a Strength save or "
              "is pushed 3m and knocked Prone."),
    dict(id="RecklessFury", name="Reckless Fury", slot="Heart", creatures=["Minotaur"], tag="MONSTROSITY",
         spell="Shout_SW_RecklessFury",
         desc="You gain Reckless Fury: as a bonus action, you have Advantage on attacks until your next turn, and attacks "
              "against you have Advantage too."),
    dict(id="LabyrinthSense", name="Labyrinth Sense", slot="Senses", creatures=["Minotaur"], tag="MONSTROSITY",
         boosts=NO_SURPRISE + ";Skill(Perception,2)",
         desc="You can't be Surprised and get +2 to Perception."),
    dict(id="Displacement", name="Displacement", slot="Hide", creatures=["DisplacerBeast"], tag="MONSTROSITY", boss=True, oldpick=True,
         passive={"StatsFunctorContext": "OnCombatStarted;OnTurn", "StatsFunctors": "ApplyStatus(SELF,SW_DISPLACED,100,2)"},
         desc="In combat, the first attack against you each round has Disadvantage."),
    dict(id="TentacleLash", name="Tentacle Lash", slot="Claws", creatures=["DisplacerBeast"], tag="MONSTROSITY", boss=True, oldpick=True,
         die="1d10", dmg="Bludgeoning", reach=3,
         rider=(SAVE_STR, "ApplyStatus(SW_LASHED,100,0)",
                "Reaches 3m. The target makes a Strength save or is shoved 3m away and knocked Prone.")),
    dict(id="DisplacementStrike", name="Displacement Strike", slot="Heart", creatures=["DisplacerBeast"], tag="MONSTROSITY",
         boss=True, oldpick=True, spell="Teleportation_SW_Displace",
         desc="You gain Displacement Strike: as a bonus action, teleport together with a creature within 3m to a spot up to "
              "18m away, leaving an illusory displacer beast behind for 3 turns that breaks on the first hit. The creature makes an Intelligence save "
              "and takes 3d8 psychic damage, half on a success."),
    dict(id="ShadowSight", name="Shadow Sight", slot="Senses", creatures=["Shadow_Mastiff"], tag="MONSTROSITY",
         boosts=SEE_DARK, desc="Superior darkvision: you can see in the dark up to 24m."),
    dict(id="ShadowFur", name="Shadow Fur", slot="Hide", creatures=["Shadow_Mastiff"], tag="MONSTROSITY",
         boosts="Resistance(Necrotic,Resistant)", desc="You resist Necrotic damage."),
    dict(id="ShadowBlend", name="Shadow Blend", slot="Heart", creatures=["Shadow_Mastiff"], tag="MONSTROSITY",
         spell="Shout_SW_ShadowBlend",
         desc="You gain Shadow Blend: as a bonus action, become Invisible while you stay in darkness, until you attack."),
    dict(id="ShadowBite", name="Shadow Bite", slot="Jaws", creatures=["Shadow_Mastiff"], tag="MONSTROSITY", die="1d6", dmg="Piercing",
         rider=("not SavingThrow(Ability.Wisdom, SourceSpellDC(), AdvantageOnFrightened(), DisadvantageOnFrightened())",
                "ApplyStatus(FRIGHTENED,100,1)", "The target makes a Wisdom save or is Frightened.")),
    dict(id="Disguise", name="Disguise", slot="Heart", creatures=["Mimic"], tag="MONSTROSITY", spell="Shout_SW_Disguise",
         desc="You gain Disguise: pass for a chest like a mimic. You're Invisible until you attack or cast a spell, and the "
              "first attack out of it deals an extra 2d6."),
    dict(id="AcidMaw", name="Acid Maw", slot="Jaws", creatures=["Mimic"], tag="MONSTROSITY", die="1d6", dmg="Piercing",
         rider=(SAVE_CON, extra("1d4", "Acid"), "The target makes a Constitution save or takes an extra 1d4 acid damage.")),
    dict(id="StickySkin", name="Sticky Skin", slot="Hide", creatures=["Mimic"], tag="MONSTROSITY",
         passive={"Properties": "OncePerTurn", "StatsFunctorContext": "OnDamaged", "Conditions": "IsMeleeAttack()",
                  # SELF is the attacker here. the save goes in the passive: a status on the attacker would roll
                  # against the attacker's own DC, context.Target is still the owner here
                  "StatsFunctors": "IF(not SavingThrow(Ability.Strength,SourceSpellDC(10,context.Target),false,false,"
                                   "context.Source)):ApplyStatus(SELF,DISARM,100,1)"},
         desc="Once per turn, when a melee attack hits you, the attacker makes a Strength save or drops its weapon."),
    dict(id="SpellSnack", name="Spell Snack", slot="Heart", creatures=["Gremishka"], tag="MONSTROSITY",
         passive={"Properties": "OncePerTurn", "StatsFunctorContext": "OnDamaged",
                  "Conditions": "IsSpell() and Enemy() and HasActionResource('SW_HeartCharge',1,0,false,false,context.Target)",
                  "StatsFunctors": ";".join(f"IF(SpellPowerLevelEqualTo({level})):ApplyStatus(SW_SPELL_SNACK_{level},100,-1)"
                                            for level in range(1, 10))},
         desc="Once per short rest, when an enemy's spell damages you, you gain temporary hit points equal to 3 times its level."),
    dict(id="ArcaneHide", name="Arcane Hide", slot="Hide", creatures=["Gremishka"], tag="MONSTROSITY",
         boosts="Resistance(Force,Resistant)", desc="You resist Force damage."),
    dict(id="RaptorBite", name="Raptor Bite", slot="Jaws", creatures=["Alioramus"], tag="BEAST", die="1d6", dmg="Piercing",
         rider=(f"{CAN_BLEED} and {SAVE_CON}", "ApplyStatus(SW_GAPING_WOUND,100,3)",
                "The target makes a Constitution save or gets a Gaping Wound for 3 turns: 1d4 slashing at the start of each "
                "of its turns, and healing doesn't close it. It counts as Bleeding.")),
    dict(id="RaptorSprint", name="Raptor Sprint", slot="Legs", creatures=["Alioramus"], tag="BEAST",
         boosts=FASTER, desc="Your movement speed increases by 3m."),
    dict(id="VenomSpit", name="Venom Spit", slot="Heart", creatures=["Dilophosaurus"], tag="BEAST",
         spell="Projectile_SW_VenomSpit",
         desc="You gain Venom Spit: spit at a creature within 6m. It makes a Constitution save or is Blinded for 1 turn."),
    dict(id="AmbushEyes", name="Ambush Eyes", slot="Senses", creatures=["Dilophosaurus"], tag="BEAST",
         boosts="Initiative(2)", desc="+2 to Initiative."),
    dict(id="AcidProofHide", name="Acid-Proof Hide", slot="Hide", creatures=["Dilophosaurus"], tag="BEAST",
         boosts="Resistance(Acid,Resistant)", desc="You resist Acid damage."),
    # stage 4b, fiends
    dict(id="MerregonMail", name="Merregon Mail", slot="Hide", creatures=["Merregon"], tag="FIEND",
         boosts="AC(1);Resistance(Fire,Resistant)", desc="+1 Armour Class. Stacks with armour. You also resist Fire damage."),
    dict(id="FacelessGuard", name="Faceless Guard", slot="Heart", creatures=["Merregon"], tag="FIEND",
         interrupt="Interrupt_SW_FacelessGuard",
         desc="Once per short rest, as a reaction when an enemy attacks an ally next to you, you put yourself in the way: "
              "the attack has Disadvantage."),
    # bosses: one worn at a time, two with Apex Predator (11)
    dict(id="BroodMother", name="Brood Mother", slot="Heart", creatures=["Spider_Phase_Queen"], tag="BEAST", boss=True,
         spell="Shout_SW_BroodMother",
         desc="You gain Brood Mother: call 2 spiderlings to fight for you for 3 turns, once per short rest."),
    dict(id="EtherealStride", name="Ethereal Stride", slot="Legs", creatures=["Spider_Phase_Queen"], tag="BEAST", boss=True,
         spell="Target_SW_EtherealStride", boosts="ActionResource(SW_EtherealStride,2,0)",
         desc="You gain Ethereal Stride: Phase Step twice per short rest."),
    dict(id="MatriarchCarapace", name="Matriarch Carapace", slot="Hide", creatures=["Spider_Phase_Queen"], tag="BEAST", boss=True,
         boosts="AC(2)", desc="+2 Armour Class. Stacks with armour."),
    dict(id="MatriarchTalons", name="Matriarch Talons", slot="Claws", creatures=["FOR_Owlbear"], tag="MONSTROSITY", boss=True,
         die="1d12", dmg="Slashing",
         rider=(SAVE_CON, "ApplyStatus(SW_TALONS_REND,100,1)",
                "The target makes a Constitution save or starts Bleeding for 2 turns and is knocked Prone.")),
    dict(id="ThickPlumage", name="Thick Plumage", slot="Hide", creatures=["FOR_Owlbear"], tag="MONSTROSITY", boss=True,
         boosts="AC(2)", desc="+2 Armour Class. Stacks with armour."),
    # new bosses (2026-12-13). their bodies give only these, see BOSS_ONLY
    dict(id="FrenzyMusk", name="Frenzy Musk", slot="Heart", creatures=["WYR_Alioramus_Female"], tag="BEAST", boss=True,
         spell="Shout_SW_FrenzyMusk",
         desc="You gain Frenzy Musk: as a bonus action, you resist all damage except Psychic for 2 turns. Once per short rest."),
    dict(id="ColossaPounce", name="Colossa Pounce", slot="Legs", creatures=["WYR_Alioramus_Female"], tag="BEAST", boss=True,
         spell="Projectile_SW_ColossaPounce", boosts="ActionResource(SW_ColossaPounce,2,0)",
         desc="You gain Colossa Pounce: twice per short rest, leap up to 6m onto a target as a bonus action. Enemies within "
              "3m of where you land make a Strength save or are knocked Prone."),
    dict(id="ColossaBite", name="Colossa Bite", slot="Jaws", creatures=["WYR_Alioramus_Female"], tag="BEAST", boss=True,
         die="1d8", dmg="Piercing",
         rider=(SAVE_STR, "ApplyStatus(SW_COLOSSA_BITTEN,100,0)",
                "The target makes a Strength save or is knocked Prone and loses 3m of movement.")),
    dict(id="ColossaScales", name="Colossa Scales", slot="Hide", creatures=["WYR_Alioramus_Female"], tag="BEAST", boss=True,
         boosts="DamageReduction(All,Flat,2)", desc="Damage you take is reduced by 2."),
    dict(id="MammonsHold", name="Mammon's Hold", slot="Heart", creatures=["LOW_DevilsFee_Minotaur"], tag="MONSTROSITY",
         boss=True, spell="Target_SW_MammonsHold",
         desc="You gain Mammon's Hold: touch a creature next to you. It makes a Constitution save or turns to gold for 1 "
              "turn: it can't move or act and resists all damage. Once per short rest."),
    dict(id="GildedCharge", name="Gilded Charge", slot="Legs", creatures=["LOW_DevilsFee_Minotaur"], tag="MONSTROSITY",
         boss=True, spell="Rush_SW_GildedCharge", boosts="ActionResource(SW_GildedCharge,2,0)",
         desc="You gain Gilded Charge: twice per short rest, charge up to 9m in a line, goring everyone in the way for 2d8 "
              "piercing. Each one hit makes a Strength save or is pushed 3m and knocked Prone."),
    dict(id="GildedHorns", name="Gilded Horns", slot="Claws", creatures=["LOW_DevilsFee_Minotaur"], tag="MONSTROSITY",
         boss=True, die="1d12", dmg="Piercing",
         rider=(SAVE_STR, "ApplyStatus(SW_GORED,100,0)",
                "The target makes a Strength save or is pushed 3m and knocked Prone.")),
    dict(id="GoldenHide", name="Golden Hide", slot="Hide", creatures=["LOW_DevilsFee_Minotaur"], tag="MONSTROSITY", boss=True,
         boosts="AC(2)", desc="+2 Armour Class. Stacks with armour."),
    # extra encounters plus. only a stats name here, so nothing breaks without that mod
    dict(id="AncientHooks", name="Ancient Hooks", slot="Claws", creatures=["HookHorror_boss"], tag="MONSTROSITY", boss=True,
         die="1d12", dmg="Piercing",
         rider=(SAVE_STR, "ApplyStatus(SW_HOOKED,100,0)",
                "The target makes a Strength save or is pulled 1.5m towards you and knocked Prone.")),
    dict(id="AncientShell", name="Ancient Shell", slot="Hide", creatures=["HookHorror_boss"], tag="MONSTROSITY", boss=True,
         boosts="AC(2)", desc="+2 Armour Class. Stacks with armour."),
    # the blindsight tag has no range of its own, the 6m is the darkvision floor that comes with it
    dict(id="DeepEcho", name="Deep Echo", slot="Senses", creatures=["HookHorror_boss"], tag="MONSTROSITY", boss=True,
         boosts="Tag(BLINDSIGHT);StatusImmunity(SG_Blinded);DarkvisionRangeMin(6)", sight=6,
         desc="Blindsight 6m: you can't be Blinded, you see in the dark up to 6m, and " + REVEAL.format(6) + "."),
    dict(id="CavernLeap", name="Cavern Leap", slot="Legs", creatures=["HookHorror_boss"], tag="MONSTROSITY", boss=True,
         spell="Projectile_SW_CavernLeap", boosts="ActionResource(SW_CavernLeap,2,0)",
         desc="You gain Cavern Leap: twice per short rest, jump up to 9m as a bonus action."),
    dict(id="ShadowVeil", name="Shadow Veil", slot="Hide", creatures=["Shadow_Mastiff_Alpha"], tag="MONSTROSITY", boss=True,
         # same trigger as the mastiff's own Shadow Veil, plus turn start and wearing it so it isn't missed
         passive={"StatsFunctorContext": "OnCreate;OnObscurityChanged;OnMovedDistance;OnTurn",
                  "Conditions": "not HasObscuredState(ObscuredState.Clear,context.Source) and "
                                "not HasStatus('SW_SHADOW_VEIL',context.Source)",
                  "StatsFunctors": "ApplyStatus(SELF,SW_SHADOW_VEIL,100,-1)"},
         desc="While you're Lightly or Heavily Obscured you resist Bludgeoning, Piercing and Slashing damage."),
    dict(id="ShadowyRetreat", name="Shadowy Retreat", slot="Legs", creatures=["Shadow_Mastiff_Alpha"], tag="MONSTROSITY",
         boss=True, spell="Shout_SW_ShadowyRetreat", boosts="ActionResource(SW_ShadowyRetreat,2,0)",
         desc="You gain Shadowy Retreat: twice per short rest, while Lightly or Heavily Obscured, Disengage as a bonus "
              "action and turn Invisible until you attack or cast a spell."),
    # aberrations (2026-12-16, the designer's new rule: out only if humanoid-shaped and it talks)
    dict(id="Phantasms", name="Phantasms", slot="Heart", creatures=["Cloaker"], tag="ABERRATION", spell="Shout_SW_Phantasms",
         desc="You gain Phantasms: as a bonus action, two illusory copies of you appear, like Mirror Image. Each one "
              "gives +3 Armour Class and pops when an attack misses you."),
    dict(id="EngulfingBite", name="Engulfing Bite", slot="Jaws", creatures=["Cloaker"], tag="ABERRATION",
         die="1d6", dmg="Piercing",
         rider=(SAVE_CON, "ApplyStatus(BLINDED,100,1)",
                "The target makes a Constitution save or is Blinded until the end of its next turn.")),
    dict(id="DevourIntellect", name="Devour Intellect", slot="Heart", creatures=["IntellectDevourer"], tag="ABERRATION",
         spell="Target_SW_DevourIntellect",
         desc="You gain Devour Intellect: touch a creature next to you. It makes an Intelligence save or is Stunned for 1 turn."),
    dict(id="BrainCarapace", name="Brain Carapace", slot="Hide", creatures=["IntellectDevourer"], tag="ABERRATION",
         boosts="Resistance(Psychic,Resistant)", desc="You resist Psychic damage."),
    # meenlock, the designer's pick even though it's fey. its own claw paralyses for 2 turns, toned down to
    # Frightened, which in BG3 already stops movement. that's the "frozen" part
    dict(id="MeenlockClaws", name="Meenlock Claws", slot="Claws", creatures=["Meenlock"], tag="FEY",
         die="1d8", dmg="Slashing",
         rider=("not SavingThrow(Ability.Constitution, SourceSpellDC(), AdvantageOnFrightened(), DisadvantageOnFrightened())",
                "ApplyStatus(FRIGHTENED,100,1)", "The target makes a Constitution save or is Frightened for 1 turn, frozen in place.")),
    dict(id="ShadowTeleport", name="Shadow Teleport", slot="Heart", creatures=["Meenlock"], tag="FEY",
         spell="Target_SW_ShadowTeleport",
         desc="You gain Shadow Teleport: as a bonus action, teleport up to 16m to a spot that's Lightly or Heavily Obscured."),
    # spectators: boss, the two stat blocks are the underdark one and the iron flask one
    dict(id="EyeRay", name="Eye Ray", slot="Heart", creatures=["Spectator", "Spectator_Strong"], tag="ABERRATION", boss=True,
         spell="Target_SW_EyeRay",
         desc="You gain Eye Ray: an action, one ray at a creature within 18m. Paralyzing Ray: Constitution save or "
              "Paralyzed for 1 turn. Fear Ray: Wisdom save or Frightened for 2 turns. Wounding Ray: 3d10 necrotic "
              "damage, half on a Constitution save."),
    dict(id="GazingBite", name="Gazing Bite", slot="Jaws", creatures=["Spectator", "Spectator_Strong"], tag="ABERRATION",
         boss=True, die="1d8", dmg="Piercing",
         rider=(None, "ApplyStatus(SW_GAZED,100,2)",
                "The target has Disadvantage on saving throws against you until the end of your next turn.")),
    # the tags only cover saves written with AdvantageOnFrightened/Paralyzed. everything else (all stuns, hold
    # person) gets its second roll from Server.lua
    dict(id="Paranoia", name="Paranoia", slot="Senses", creatures=["Spectator", "Spectator_Strong"], tag="ABERRATION",
         boss=True, boosts=NO_SURPRISE + ";Tag(FRIGHTENED_ADV);Tag(PARALYZED_ADV)",
         desc="You can't be Surprised, and you have Advantage on saves against being Stunned, Paralyzed or "
              "Frightened."),
    # qudenos, Kith'rak Voss's dragon at the act 1 chokepoint. no stats of his own, he's the plain adult red
    dict(id="RedTalon", name="Red Talon", slot="Claws", creatures=["Dragon_AdultRed"], tag="DRAGON", boss=True,
         die="1d12", dmg="Slashing", boosts="Advantage(Skill,SleightOfHand)",
         also="While you wear it you have Advantage on Sleight of Hand checks: a dragon knows gold.",
         rider=(SAVE_DEX, "ApplyStatus(BURNING,100,1)", "The target makes a Dexterity save or catches fire.")),
    dict(id="RedScales", name="Red Scales", slot="Hide", creatures=["Dragon_AdultRed"], tag="DRAGON", boss=True,
         boosts="Resistance(Fire,Resistant)",
         passive={"StatsFunctorContext": "OnDamaged", "Conditions": "IsMeleeAttack() and not IsRedirectedDamage()",
                  "StatsFunctors": "DealDamage(SWAP,1d6,Fire,Magical)"},
         desc="You resist Fire damage. When a melee attack hits you, the attacker takes 1d6 fire damage."),
    dict(id="DreadSense", name="Dread Sense", slot="Senses", creatures=["Dragon_AdultRed"], tag="DRAGON", boss=True,
         boosts="IF(HasStatus('SG_Frightened',context.Target) and not DistanceToTargetGreaterThan(9)):Advantage(AttackRoll)",
         desc="You have Advantage on attack rolls against Frightened creatures within 9m."),
    dict(id="FireBreath", name="Fire Breath", slot="Heart", creatures=["Dragon_AdultRed"], tag="DRAGON", boss=True,
         spell="Zone_SW_FireBreath",
         desc="You gain Fire Breath: breathe fire in a 9m cone. Everything in it takes 6d6 fire damage, half on a "
              "Dexterity save."),
]

# boss bodies that inherit from a plain trophy creature but should only give their own trophies.
# the matriarch and the mother owlbear still give the plain ones too
BOSS_ONLY = ["WYR_Alioramus_Female", "LOW_DevilsFee_Minotaur", "HookHorror_boss", "Shadow_Mastiff_Alpha"]

# trophy icons are picked per name in tools/trophy_icons.json (all checked against the game's tooltip icons)
ICONS = json.load(open(os.path.join(os.path.dirname(__file__), "trophy_icons.json"), encoding="utf-8"))
SLOT_ICONS = {"Claws": "Action_Bear_Claws", "Jaws": "Action_Wolf_Bite", "Hide": "Spell_Abjuration_Stoneskin",
              "Senses": "PassiveFeature_Darkvision", "Legs": "Action_Jump", "Heart": "Spell_Conjuration_MistyStep"}
for trophy in TROPHIES:
    trophy["icon"] = ICONS.get(trophy["name"], SLOT_ICONS[trophy["slot"]])

# looks and sounds, all lifted from the vanilla spell named next to each. a creature's own animation
# T-poses on a humanoid, so the animation comes from something a player rig can play
UNARMED_ANIM = ("8b8bb757-21ce-4e02-a2f3-97d55cf2f90b,,;6606c30b-be1c-4f17-ae6b-1a591c80b18c,366693ee-d97f-4294-a4dd-"
                "a2145ddc4e6a,9f2d32b9-529a-4b75-b3df-6e1ae1395280;f4ac302b-1569-404f-bd52-1fe443e265df,479ee5da-2967-41e1-"
                "b7d1-a94e864a5f25,79323098-edb3-4993-ba50-9b5f705e9878;e8a5c57f-855b-4227-acaa-11e8ce8d7d64,b5cb923d-0c08-"
                "4c20-89a9-44b9bf98c6cb,6282d127-0c06-4365-9d53-6f32ef350127;7bb52cd4-0b1c-4926-9165-fa92b75876a3,,;2b81c18b-"
                "9698-4262-a623-932c2bb1296d,ecbf9949-3b33-432c-b735-e47aaed0924a,e71a7c08-fdc1-4a0b-9a90-1c793c58553c;"
                "0b07883a-08b8-43b6-ac18-84dc9e84ff50,,;,,;,,")
RAGE_ANIM = ("50e7cd15-5b95-47e9-b6f8-ed7900d23d9d,,;,,;289b4f53-3ca5-4dff-a1d4-e84a84a283f0,,;772a34bf-06c1-43ee-ae7b-"
             "1a1ffd3fef9e,,;03239618-40c7-47ab-a7b4-d2e0b111e5f7,,;,,;bc09e561-370b-4307-88d7-6462b6fbabec,,;,,;,,")
JUMP_ANIM = ("b6bebde2-ecff-4df6-9d24-cd9fabb9fe79,,;,,;f49c1788-7819-481f-9b83-2344d708e682,,;8ee67630-f1c7-441d-aaf6-"
             "fa4633c890da,,;f8fe2e89-2313-48f7-963c-0907b6306fd1,,;,,;5abe3725-c152-42de-98c8-0dbf872e1ff2,,;,,;,,")
# werewolf claw swipe on the unarmed swing
CLAW_FX = {"SpellAnimation": UNARMED_ANIM, "PrepareSound": "CrSpell_Prepare_Claw", "CastSound": "CrSpell_Cast_Claw",
           "TargetSound": "CrSpell_Impact_Claw", "CastEffect": "a37d8fbb-f762-45bf-b335-be9c120ecd72",
           "TargetEffect": "5b143818-1f79-47e2-b5ad-a39e97ce83c1"}
# Astarion's bite lunge and sounds, the blood spray of Target_Bite_Vampire. his blue vampire flash is left out.
# unarmed attacks turn blood off, so the flags are the beast bite's
BITE_FX = {"SpellAnimation": "f13da615-33ae-412e-8314-4ac4fc560dbf,,;0b0775f0-96b0-4f8e-994d-5bfbae3ec0f0,,;01fe9641-"
           "f630-4ed2-8035-1186dc7a5803,,;e6643712-8521-4c83-b518-1a10d61da4ef,,;f28943e2-f5e6-4133-80ef-8c7c4f628920,,;"
           "1c693368-c595-46bd-b8c5-e406f9486ef8,,;a6ff21b9-291e-44c8-bf87-8de3703c5e97,,;,,;,,",
           "CastSound": "Action_Cast_VampireBite", "TargetSound": "Action_Impact_VampireBite",
           "HitEffect": "9c7a8a0e-62d7-4de1-a279-7aa4bfc40bbd", "SpellFlags": "IsAttack;IsMelee;IsHarmful"}
FX = {
    # Target_Help's bend over the body with the bonesaw surgeon's sounds and Orin's blood swipe glow. help's own
    # gold sparkle and the bonesaw's purple slash both looked like magic
    "Target_SW_Harvest": {"CastSound": "CrSpell_Cast_Surgeon_BloodyBonesaw", "TargetSound": "CrSpell_Impact_Surgeon_BloodyBonesaw",
                          "PrepareEffect": "", "TargetEffect": "8658b1db-ab97-4396-9730-f9437c2f27b6"},
    # howls: barbarian rage pose, the wolf and shadow mastiff keep their own howl and effects
    "Shout_SW_PackHowl": {"SpellAnimation": RAGE_ANIM},
    "Shout_SW_AlphaHowl": {"SpellAnimation": RAGE_ANIM},
    "Shout_SW_Hibernate": {"TargetSound": "Action_Impact_Rage_Bear"},
    "Shout_SW_RecklessFury": {"SpellAnimation": RAGE_ANIM},
    "Target_SW_Maul": {**CLAW_FX, "CastEffect": "880f2fcb-9d82-47a3-b028-c257a39a9d38",
                       "TargetEffect": "3c1857a6-5d61-4da3-8ec3-f8feb5096357"},
    # owlbear claw sounds on the shove pose
    "Target_SW_RendingHug": {"SpellAnimation": "0319ca29-4024-4649-9278-3c1f20c5f023,,;a71e11ca-95ab-463d-a4bf-"
                             "fe8094126b61,,;352c3a89-f99c-4472-8424-58c0ffb15e55,,;a57fc614-ed20-4574-936b-bdcc6cebd36a,,;"
                             "b24b3f23-6d3a-43ce-ae3a-abfb44d26082,,;200ab854-a989-4a6a-8ac9-4b20aecaccda,,;eadedcce-d01b-"
                             "4fbb-a1ae-d218f13aa5d6,,;,,;,,", "Sheathing": "Sheathed"},
    # dragonborn breath pose, the dilophosaurus spit projectile stays
    "Projectile_SW_VenomSpit": {"SpellAnimation": "ce0aa392-7d13-45a2-8a59-e6786830265d,,;,,;bd10df60-20c2-4711-a1b0-"
                                "cef708fa0f11,bd10df60-20c2-4711-a1b0-cef708fa0f11,bd10df60-20c2-4711-a1b0-cef708fa0f11;"
                                "af7ebc22-2ad5-4a39-ad4f-4e93e45f88c1,,;4354d3c1-ffc2-4da2-9840-d8c5f0932cbf,,;,,;"
                                "c6951776-8830-4d97-9286-35899fe08d0b,,;,,;,,"},
    "Projectile_SW_Distract": {"CastSound": "CrSpell_Cast_Raven_BadOmen", "TargetSound": "CrSpell_Impact_RendVision"},
    # trail and impact of the vanilla boar and minotaur charges
    "Rush_SW_BoarCharge": {"PrepareEffect": "b54ff1fa-121d-474b-bb07-1f63833e6442",
                           "CastEffect": "d6670f85-9ff9-4d7a-9168-8acd1987608e", "HitEffect": "15b5d050-845f-4b94-bf57-98891bcf8e8e"},
    "Rush_SW_GoreCharge": {"CastEffect": "2e90bb3a-daae-4157-b531-de1c71774c98", "HitEffect": "9a19e7d0-92e8-4a40-909c-10b657135051",
                           "TargetSound": "CrSpell_Impact_Gore"},
    "Projectile_SW_Scuttle": {"CastEffect": "a398baac-4b66-4410-82fd-45b2007ff510"},
    "Projectile_SW_Dive": {"CastSound": "CrSpell_Cast_GiantEagle_Fly", "PrepareEffect": "e10fa2ab-984e-4ab7-b756-4982dfca4018"},
    "Projectile_SW_DeadlyLeap": {"SpellAnimation": JUMP_ANIM},
    "Target_SW_Bite_EngulfingBite": {"CastSound": "CrSpell_Cast_Cloaker_Bite", "TargetSound": "CrSpell_Impact_Cloaker_Bite"},
    # wolf totem rage
    "Shout_SW_BecomeTheBeast": {"SpellAnimation": RAGE_ANIM, "CastSound": "Action_Cast_Rage", "TargetSound": "Action_Impact_Rage_Wolf",
                                "PrepareEffect": "697f12ee-1d9a-4bf1-a8e5-62e74081e72e",
                                "CastEffect": "6a85837f-83cd-4aa7-964e-3aa9fbef5d9f", "SpellSoundMagnitude": "Big"},
}

copies = {}  # spells that are another spell with a new name and icon (Rothe Charge), for the duplicate check
def entry(name, entry_type, fields, using=None):
    if using and set(fields) <= {"DisplayName", "Description", "Icon"}:
        copies[name] = using
    if name.startswith("Target_SW_Claws_"):
        fields = {**CLAW_FX, **fields}
    elif name.startswith("Target_SW_Bite_"):
        fields = {**BITE_FX, **fields}
    fields = {**fields, **FX.get(name, {})}
    block = f'new entry "{name}"\ntype "{entry_type}"\n'
    if using:
        block += f'using "{using}"\n'
    for field, value in fields.items():
        block += f'data "{field}" "{value}"\n'
    return block + "\n"

passives, targets, shouts, projectiles, rushes, statuses, interrupts, teleports, zones = [], [], [], [], [], [], [], [], []

def tally(damage_type):
    return "".join(f";IF(HasPassive('SW_Tally_{tier}',context.Source)):DealDamage({tier},{damage_type},Magical)"
                   for tier in (1, 2, 3))

PREDATOR = "HasPassive('SW_PerfectPredator',context.Source)"
MONK_DEX = "HasPassive('MartialArts_DextrousUnarmedAttacks',context.Source)"
HEART_LINE = "Uses a Heart charge: 1 per short rest, 2 from level 7, 3 from 11, 4 from 15."
BEAST = "HasStatus('SW_BEAST',context.Source)"
FREE_HAND = ("(not WieldingWeapon('Melee',false,false,context.Source) or (IsOffHandSlotEmpty(context.Source) "
             "and not WieldingWeapon('Twohanded',false,false,context.Source)))")

def bigger(sides):
    return min(sides + 2, 12)

# the trophy's die in four flavours: Become the Beast adds a die, Perfect Predator steps it up one size.
# done in stats rather than Lua so the hit needs no guessing which damage event is the dice one
def trophy_damage(die, damage_type, modifier="+UnarmedMeleeAbilityModifier", only=None):
    size = int(die.split("d")[1])
    parts = []
    for predator in (False, True):
        if predator and size == 12:
            continue
        for beast in (False, True):
            conditions = [only] if only else []
            if size < 12:
                conditions.append(PREDATOR if predator else f"not {PREDATOR}")
            conditions.append(BEAST if beast else f"not {BEAST}")
            dice, sides = (2 if beast else 1), (bigger(size) if predator else size)
            parts.append(f"IF({' and '.join(conditions)}):DealDamage({dice}d{sides}{modifier},{damage_type},Magical)")
    return ";".join(parts)

# popup line for claws/jaws, e.g. "1d8 slashing, Str save or shoved 3m away"
SAVE_SHORT = {"Strength": "Str", "Constitution": "Con", "Dexterity": "Dex", "Wisdom": "Wis"}
def hit_line(trophy):
    line = re.sub(r"The target makes a (\w+) save or (is |starts )?",
                  lambda match: SAVE_SHORT[match.group(1)] + " save or ", trophy["rider"][2]).rstrip(".")
    if line[:3] not in SAVE_SHORT.values():
        line = line[0].lower() + line[1:]
    plus = " + unarmed" if trophy["slot"] == "Claws" else ""
    if "bonus" in trophy:
        plus += " " + trophy["bonus"][3]
    return f"{trophy['die']} {trophy['dmg'].lower()}{plus}, {line}"

for trophy in TROPHIES:
    desc = trophy.get("desc", "")
    boosts = trophy.get("boosts", "")
    extra_fields = {}
    if trophy["slot"] in ("Claws", "Jaws"):
        rider_cond, rider_effect, rider_text = trophy["rider"]
        trophy["hit"] = text("T" + trophy["id"] + ":hit", hit_line(trophy)).split(";")[0]
        rider_text += " " + ONE_RIDER
        if "bonus" in trophy:
            rider_text = trophy["bonus"][2] + " " + rider_text
        spell_id = ("Target_SW_Claws_" if trophy["slot"] == "Claws" else "Target_SW_Bite_") + trophy["id"]
        # the roll is an unarmed one, so Str. top it up to Dex for this spell only (vanilla Rend the Blasphemous does
        # the same). a monk's martial arts already rolls with Dex, MonkWeaponAttackOverride itself leaked to staves
        boosts = (f"UnlockSpell({spell_id});IF(SpellId('{spell_id}') and not {MONK_DEX}):"
                  f"RollBonus(Attack,max(0,DexterityModifier-StrengthModifier))")
        if trophy.get("boosts"):
            boosts += ";" + trophy["boosts"]
        if trophy["slot"] == "Claws":
            # the die sits on top of the game's own UnarmedDamage, so whatever boosts unarmed attacks (Iron Fist,
            # CharacterUnarmedDamage gloves, tavern brawler) boosts claws too. UnarmedDamage is 1 + Str but never
            # under 1, so the top-up is Dex minus whatever Str it already counted (a flat 0 when Str is better)
            hit_damage = f"DealDamage({trophy['die']},{trophy['dmg']});DealDamage(UnarmedDamage,{trophy['dmg']})"
            dex_topup = "max(0,DexterityModifier-max(StrengthModifier,0))"
            success = (trophy_damage(trophy["die"], trophy["dmg"], "")
                       + f";DealDamage(UnarmedDamage,{trophy['dmg']},Magical)"
                       + f";IF(not {MONK_DEX}):DealDamage({dex_topup},{trophy['dmg']},Magical)")
            desc = (f"Claw an enemy for [1] on top of your unarmed strike damage. Claws are unarmed attacks, so gear "
                    f"and feats that boost unarmed attacks boost them too. Works with Extra Attack. Uses Strength or "
                    f"Dexterity, whichever is higher. Needs a free hand, and not while holding a shield. {rider_text}")
            # the designer's nerf: claws and a shield together got a ranger to AC 26. and a claw needs a hand to
            # swing it: two weapons or a two-hander means no claws
            fields = {"UseCosts": "ActionPoint:1", "RequirementConditions": f"not HasShieldEquipped(context.Source) and {FREE_HAND}"}
            if "reach" in trophy:
                fields["TargetRadius"] = str(trophy["reach"])
        else:
            modifier = "+max(StrengthModifier,DexterityModifier)"
            hit_damage = f"DealDamage({trophy['die']}{modifier},{trophy['dmg']})"
            success = trophy_damage(trophy["die"], trophy["dmg"], modifier)
            desc = (f"After you hit with a melee attack, you can bite as a bonus action for [1]. "
                    f"Uses Strength or Dexterity, whichever is higher. {rider_text}")
            fields = {"UseCosts": "BonusActionPoint:1", "RequirementConditions": "HasStatus('SW_JAWS_READY')",
                      "SpellProperties": "RemoveStatus(SELF,SW_JAWS_READY)"}
            extra_fields = {"StatsFunctorContext": "OnDamage",
                            "Conditions": f"IsMeleeAttack() and HasDamageEffectFlag(DamageFlags.Hit) and not SpellId('{spell_id}')",
                            "StatsFunctors": "ApplyStatus(SELF,SW_JAWS_READY,100,1)"}
        success += tally(trophy["dmg"])
        if "bonus" in trophy:
            success += f";IF({trophy['bonus'][0]}):{trophy['bonus'][1]}"
        rider_check = rider_free(trophy["slot"])
        success += (f";IF({rider_check} and {rider_cond}):{rider_effect}" if rider_cond
                    else f";IF({rider_check}):{rider_effect}")
        success += f";{RIDER_MARK}"
        targets.append(entry(spell_id, "SpellData", {
            "DisplayName": text(spell_id, trophy["name"]),
            "Description": text(spell_id + ":d", desc.replace("[1]", "[1] (magical)")),
            "DescriptionParams": hit_damage, "Icon": trophy["icon"], "SpellSuccess": success, "TooltipDamageList": hit_damage,
            "DamageType": trophy["dmg"], **fields}, using="Target_UnarmedAttack"))
        # the passive's text has no damage param, the hit line shows the die
        desc = (desc.replace("Claw an enemy for [1] on top of your unarmed strike damage. ",
                             "Your claws add their die on top of your unarmed strike damage. ")
                .replace(" for [1]", ""))
        if "also" in trophy:
            desc += " " + trophy["also"]
    elif "spell" in trophy:
        boosts = ";".join(part for part in (f"UnlockSpell({trophy['spell']})", boosts) if part)
    elif "interrupt" in trophy:
        boosts = f"UnlockInterrupt({trophy['interrupt']})"
    if trophy["slot"] == "Heart" and trophy.get("charge", True):
        boosts = ";".join(part for part in (boosts, "ActionResource(SW_HeartCharge,1,0)") if part)
        # charges scale with level now (Server.lua adds the extra ones), so every heart says it the same way
        desc = desc.replace(", once per short rest.", ".").replace(" Once per short rest.", "")
        if desc.startswith("Once per short rest, "):
            desc = desc[21].upper() + desc[22:]
        desc += " " + HEART_LINE
    extra_fields = {**extra_fields, **trophy.get("passive", {})}
    assert ("Tag(BLINDSIGHT)" in boosts) == ("sight" in trophy), \
        trophy["id"] + ": blindsight without a reveal aura, or the other way"
    if "sight" in trophy:
        trophy["aura"] = f"SW_BLINDSIGHT_{trophy['sight']}"
    if "aura" in trophy:
        # Lua puts it on when the trophy goes on and takes it off again. this is the backstop after a death or a rest
        assert not trophy.get("passive"), trophy["id"] + ": the aura backstop would replace its passive"
        extra_fields = {"StatsFunctorContext": "OnCreate;OnTurn;OnCombatStarted;OnShortRest;OnLongRest",
                        "Conditions": f"not HasStatus('{trophy['aura']}',context.Source)",
                        "StatsFunctors": f"ApplyStatus(SELF,{trophy['aura']},100,-1)"}
    if boosts.split(";")[0] == "AC(1)":
        boosts += f";IF({PREDATOR}):AC(1)"
        desc = desc.replace("+1 Armour Class.", "+1 Armour Class (+2 with Perfect Predator).")
    passives.append(entry("SW_T_" + trophy["id"], "PassiveData", {
        "DisplayName": text("T" + trophy["id"], trophy["name"]), "Description": text("T" + trophy["id"] + ":d", desc),
        "Icon": trophy["icon"], "Boosts": boosts, **extra_fields}))
    # picked at First Hunt or Hunter's Memory, Lua moves it into the rack
    if not trophy.get("boss") or trophy.get("oldpick"):
        passives.append(entry("SW_Start_" + trophy["id"], "PassiveData", {
            "DisplayName": text("S" + trophy["id"], trophy["name"]),
            "Description": text("S" + trophy["id"] + ":d",
                                f"Add {trophy['name']} to your trophy rack ({trophy['slot']}). {desc}"),
            "Icon": trophy["icon"], "Properties": "Highlighted"}))

statuses.append(entry("SW_JAWS_READY", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("jawsready", "Jaws Ready"),
    "Description": text("jawsready:d", "You hit in melee this turn and can bite as a bonus action."),
    "Icon": "Action_Wolf_InfectiousBite", "StackId": "SW_JAWS_READY"}))
statuses.append(entry("SW_RIDER_USED", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("riderused", "Trophy Effect Spent"),
    "Description": text("riderused:d", "Your claws, bites and Barbed Shots already carried an extra effect this turn."),
    "Icon": "PassiveFeature_SavageAttacks", "StackId": "SW_RIDER_USED",
    "StatusPropertyFlags": "DisableOverhead;DisableCombatlog"}))

# still warm: Lua puts one on for 3 turns after a fresh kill, for the slot that trophy went in. heart has no boost,
# Lua hands out the extra charge and takes it back if it wasn't used. IgnoreResting so a rest refill isn't docked
WARM = {
    "Claws": ("Your claws carry their extra effect on every hit.", ""),
    "Jaws": ("Your bites carry their extra effect on every hit.", ""),
    "Hide": ("+2 Armour Class.", "AC(2)"),
    "Legs": ("Your movement speed is doubled.", "ActionResourceMultiplier(Movement,200,0)"),
    # champion's Improved Critical
    "Senses": ("You score a critical hit on a 19 or 20.", "ReduceCriticalAttackThreshold(1)"),
    "Heart": ("One use of your Heart trophy without spending a charge.", ""),
}
for slot, (desc, boosts) in WARM.items():
    fields = {"StatusType": "BOOST", "DisplayName": text("warm", "Still Warm"),
              "Description": text("warm" + slot, desc), "Icon": "PassiveFeature_SavageAttacker",
              "StackId": "SW_WARM_" + slot.upper(), "StatusPropertyFlags": "IgnoreResting"}
    if boosts:
        fields["Boosts"] = boosts
    statuses.append(entry("SW_WARM_" + slot.upper(), "StatusData", fields))

# heart and legs spells
targets.append(entry("Target_SW_PhaseStep", "SpellData", {
    "DisplayName": text("phasestep", "Phase Step"),
    "Description": text("phasestep:d", "Blink through the Ethereal like a phase spider and reappear up to 9m away."),
    "Level": "0", "UseCosts": "BonusActionPoint:1;SW_HeartCharge:1", "Cooldown": "", "SpellStyleGroup": "Class"},
    using="Target_MistyStep"))
targets.append(entry("Target_SW_EtherealStride", "SpellData", {
    "DisplayName": text("etherealstride", "Ethereal Stride"),
    "Description": text("etherealstride:d", "Step through the Ethereal like the matriarch and reappear up to 9m away."),
    "Level": "0", "UseCosts": "BonusActionPoint:1;SW_EtherealStride:1", "Cooldown": "", "SpellStyleGroup": "Class"},
    using="Target_MistyStep"))
targets.append(entry("Target_SW_EttercapWeb", "SpellData", {
    "DisplayName": text("ettercapweb", "Ettercap Web"),
    "Description": text("ettercapweb:d", "Spray sticky webbing over an area, like the Web spell."),
    "Level": "0", "UseCosts": "ActionPoint:1;SW_HeartCharge:1", "Cooldown": "", "AreaRadius": "4",
    "SpellStyleGroup": "Class"}, using="Target_Web"))
projectiles.append(entry("Projectile_SW_Scuttle", "SpellData", {
    "DisplayName": text("scuttle", "Scuttle"),
    "Description": text("scuttle:d", "Leap like a giant spider, up to 9m, onto ledges and high ground."),
    "TargetRadius": "9", "UseCosts": "BonusActionPoint:1", "Icon": ICONS["Scuttle"]},
    using="Projectile_Jump"))

HEART = "SW_HeartCharge:1"
shouts.append(entry("Shout_SW_PackHowl", "SpellData", {
    "DisplayName": text("packhowl", "Pack Howl"),
    "Description": text("packhowl:d", "Howl to your allies within 9m: they add 1d4 to attack rolls for 2 turns."),
    "Icon": ICONS["Pack Howl"], "Level": "0", "AreaRadius": "9", "Cooldown": "", "UseCosts": "BonusActionPoint:1;" + HEART,
    "SpellProperties": "ApplyStatus(SW_PACK_HOWL,100,2)", "SpellStyleGroup": "Class"}, using="Shout_PackHowl_Wolf_Dire"))
statuses.append(entry("SW_PACK_HOWL", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("packhowl", "Pack Howl"),
    "Description": text("packhowlstatus:d", "+1d4 to attack rolls."), "Icon": ICONS["Pack Howl"],
    "StackId": "SW_PACK_HOWL", "Boosts": "RollBonus(Attack,1d4)"}))
shouts.append(entry("Shout_SW_AlphaHowl", "SpellData", {
    "DisplayName": text("alphahowl", "Alpha Howl"),
    "Description": text("alphahowl:d", "Enemies within 6m make a Wisdom save or are Frightened for 1 turn."),
    "Icon": ICONS["Alpha Howl"], "Level": "0", "AreaRadius": "6", "Cooldown": "", "UseCosts": "ActionPoint:1;" + HEART,
    "SpellRoll": "not SavingThrow(Ability.Wisdom, SourceSpellDC(), AdvantageOnFrightened(), DisadvantageOnFrightened())",
    "SpellSuccess": "ApplyStatus(FRIGHTENED,100,1)", "SpellStyleGroup": "Class"}, using="Shout_Terrifying_Howl"))
# Honey Feast, still under Hibernate's ids
shouts.append(entry("Shout_SW_Hibernate", "SpellData", {
    "DisplayName": text("hibernate", "Honey Feast"),
    "Description": text("hibernate:d", "Gorge on honey like a black bear: heal [1] and end Poisoned on yourself."),
    "DescriptionParams": "RegainHitPoints(1d10+ClassLevel(Ranger))",
    "Icon": ICONS["Honey Feast"], "Cooldown": "", "UseCosts": "BonusActionPoint:1;" + HEART,
    "SpellProperties": "RegainHitPoints(1d10+ClassLevel(Ranger));RemoveStatus(SG_Poisoned)"}, using="Shout_SecondWind"))
maul = "DealDamage(1d8+UnarmedMeleeAbilityModifier,Slashing,Magical)"
targets.append(entry("Target_SW_Maul", "SpellData", {
    "DisplayName": text("maul", "Maul"),
    "Description": text("maul:d", "Strike twice like a cave bear, [1] each. After the first hit the target makes a Strength "
                        "save or is knocked Prone."),
    "DescriptionParams": "DealDamage(1d8+UnarmedMeleeAbilityModifier,Slashing)",
    "TooltipDamageList": "DealDamage(1d8+UnarmedMeleeAbilityModifier,Slashing)",
    "Icon": ICONS["Maul"], "Cooldown": "", "UseCosts": "ActionPoint:1;" + HEART,
    "SpellSuccess": f"{maul};IF({NO_GUARD} and {SAVE_STR}):{KNOCK}; Cast2[{maul}]"}, using="Target_Multiattack_Bear"))
# the raven familiar's Bad Omen shot and its red omen embers on the target. its animation is for the raven rig,
# so the ranger gets the mockery gesture, and its gold prepare glow looked like a spell
projectiles.append(entry("Projectile_SW_Distract", "SpellData", {
    "DisplayName": text("distract", "Distract"),
    "Description": text("distract:d", "Caw and flap at a creature within 9m. It has Disadvantage on its attacks until the end "
                        "of its next turn."),
    "Icon": ICONS["Distract"], "Level": "0", "TargetRadius": "9", "Cooldown": "", "UseCosts": "BonusActionPoint:1;" + HEART,
    "SpellRoll": "", "SpellSuccess": "ApplyStatus(SW_DISTRACTED_LONG,100,1)", "SpellFail": "", "TooltipDamageList": "",
    "TooltipAttackSave": "",
    "TooltipOnSave": "", "DescriptionParams": "", "DamageType": "None", "TargetConditions": "Character() and not Self()",
    "SpellAnimation": "ff78157b-f004-4813-b6d7-83744a7a56e4,,;,,;ebc9253d-d2b2-4657-b8c1-df334c6047b1,,;3aa138db-f6d7-"
                      "495b-a34f-281b1d71fbc9,,;34da5af5-71b6-4278-9cc0-d5266ca98876,,;,,;32eb3c27-cd2c-49c1-a6c6-"
                      "b21b2cccf050,,;,,;,,", "Sheathing": "Sheathed", "PrepareEffect": "",
    "SpellStyleGroup": "Class"}, using="Projectile_BadOmen_Raven"))
statuses.append(entry("SW_DISTRACTED", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("distracted", "Distracted"),
    "Description": text("distracted:d", "Disadvantage on the next attack roll."), "Icon": ICONS["Distract"],
    "StackId": "SW_DISTRACTED", "Boosts": "Disadvantage(AttackRoll)", "RemoveEvents": "OnAttack"}))
# the raven heart lasts the whole turn, the bites only spoil one attack
statuses.append(entry("SW_DISTRACTED_LONG", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("distracted", "Distracted"),
    "Description": text("distractedlong:d", "Disadvantage on attack rolls."), "Icon": ICONS["Distract"],
    "StackId": "SW_DISTRACTED_LONG", "Boosts": "Disadvantage(AttackRoll)", "StatusEffect": "782d7c6a-ac13-44ca-b216-aa2e1c01e2c7"}))
projectiles.append(entry("Projectile_SW_TakeWing", "SpellData", {
    "DisplayName": text("takewing", "Take Wing"),
    "Description": text("takewing:d", "Fly up to 9m. Flying doesn't provoke opportunity attacks."),
    "Icon": ICONS["Take Wing"], "TargetRadius": "9", "UseCosts": "BonusActionPoint:1;" + HEART}, using="Projectile_Fly"))
shouts.append(entry("Shout_SW_ShedSkin", "SpellData", {
    "DisplayName": text("shedskin", "Shed Skin"),
    "Description": text("shedskin:d", "Wriggle out of your skin, ending Poisoned, Restrained and Webbed on yourself."),
    "Icon": ICONS["Shed Skin"], "UseCosts": "BonusActionPoint:1;" + HEART, "Cooldown": "",
    "SpellProperties": "RemoveStatus(SG_Poisoned);RemoveStatus(SG_Restrained);RemoveStatus(WEB)",
    "SpellStyleGroup": "Class"}, using="Shout_Dash"))
# charges, no heart cost. rothe and hell boar reuse the boar's
CHARGE_HIT = "DealDamage(1d6+UnarmedMeleeAbilityModifier,Piercing,Magical)"
rushes.append(entry("Rush_SW_BoarCharge", "SpellData", {
    "DisplayName": text("boarcharge", "Boar Charge"),
    "Description": text("boarcharge:d", "Rush up to 6m in a line and gore an enemy for [1]. It makes a Strength save or is "
                        "knocked Prone."),
    "DescriptionParams": "DealDamage(1d6+UnarmedMeleeAbilityModifier,Piercing)",
    "TooltipDamageList": "DealDamage(1d6+UnarmedMeleeAbilityModifier,Piercing)",
    "Icon": ICONS["Boar Charge"], "TargetRadius": "6", "TargetConditions": "not Ally()",
    "SpellSuccess": f"{CHARGE_HIT};IF({NO_GUARD} and {SAVE_STR}):{KNOCK}"}, using="Rush_Rush_DeepRothe"))
rushes.append(entry("Rush_SW_RotheCharge", "SpellData", {
    "DisplayName": text("rothecharge", "Rothe Charge"), "Icon": ICONS["Rothe Charge"]}, using="Rush_SW_BoarCharge"))
rushes.append(entry("Rush_SW_HellfireCharge", "SpellData", {
    "DisplayName": text("hellfirecharge", "Hellfire Charge"),
    "Description": text("hellfirecharge:d", "Rush up to 6m in a line and gore an enemy for [1]. It makes a Strength save or "
                        "is knocked Prone, and the ground where you stop catches fire."),
    "Icon": ICONS["Hellfire Charge"], "SpellProperties": "GROUND:CreateSurface(2,2,Fire)"}, using="Rush_SW_BoarCharge"))
projectiles.append(entry("Projectile_SW_Dive", "SpellData", {
    "DisplayName": text("dive", "Dive"),
    "Description": text("dive:d", "Jump up to 9m like a diving eagle. Your next attack this turn deals an extra 1d4."),
    "Icon": ICONS["Dive"], "TargetRadius": "9"}, using="Projectile_Jump"))  # SW_DIVE goes on from Server.lua
statuses.append(entry("SW_DIVE", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("dive", "Dive"),
    "Description": text("divestatus:d", "Your next attack deals an extra 1d4."), "Icon": ICONS["Dive"],
    "StackId": "SW_DIVE", "Boosts": "DamageBonus(1d4)", "RemoveEvents": "OnAttack"}))
statuses.append(entry("SW_HOBBLED", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("hobbled", "Hobbled"),
    "Description": text("hobbled:d", "Movement reduced by 3m."), "Icon": ICONS["Digging Claws"],
    "StackId": "SW_HOBBLED", "Boosts": "ActionResource(Movement,-3,0)"}))
statuses.append(entry("SW_PINNED", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("pinned", "Pinned"),
    "Description": text("pinned:d", "Can't move."), "Icon": ICONS["Pincer"],
    "StackId": "SW_PINNED", "Boosts": "ActionResourceBlock(Movement)"}))
statuses.append(entry("SW_DUG_IN", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("dugin", "Dug In"),
    "Description": text("dugin:d", "Can't be knocked Prone or pushed until you move."), "Icon": ICONS["Dig In"],
    "StackId": "SW_DUG_IN", "Boosts": "StatusImmunity(SG_Prone);Attribute(Grounded)",
    "RemoveEvents": "OnMove"}))  # a RemoveConditions on movement left never fired
statuses.append(entry("SW_RAMPAGE", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("rampage", "Rampage"),
    "Description": text("rampage:d", "4.5m more movement and an extra bonus action this turn."), "Icon": ICONS["Rampage"],
    "StackId": "SW_RAMPAGE", "Boosts": "ActionResource(Movement,4.5,0);ActionResource(BonusActionPoint,1,0)",
    "OnApplyFunctors": "UseActionResource(SW_HeartCharge,1)",
    # same cleanup as vanilla MAG_BONUS_ACTION, an unused extra bonus action shouldn't linger
    "OnRemoveFunctors": "IF(not HasActionResource('BonusActionPoint', 100, 0, true)):UseActionResource(BonusActionPoint,1)"}))
statuses.append(entry("SW_FLEE", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("flee", "Chicken Heart"),
    "Description": text("flee:d", "Disengaged: moving doesn't provoke opportunity attacks."), "Icon": ICONS["Chicken Heart"],
    "OnApplyFunctors": "UseActionResource(SW_HeartCharge,1)"}, using="DISENGAGE"))
statuses.append(entry("SW_BLOOD_BITE", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("TBloodBite", "Blood Bite"), "OnApplyFunctors": "RegainHitPoints(1)",
    "StatusPropertyFlags": "DisableOverhead;DisableCombatlog;DisablePortraitIndicator"}))
for die, damage_type in sorted(extra_dice):
    statuses.append(entry(f"SW_EXTRA_{damage_type}_{die}", "StatusData", {
        "StatusType": "BOOST", "DisplayName": text(f"extra{damage_type}{die}", f"+{die} {damage_type.lower()}"),
        "OnApplyFunctors": trophy_damage(die, damage_type, modifier=""),
        "StatusPropertyFlags": "DisableOverhead;DisableCombatlog;DisablePortraitIndicator"}))

# stage 4b spells and statuses
statuses.append(entry("SW_KNOCKDOWN", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("knockdown", "Knocked Down"), "OnApplyFunctors": GUARDED_PRONE,
    "StatusPropertyFlags": "DisableOverhead;DisableCombatlog;DisablePortraitIndicator"}))
statuses.append(entry("SW_PRONE_GUARD", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("proneguard", "Wary"),
    "Description": text("proneguard:d", "Got back up from a Skinwalker's knockdown. That Skinwalker can't knock it Prone again "
                        "until their next turn."),
    "Icon": "Status_Prone", "StackId": "SW_PRONE_GUARD", "StatusPropertyFlags": "DisableCombatlog"}))
statuses.append(entry("SW_HOOKED", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("THooks", "Hooks"), "OnApplyFunctors": "Force(-1.5);" + GUARDED_PRONE,
    "StatusPropertyFlags": "DisableOverhead;DisableCombatlog;DisablePortraitIndicator"}))
statuses.append(entry("SW_GORED", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("TGoreCharge", "Gore Charge"), "OnApplyFunctors": "Force(3);" + GUARDED_PRONE,
    "StatusPropertyFlags": "DisableOverhead;DisableCombatlog;DisablePortraitIndicator"}))
statuses.append(entry("SW_LASHED", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("TTentacleLash", "Tentacle Lash"), "OnApplyFunctors": "Force(3);" + GUARDED_PRONE,
    "StatusPropertyFlags": "DisableOverhead;DisableCombatlog;DisablePortraitIndicator"}))
statuses.append(entry("SW_MAULED", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("TOwlbearClaws", "Owlbear Talons"), "OnApplyFunctors": "Force(3);" + GUARDED_PRONE,
    "StatusPropertyFlags": "DisableOverhead;DisableCombatlog;DisablePortraitIndicator"}))
statuses.append(entry("SW_HELD", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("held", "Held"),
    "Description": text("held:d", "Caught in a hound's jaws. Can't move."), "Icon": ICONS["Hound Bite"],
    "StackId": "SW_HELD", "Boosts": "ActionResourceBlock(Movement)", "RemoveEvents": "OnSourceDeath"}))
# vanilla bleeding (Con saves at disadvantage, same look) with a bigger tick that healing doesn't stop
statuses.append(entry("SW_GAPING_WOUND", "StatusData", {
    "DisplayName": text("gapingwound", "Gaping Wound"),
    "Description": text("gapingwound:d", "Takes [1] damage at the start of each turn, and healing doesn't close it. "
                        "Counts as Bleeding. Disadvantage on Constitution saving throws."),
    "DescriptionParams": "DealDamage(1d4,Slashing)", "TooltipDamage": "DealDamage(1d4,Slashing)",
    "Icon": "statIcons_OpenWound", "StackId": "SW_GAPING_WOUND", "RemoveEvents": "",
    "TickFunctors": "DealDamage(1d4,Slashing)"}, using="BLEEDING"))
statuses.append(entry("SW_SILKED", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("silked", "Stuck in Silk"),
    "Description": text("silked:d", "Can't move."), "Icon": ICONS["Spider Plates"],
    "StackId": "SW_SILKED", "Boosts": "ActionResourceBlock(Movement)"}))
statuses.append(entry("SW_HERD", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("herd", "Herd"),
    "Description": text("herd:d", "An ally is close by: +1 Armour Class."), "Icon": ICONS["Rothe Hide"],
    "StackId": "SW_HERD", "Boosts": f"AC(1);IF({PREDATOR}):AC(1)",
    "RemoveConditions": f"not {HERD_NEAR} or not HasPassive('SW_T_RotheHide',context.Source)",
    "RemoveEvents": "OnMove;OnTurn", "StatusPropertyFlags": "DisableCombatlog"}))
statuses.append(entry("SW_GLIDE_DIVE", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("glidedive", "Dive from Above"),
    "Description": text("glidedive:d", "Advantage on your next melee attack this turn."), "Icon": ICONS["Tressym Glide"],
    "StackId": "SW_GLIDE_DIVE", "Boosts": "IF(IsMeleeAttack()):Advantage(AttackRoll)", "RemoveEvents": "OnAttack"}))
# only there for its overhead and combat log line, Server.lua puts it on for 0 turns
statuses.append(entry("SW_PARANOIA_SAVED", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("paranoiasaved", "Paranoia: Shook It Off"),
    "Description": text("paranoiasaved:d", "Failed the save, rolled again with Paranoia and made it."),
    "Icon": "Spell_Divination_ArcaneEye", "StackId": "SW_PARANOIA_SAVED"}))
# Help's wake-up list
statuses.append(entry("SW_WAKE_UP", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("wakeup", "Early Riser"),
    "OnApplyFunctors": "RemoveStatus(SG_Sleeping);RemoveStatus(SLEEPING);RemoveStatus(SLEEP)",
    "StatusPropertyFlags": "DisableOverhead;DisableCombatlog;DisablePortraitIndicator"}))
targets.append(entry("Target_SW_RendingHug", "SpellData", {
    "DisplayName": text("rendinghug", "Rending Hug"),
    "Description": text("rendinghug:d", "Crush a creature next to you in an owlbear's hug. It makes a Strength save or is "
                        "Restrained for 1 turn."),
    "Icon": ICONS["Rending Hug"], "Level": "0", "Cooldown": "", "UseCosts": "ActionPoint:1;" + HEART,
    "SpellRoll": SAVE_STR, "SpellSuccess": "ApplyStatus(RESTRAINED,100,1)", "SpellFail": "", "TooltipAttackSave": "Strength",
    "TooltipDamageList": "", "DescriptionParams": "", "SpellStyleGroup": "Class"}, using="Target_Claws_Owlbear"))
statuses.append(entry("SW_RUN_DOWN", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("rundown", "Run Down"),
    "Description": text("rundown:d", "3m more movement this turn."), "Icon": ICONS["Run Down"],
    "StackId": "SW_RUN_DOWN", "Boosts": FASTER}))
projectiles.append(entry("Projectile_SW_DeadlyLeap", "SpellData", {
    "DisplayName": text("deadlyleap", "Deadly Leap"),
    "Description": text("deadlyleap:d", "Leap up to 9m like a bulette. Enemies within 3m of where you land take [1] and are "
                        "knocked Prone, or half the damage and stay up on a Dexterity save."),
    "Icon": ICONS["Deadly Leap"], "TargetRadius": "9", "UseCosts": "BonusActionPoint:1", "Cooldown": "OncePerShortRest",
    "SpellProperties": "GROUND:CreateExplosion(Projectile_SW_DeadlyLeapLanding)", "TooltipAttackSave": "Dexterity",
    # the bulette's CanStand checks room for a bulette, our landing only needs room for us
    "TargetConditions": "", "TooltipDamageList": "DealDamage(2d8,Bludgeoning)",
    "DescriptionParams": "DealDamage(2d8,Bludgeoning)"}, using="Projectile_Jump_Bulette"))
# the bulette's landing is its own explosion spell with 3d6+4 twice and an unguarded prone, so ours swaps it
projectiles.append(entry("Projectile_SW_DeadlyLeapLanding", "SpellData", {
    "ExplodeRadius": "3", "SpellRoll": SAVE_DEX, "SpellSuccess": f"DealDamage(2d8,Bludgeoning,Magical);{KNOCK}",
    "SpellFail": "DealDamage((2d8)/2,Bludgeoning,Magical)", "TooltipDamageList": "DealDamage(2d8,Bludgeoning)",
    "DescriptionParams": ""}, using="Projectile_Jump_Bulette_Spawn"))
rushes.append(entry("Rush_SW_GoreCharge", "SpellData", {
    "DisplayName": text("gorecharge", "Gore Charge"),
    "Description": text("gorecharge:d", "Rush up to 6m in a line like a minotaur and gore an enemy for [1]. It makes a "
                        "Strength save or is pushed 3m and knocked Prone."),
    "Icon": ICONS["Gore Charge"],
    "SpellSuccess": f"{CHARGE_HIT};IF({SAVE_STR}):ApplyStatus(SW_GORED,100,0)"}, using="Rush_SW_BoarCharge"))
shouts.append(entry("Shout_SW_RecklessFury", "SpellData", {
    "DisplayName": text("recklessfury", "Reckless Fury"),
    "Description": text("recklessfury:d", "Roar and throw caution away: Advantage on your attacks until your next turn, but "
                        "attacks against you have Advantage too."),
    "Icon": ICONS["Reckless Fury"], "Cooldown": "", "UseCosts": "BonusActionPoint:1;" + HEART,
    "SpellProperties": "ApplyStatus(SELF,RECKLESS_MINOTAUR,100,1)", "SpellStyleGroup": "Class"}, using="Shout_Reckless_Minotaur"))
# the cloak of displacement status, but gone after the first attack instead of the first hit
statuses.append(entry("SW_DISPLACED", "StatusData", {
    "DisplayName": text("TDisplacement", "Displacement"),
    "Description": text("displaced:d", "The next attack against you has Disadvantage."), "Icon": ICONS["Displacement"],
    "StackId": "SW_DISPLACED", "RemoveEvents": "OnAttacked"}, using="MAG_PHB_CLOAK_OF_DISPLACEMENT"))
shouts.append(entry("Shout_SW_ShadowBlend", "SpellData", {
    "DisplayName": text("shadowblend", "Shadow Blend"),
    "Description": text("shadowblend:d", "Melt into the shadows like a shadow mastiff: Invisible while you stay in darkness, "
                        "until you attack."),
    "Icon": ICONS["Shadow Blend"], "Cooldown": "", "UseCosts": "BonusActionPoint:1;" + HEART, "SpellStyleGroup": "Class"},
    using="Shout_ShadowBlend"))
shouts.append(entry("Shout_SW_Disguise", "SpellData", {
    "DisplayName": text("disguise", "Disguise"),
    "Description": text("disguise:d", "Pass for a chest, like a mimic. You're Invisible until you attack or cast a spell, "
                        "and the first attack out of it deals an extra 2d6."),
    "Icon": ICONS["Disguise"], "Cooldown": "", "UseCosts": "ActionPoint:1;" + HEART,
    # Lua puts SW_DISGUISED on after the cast
    "SpellProperties": "", "SpellStyleGroup": "Class"}, using="Shout_Dash"))
statuses.append(entry("SW_DISGUISED", "StatusData", {
    "StatusType": "INVISIBLE", "DisplayName": text("disguise", "Disguise"),
    "Description": text("disguised:d", "Passing for a chest. Invisible until you attack or cast a spell, and that attack "
                        "deals an extra 2d6."),
    "Icon": ICONS["Disguise"], "StackId": "INVISIBILITY",
    "Boosts": "Invisibility();DetectDisturbancesBlock(true);DamageBonus(2d6)",
    "RemoveEvents": "OnAttack;OnSpellCast"}, using="INVISIBLE"))
# temp hp has to be a TemporaryHP boost on a status like vanilla False Life, GainTemporaryHitPoints did nothing
for spell_level in range(1, 10):
    statuses.append(entry(f"SW_SPELL_SNACK_{spell_level}", "StatusData", {
        "StatusType": "BOOST", "DisplayName": text("TSpellSnack", "Spell Snack"),
        "Description": text("spellsnack:d", "Fed on a spell: temporary hit points."), "Icon": ICONS["Spell Snack"],
        "StackId": "SW_SPELL_SNACK", "Boosts": f"TemporaryHP({3 * spell_level})",
        "OnApplyFunctors": "UseActionResource(SW_HeartCharge,1)"}))
projectiles.append(entry("Projectile_SW_VenomSpit", "SpellData", {
    "DisplayName": text("venomspit", "Venom Spit"),
    "Description": text("venomspit:d", "Spit venom in a creature's eyes. It makes a Constitution save or is Blinded for 1 turn."),
    "Icon": ICONS["Venom Spit"], "TargetRadius": "6", "Cooldown": "", "UseCosts": "ActionPoint:1;" + HEART,
    "SpellRoll": SAVE_CON, "SpellSuccess": "ApplyStatus(BLINDED,100,1)", "SpellFail": "", "TooltipAttackSave": "Constitution",
    "TooltipDamageList": "", "DescriptionParams": "", "SpellStyleGroup": "Class"}, using="Projectile_CorrosiveSpit_Dilophosaurus"))
# the displacer beast's own displace (illusion summon included), with the save against your DC instead of its fixed 13
teleports.append(entry("Teleportation_SW_Displace", "SpellData", {
    "DisplayName": text("displace", "Displacement Strike"),
    "Description": text("displace:d", "Teleport yourself and a creature within 3m to a spot up to 18m away and leave an "
                        "illusory displacer beast behind for 3 turns that breaks on the first hit. The creature makes an Intelligence save, taking [1] "
                        "on a failure or half as much on a success."),
    "DescriptionParams": "DealDamage(3d8,Psychic)", "TooltipDamageList": "DealDamage(3d8,Psychic)",
    "OriginSpellRoll": "not SavingThrow(Ability.Intelligence, SourceSpellDC())", "TooltipAttackSave": "Intelligence",
    "OriginSpellSuccess": "DealDamage(3d8,Psychic,Magical)", "OriginSpellFail": "DealDamage((3d8)/2,Psychic,Magical)",
    "Icon": ICONS["Displacement Strike"], "Level": "0", "Cooldown": "",
    "UseCosts": "BonusActionPoint:1;" + HEART, "SpellStyleGroup": "Class",
    "OriginSpellProperties": "GROUND:Summon(1a1fc113-a50f-4a6c-bf5f-fcd8afcbda53,3,Projectile_AiHelper_Summon_Strong,,,"
                             "DISPLACER_BEAST_ILLUSION_VFX,CREATEILLUSION_DISPLACERBEAST,SW_DECOY)"},
    using="Teleportation_Displacement_DisplacerBeast"))
# designer call: the illusion is a decoy that pops on the first hit, not an 85 HP wall
statuses.append(entry("SW_DECOY", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("decoy", "Decoy"),
    "Description": text("decoy:d", "An illusion. The first hit breaks it."), "Icon": ICONS["Displacement Strike"],
    "StackId": "SW_DECOY", "Boosts": "IncreaseMaxHP(-84)", "StatusPropertyFlags": "DisableCombatlog"}))
# a reaction can't move you or redirect a hit, so this one only changes the roll.
# same shape as the Protection fighting style: OnPreRoll never offered it, OnPostRoll + a reroll does
interrupts.append(entry("Interrupt_SW_FacelessGuard", "InterruptData", {
    "DisplayName": text("facelessguard", "Faceless Guard"),
    "Description": text("facelessguard:d", "Put yourself in the way of an attack on an ally next to you, like a merregon. "
                        "The attack has Disadvantage."),
    "Icon": ICONS["Faceless Guard"], "InterruptContext": "OnPostRoll", "InterruptContextScope": "Nearby",
    "Container": "YesNoDecision",
    "Conditions": "IsAbleToReact(context.Observer) and not Self(context.Source,context.Observer) and "
                  "not Self(context.Target,context.Observer) and Ally(context.Target,context.Observer) and "
                  "HasInterruptedAttack() and not DistanceToEntityGreaterThan(2,context.ObserverPosition,context.Target) and "
                  "not AnyEntityIsItem() and IsRerollInterruptInteresting(context.Source) and not InterruptHasDisadvantage() and "
                  "HasActionResource('SW_HeartCharge',1,0,false,false,context.Observer);",
    "Properties": "SetDisadvantage();", "Cost": "ReactionActionPoint:1;SW_HeartCharge:1;", "InterruptDefaultValue": "Ask"}))

shouts.append(entry("Shout_SW_BroodMother", "SpellData", {
    "DisplayName": text("broodmother", "Brood Mother"),
    "Description": text("broodmother:d", "Call 2 spiderlings to your side. They fight for you for 3 turns."),
    "Icon": ICONS["Brood Mother"], "UseCosts": "ActionPoint:1;" + HEART, "Cooldown": "",
    "SpellProperties": ";".join(["GROUND:Summon(3c88c158-eebe-4e8a-bc20-e0c4ae336163,3,,,'SW_BroodMother')"] * 2),
    "SpellStyleGroup": "Class"}, using="Shout_Dash"))
shouts.append(entry("Shout_SW_BecomeTheBeast", "SpellData", {
    "DisplayName": text("beast", "Become the Beast"),
    "Description": text("beast:d", "Let your trophies take over for 3 turns: claw and bite attacks roll one extra damage "
                        "die, you gain temporary hit points equal to your Ranger level that last until the form ends, and your Heart "
                        "trophy recharges."),
    "Icon": "Action_Barbarian_Rage_WolfTotem", "UseCosts": "BonusActionPoint:1", "Cooldown": "OncePerShortRest",
    "SpellProperties": "IF(not HasPassive('SW_EndlessHunt',context.Source)):ApplyStatus(SELF,SW_BEAST,100,3);"
                       "IF(not HasPassive('SW_EndlessHunt',context.Source)):ApplyStatus(SELF,SW_BEAST_HIDE,100,3);"
                       "IF(HasPassive('SW_EndlessHunt',context.Source)):ApplyStatus(SELF,SW_BEAST,100,5);"
                       "IF(HasPassive('SW_EndlessHunt',context.Source)):ApplyStatus(SELF,SW_BEAST_HIDE,100,5);"
                       "RestoreResource(SELF,SW_HeartCharge,1,0)",
    "SpellStyleGroup": "Class"}, using="Shout_Dash"))
statuses.append(entry("SW_BEAST", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("beast", "Become the Beast"),
    "Description": text("beaststatus:d", "Claw and bite attacks roll one extra damage die."),
    "Icon": "Action_Barbarian_Rage_WolfTotem", "StackId": "SW_BEAST",
    "StatusEffect": "30fd26c7-1a1e-4328-9a9a-38c0f55be597",  # vanilla RAGE glow
    # the hide goes with the form, even if something strips the form early
    "OnRemoveFunctors": "RemoveStatus(SW_BEAST_HIDE)"}))
statuses.append(entry("SW_BEAST_HIDE", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("beasthide", "Beast Hide"),
    "Description": text("beasthide:d", "Temporary hit points from Become the Beast."),
    "Icon": "Action_Barbarian_Rage_WolfTotem", "StackId": "SW_BEAST_HIDE", "Boosts": "TemporaryHP(ClassLevel(Ranger))"}))
# one save, two statuses
statuses.append(entry("SW_TALONS_REND", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("TMatriarchTalons", "Matriarch Talons"),
    "OnApplyFunctors": "ApplyStatus(BLEEDING,100,2);" + GUARDED_PRONE,
    "StatusPropertyFlags": "DisableOverhead;DisableCombatlog;DisablePortraitIndicator"}))

# new bosses. each one built on the creature's own spell or status, with a player pose where the creature's would T-pose
ALL_BUT_PSYCHIC = ";".join(f"Resistance({damage},Resistant)" for damage in ("Acid", "Bludgeoning", "Cold", "Fire", "Force",
                                                                             "Lightning", "Necrotic", "Piercing", "Poison",
                                                                             "Radiant", "Slashing", "Thunder"))
shouts.append(entry("Shout_SW_FrenzyMusk", "SpellData", {
    "DisplayName": text("frenzymusk", "Frenzy Musk"),
    "Description": text("frenzymusk:d", "Drench yourself in the Colossa's musk and go into a frenzy: you resist all damage "
                        "except Psychic for 2 turns."),
    "Icon": ICONS["Frenzy Musk"], "Level": "0", "Cooldown": "", "UseCosts": "BonusActionPoint:1;" + HEART,
    "AreaRadius": "0", "TargetConditions": "", "SpellProperties": "ApplyStatus(SELF,SW_FRENZY_MUSK,100,2)",
    "TooltipStatusApply": "ApplyStatus(SW_FRENZY_MUSK,100,2)", "SpellAnimation": RAGE_ANIM, "SpellStyleGroup": "Class"},
    using="Shout_WYR_Alioramus_MatingPheromones"))
statuses.append(entry("SW_FRENZY_MUSK", "StatusData", {
    "DisplayName": text("frenzymusk", "Frenzy Musk"),
    "Description": text("frenzymuskstatus:d", "Resistant to all damage except Psychic."), "Icon": ICONS["Frenzy Musk"],
    "StackId": "SW_FRENZY_MUSK", "Boosts": ALL_BUT_PSYCHIC}, using="WYR_ALIORAMUS_MATINGPHEROMONES"))
projectiles.append(entry("Projectile_SW_ColossaPounce", "SpellData", {
    "DisplayName": text("colossapounce", "Colossa Pounce"),
    "Description": text("colossapounce:d", "Leap up to 6m onto a target like the Colossa. Enemies within 3m of where you land "
                        "make a Strength save or are knocked Prone."),
    "Icon": ICONS["Colossa Pounce"], "TargetRadius": "6", "Cooldown": "", "UseCosts": "BonusActionPoint:1;SW_ColossaPounce:1",
    "SpellRoll": "", "SpellSuccess": "", "TooltipDamageList": "", "TooltipAttackSave": "Strength",
    "TooltipStatusApply": "ApplyStatus(PRONE,100,1)", "SpellAnimation": JUMP_ANIM,
    "SpellProperties": "GROUND:CreateExplosion(Projectile_SW_ColossaLanding)"}, using="Projectile_Pounce_Alioramus"))
projectiles.append(entry("Projectile_SW_ColossaLanding", "SpellData", {
    "SpellRoll": SAVE_STR, "SpellSuccess": KNOCK, "TooltipStatusApply": "ApplyStatus(PRONE,100,1)"},
    using="Projectile_Jump_Knockdown_AOE_Alioramus"))
statuses.append(entry("SW_COLOSSA_BITTEN", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("TColossaBite", "Colossa Bite"),
    "OnApplyFunctors": "ApplyStatus(SW_HOBBLED,100,1);" + GUARDED_PRONE,
    "StatusPropertyFlags": "DisableOverhead;DisableCombatlog;DisablePortraitIndicator"}))
# the devil's fee sting turned into a touch, same gold status for 1 turn
targets.append(entry("Target_SW_MammonsHold", "SpellData", {
    "DisplayName": text("mammonshold", "Mammon's Hold"),
    "Description": text("mammonshold:d", "Touch a creature with Mammon's blessing. It makes a Constitution save or turns to "
                        "gold for 1 turn: it can't move or act, and resists all damage."),
    "Icon": ICONS["Mammon's Hold"], "Level": "0", "Cooldown": "", "UseCosts": "ActionPoint:1;" + HEART,
    "SpellRoll": SAVE_CON, "SpellSuccess": "ApplyStatus(LOW_DEVILSFEE_GOLD_STATUS,100,1)", "SpellFail": "",
    "TooltipAttackSave": "Constitution", "TooltipStatusApply": "ApplyStatus(LOW_DEVILSFEE_GOLD_STATUS,100,1)",
    "TargetConditions": "not Self() and not Dead()", "SpellStyleGroup": "Class"}, using="Target_SW_RendingHug"))
rushes.append(entry("Rush_SW_GildedCharge", "SpellData", {
    "DisplayName": text("gildedcharge", "Gilded Charge"),
    "Description": text("gildedcharge:d", "Charge up to 9m in a line like Mammon's minotaurs, goring everyone in the way for "
                        "[1]. Each one hit makes a Strength save or is pushed 3m and knocked Prone."),
    "DescriptionParams": "DealDamage(2d8+UnarmedMeleeAbilityModifier,Piercing)",
    "TooltipDamageList": "DealDamage(2d8+UnarmedMeleeAbilityModifier,Piercing)",
    "Icon": ICONS["Gilded Charge"], "TargetRadius": "9", "HitRadius": "2", "Cooldown": "",
    "UseCosts": "ActionPoint:1;Movement:Distance;SW_GildedCharge:1",
    "SpellSuccess": f"DealDamage(2d8+UnarmedMeleeAbilityModifier,Piercing,Magical);IF({SAVE_STR}):ApplyStatus(SW_GORED,100,0)"},
    using="Rush_SW_GoreCharge"))
projectiles.append(entry("Projectile_SW_CavernLeap", "SpellData", {
    "DisplayName": text("cavernleap", "Cavern Leap"),
    "Description": text("cavernleap:d", "Leap up to 9m like the ancient hook horror."),
    "Icon": ICONS["Cavern Leap"], "TargetRadius": "9", "Cooldown": "", "UseCosts": "BonusActionPoint:1;SW_CavernLeap:1",
    "SpellProperties": "", "TooltipAttackSave": "", "TooltipStatusApply": ""}, using="Projectile_Jump_HookHorror"))
statuses.append(entry("SW_SHADOW_VEIL", "StatusData", {
    "DisplayName": text("TShadowVeil", "Shadow Veil"),
    "Description": text("shadowveil:d", "Lightly or Heavily Obscured: Resistant to Bludgeoning, Piercing and Slashing damage."),
    "StackId": "SW_SHADOW_VEIL", "Boosts": "Resistance(Bludgeoning,Resistant);Resistance(Piercing,Resistant);"
                                          "Resistance(Slashing,Resistant)",
    # also drops at the next move after the trophy comes off
    "RemoveConditions": "HasObscuredState(ObscuredState.Clear,context.Source) or not HasPassive('SW_T_ShadowVeil',context.Source)",
    "RemoveEvents": "OnObscurityChanged;OnMove"}, using="SHADOWVEIL_MASTIFF"))
# vanilla SEE_INVISIBILITY's aura with a shorter reach. written out instead of using= so the 9m and its AI helper
# status don't come along
for reach in sorted({trophy["sight"] for trophy in TROPHIES if "sight" in trophy}):
    statuses.append(entry(f"SW_BLINDSIGHT_{reach}", "StatusData", {
        "StatusType": "BOOST", "DisplayName": text("blindsight", "Blindsight"),
        "Description": text(f"blindsight{reach}:d", upfirst(REVEAL.format(reach)) + "."),
        "Icon": "Spell_Divination_SeeInvisibility", "StackId": "SW_BLINDSIGHT", "AuraRadius": str(reach),
        "AuraStatuses": "TARGET:IF(not HasAnyStatus({'SG_Unconscious','SG_Incapacitated','SG_Blinded'},{},{},context.Source) "
                        "and not Ally() and HasStatus('SG_Invisible')):ApplyStatus(SEE_INVISIBILITY_SEEN)",
        "AuraFlags": "CanAffectInvisibleItems;AIIgnoreOnSelf",
        "StatusPropertyFlags": "DisableOverhead;DisableCombatlog;DisablePortraitIndicator"}))
# spider eyes: the same reveal, but only on whatever stands in a web
statuses.append(entry("SW_WEB_SENSE", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("websense", "Web Sense"),
    "Description": text("websense:d", "Invisible enemies standing in a web within 18m make a Dexterity save or are revealed."),
    "Icon": ICONS["Spider Eyes"], "StackId": "SW_WEB_SENSE", "AuraRadius": "18",
    "AuraStatuses": "TARGET:IF(not HasAnyStatus({'SG_Unconscious','SG_Incapacitated','SG_Blinded'},{},{},context.Source) "
                    "and not Ally() and HasStatus('SG_Invisible') and (InSurface('SurfaceWeb') or HasStatus('WEB'))):"
                    "ApplyStatus(SEE_INVISIBILITY_SEEN)",
    "AuraFlags": "CanAffectInvisibleItems;AIIgnoreOnSelf",
    "StatusPropertyFlags": "DisableOverhead;DisableCombatlog;DisablePortraitIndicator"}))
statuses.append(entry("SW_PACK_ALERT", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("TPackAlert", "Pack Alert"),
    "Description": text("packalert:d", "You and allies within 9m can't be Surprised."), "Icon": ICONS["Pack Alert"],
    "StackId": "SW_PACK_ALERT", "AuraRadius": "9", "AuraStatuses": "TARGET:IF(Ally()):ApplyStatus(SW_ALERTED)",
    "StatusPropertyFlags": "DisableOverhead;DisableCombatlog;DisablePortraitIndicator"}))
statuses.append(entry("SW_ALERTED", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("TPackAlert", "Pack Alert"),
    "Description": text("alerted:d", "A Skinwalker's pack sense: can't be Surprised."), "Icon": ICONS["Pack Alert"],
    "StackId": "SW_ALERTED", "Boosts": "StatusImmunity(SURPRISED)",
    "StatusPropertyFlags": "DisableOverhead;DisableCombatlog;DisablePortraitIndicator"}))
shouts.append(entry("Shout_SW_ShadowyRetreat", "SpellData", {
    "DisplayName": text("shadowyretreat", "Shadowy Retreat"),
    "Description": text("shadowyretreat:d", "Slip back into the shadows like the alpha mastiff: Disengage and turn Invisible "
                        "until you attack or cast a spell. Only while Lightly or Heavily Obscured."),
    "Icon": ICONS["Shadowy Retreat"], "Cooldown": "", "UseCosts": "BonusActionPoint:1;SW_ShadowyRetreat:1",
    "RequirementConditions": "not Immobilized() and not HasObscuredState(ObscuredState.Clear,context.Source)",
    # Lua puts the invisibility on after the cast, from the spell the cast itself would take it off.
    # on Shout_Disengage the hotbar opened an empty panel instead of casting, Dash casts fine (same as Disguise)
    "SpellProperties": "ApplyStatus(DISENGAGE,100,1)", "TooltipStatusApply": "ApplyStatus(DISENGAGE,100,1)",
    "CastSound": "Action_Cast_Disengage", "TargetSound": "Action_Impact_Disengage",
    "PrepareEffect": "f56fb8e0-815b-41e0-9071-3c2305c93660", "CastEffect": "08ecdc25-31ea-4f32-8787-19b97971a9f1",
    "SpellStyleGroup": "Class"}, using="Shout_Dash"))
statuses.append(entry("SW_SHADOWY_RETREAT", "StatusData", {
    "StatusType": "INVISIBLE", "DisplayName": text("shadowyretreat", "Shadowy Retreat"),
    "Description": text("shadowyretreatstatus:d", "Invisible until you attack or cast a spell."), "Icon": ICONS["Shadowy Retreat"],
    "StackId": "INVISIBILITY", "Boosts": "Invisibility();DetectDisturbancesBlock(true)",
    "RemoveEvents": "OnAttack;OnSpellCast"}, using="INVISIBLE"))

# aberrations and the boss spectator and dragon
shouts.append(entry("Shout_SW_Phantasms", "SpellData", {
    "DisplayName": text("phantasms", "Phantasms"),
    "Description": text("phantasms:d", "Two illusory copies of you appear, like a cloaker's phantasms. Each gives +3 Armour "
                        "Class and pops when an attack misses you. They last 10 turns."),
    "Icon": ICONS["Phantasms"], "Level": "0", "Cooldown": "", "UseCosts": "BonusActionPoint:1;" + HEART,
    # mirror image with one copy less
    "SpellProperties": "ApplyStatus(MIRROR_IMAGE_2,100,10);ApplyStatus(MIRROR_IMAGE_1,100,10)",
    "CastSound": "CrSpell_Cast_Cloaker_Phantasms", "SpellStyleGroup": "Class"}, using="Shout_MirrorImage"))
# the devourer's own spell is animated for its rig, so the player gets vampiric touch's reach
targets.append(entry("Target_SW_DevourIntellect", "SpellData", {
    "DisplayName": text("devourintellect", "Devour Intellect"),
    "Description": text("devourintellect:d", "Grab at a creature's mind like an intellect devourer. It makes an Intelligence "
                        "save or is Stunned for 1 turn."),
    "Icon": ICONS["Devour Intellect"], "Level": "0", "Cooldown": "", "UseCosts": "ActionPoint:1;" + HEART,
    "SpellRoll": "not SavingThrow(Ability.Intelligence, SourceSpellDC())", "SpellSuccess": "ApplyStatus(STUNNED,100,1)",
    "TooltipStatusApply": "ApplyStatus(STUNNED,100,1)", "TooltipDamageList": "", "DescriptionParams": "",
    "SpellFlags": "IsHarmful", "PrepareEffect": "", "CastEffect": "",
    "SpellAnimation": "3ff87abf-1ea1-4c32-aadf-c822d74c7dc0,,;,,;c17a3562-3758-4c4a-96e8-790cebed1df4,,;a8012b19-b279-"
                      "45ec-89b0-86a1b73ad584,,;d8925ce4-d6d9-400c-92f5-ad772ef7f178,,;,,;eadedcce-d01b-4fbb-a1ae-"
                      "d218f13aa5d6,,;,,;,,",
    "SpellStyleGroup": "Class"}, using="Target_DevourIntellect"))
# misty step's pose, the meenlock's sounds, effect and darkness-only landing. vanilla range, the 2024 mod cut the
# meenlock's own to 9m and that would make it worse than Phase Step
targets.append(entry("Target_SW_ShadowTeleport", "SpellData", {
    "DisplayName": text("shadowteleport", "Shadow Teleport"),
    "Description": text("shadowteleport:d", "Slip into the shadows like a meenlock and step out of others up to 16m away. "
                        "Only lands somewhere Lightly or Heavily Obscured."),
    "Icon": ICONS["Shadow Teleport"], "Level": "0", "Cooldown": "", "UseCosts": "BonusActionPoint:1;" + HEART,
    "TargetRadius": "16", "TargetConditions": "CanStand('') and not HasObscuredStateAtPosition(ObscuredState.Clear)",
    "SpellFlags": "HasHighGroundRangeExtension;RangeIgnoreVerticalThreshold", "VocalComponentSound": "",
    "CastSound": "CrSpell_Cast_Meenlock_ShadowTeleport", "TargetSound": "CrSpell_Impact_Meenlock_ShadowTeleport",
    "PrepareEffect": "", "CastEffect": "10bbaf8b-1e55-4c3f-bd5a-e07e19e6414c", "SpellStyleGroup": "Class"},
    using="Target_MistyStep"))
# the spectator eye amulet's rays (player rig), as one container like Command
RAYS = [("Paralyze", "Paralyzing Ray", "Spell_Enchantment_HoldMonster", "Target_MAG_Spectator_ParalyzingRay",
         "The target makes a Constitution save or is Paralyzed for 1 turn.",
         {"SpellRoll": "not SavingThrow(Ability.Constitution, SourceSpellDC(), AdvantageOnParalyzed())",
          "SpellSuccess": "ApplyStatus(PARALYZED,100,1)", "TooltipStatusApply": "ApplyStatus(PARALYZED,100,1)"}),
        ("Fear", "Fear Ray", "Spell_Illusion_Fear", "Target_MAG_Spectator_FearRay",
         "The target makes a Wisdom save or is Frightened for 2 turns.",
         {"SpellRoll": "not SavingThrow(Ability.Wisdom, SourceSpellDC(), AdvantageOnFrightened(), DisadvantageOnFrightened())",
          "SpellSuccess": "ApplyStatus(FRIGHTENED,100,2)", "TooltipStatusApply": "ApplyStatus(FRIGHTENED,100,2)"}),
        ("Wounding", "Wounding Ray", "Spell_CrownOfKarsus_EnervationRay", "Target_MAG_Spectator_WoundingRay",
         "The target takes [1], half as much on a Constitution save.",
         {"SpellRoll": "not SavingThrow(Ability.Constitution, SourceSpellDC())",
          "SpellSuccess": "DealDamage(3d10,Necrotic,Magical)", "SpellFail": "DealDamage((3d10)/2,Necrotic,Magical)",
          "DescriptionParams": "DealDamage(3d10,Necrotic)", "TooltipDamageList": "DealDamage(3d10,Necrotic)"})]
EYE_RAY = "Target_SW_EyeRay"
# the amulet rays' own flags plus the one that keeps them in a single hotbar slot
RAY_FLAGS = ("HasVerbalComponent;HasSomaticComponent;HasHighGroundRangeExtension;IsSpell;"
             "RangeIgnoreVerticalThreshold;IsHarmful;IsLinkedSpellContainer")
for key, label, icon, base, desc, fields in RAYS:
    targets.append(entry(f"{EYE_RAY}_{key}", "SpellData", {
        "DisplayName": text("eyeray" + key, label), "Description": text("eyeray" + key + ":d", desc), "Icon": icon,
        "Level": "0", "Cooldown": "", "UseCosts": "ActionPoint:1;" + HEART, "TargetRadius": "18",
        "TargetConditions": "Character() and not Self() and not Dead()", "RequirementConditions": "",
        "SpellContainerID": EYE_RAY, "ContainerSpells": "", "SpellFlags": RAY_FLAGS, "SpellStyleGroup": "Class",
        **fields}, using=base))
targets.append(entry(EYE_RAY, "SpellData", {
    "DisplayName": text("eyeray", "Eye Ray"),
    "Description": text("eyeray:d", "Fire one of a spectator's eye rays at a creature within 18m: paralyze, fear or wound it."),
    "Icon": ICONS["Eye Ray"], "UseCosts": "ActionPoint:1;" + HEART, "SpellContainerID": "", "SpellFlags": RAY_FLAGS,
    "ContainerSpells": ";".join(f"{EYE_RAY}_{ray[0]}" for ray in RAYS)}, using=f"{EYE_RAY}_Paralyze"))
# vanilla eldritch strike's trick: the save penalty only counts against whoever put it on
statuses.append(entry("SW_GAZED", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("gazed", "Gazed"),
    "Description": text("gazed:d", "Disadvantage on saving throws against the Skinwalker who bit it."),
    "Icon": ICONS["Gazing Bite"], "StackId": "SW_GAZED", "TickType": "EndTurn",
    "Boosts": "IF(HasStatus('SW_GAZED', context.Target, context.Source)):Disadvantage(AllSavingThrows)",
    "StatusPropertyFlags": "TickingWithSource"}))
# the dragonborn red breath, the only fire cone a player rig can play. fixed damage, the designer wanted no scaling
zones.append(entry("Zone_SW_FireBreath", "SpellData", {
    "DisplayName": text("firebreath", "Fire Breath"),
    "Description": text("firebreath:d", "Breathe fire like Qudenos in a 9m cone. Everything in it takes [1], half as much on "
                        "a Dexterity save."),
    "DescriptionParams": "DealDamage(6d6,Fire)", "TooltipDamageList": "DealDamage(6d6,Fire)",
    "Icon": ICONS["Fire Breath"], "Level": "0", "Cooldown": "", "UseCosts": "ActionPoint:1;" + HEART, "Range": "9",
    "SpellRoll": "not SavingThrow(Ability.Dexterity, SourceSpellDC())",
    "SpellSuccess": "DealDamage(6d6,Fire,Magical)", "SpellFail": "DealDamage((6d6)/2,Fire,Magical)",
    "SpellStyleGroup": "Class"}, using="Zone_BreathWeapon_Fire_Cone"))

# harvest: one spell, the trophy is picked in a Lua popup afterwards. Lua tags every corpse that has something
# to offer. cancelling or a body with nothing new gives the bonus action back
HIDDEN = "DisableOverhead;DisableCombatlog;DisablePortraitIndicator;IgnoreResting"
statuses.append(entry("SW_REFUND", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("refund", "Harvest refund"), "StackId": "SW_REFUND",
    "OnApplyFunctors": "RestoreResource(BonusActionPoint,1,0)", "StatusPropertyFlags": HIDDEN}))
statuses.append(entry("SW_HEART_REFILL", "StatusData", {
    "StatusType": "BOOST", "DisplayName": text("heartrefill", "Heart refill"), "StackId": "SW_HEART_REFILL",
    "OnApplyFunctors": "RestoreResource(SW_HeartCharge,1,0)", "StatusPropertyFlags": HIDDEN}))
targets.append(entry("Target_SW_Harvest", "SpellData", {
    "SpellProperties": "", "TargetRadius": "1.5", "Level": "0", "SpellSchool": "None", "VerbalIntent": "Utility",
    "Icon": "PassiveFeature_SavageAttacks", "SpellStyleGroup": "Class", "DisplayName": text("Target_SW_Harvest", "Harvest"),
    "Description": text("Target_SW_Harvest:d", "Take one trophy from a beast or monster that died this fight or in the last "
                        "3 minutes. Each body can only be harvested once, and only offers the parts it has."),
    "UseCosts": "BonusActionPoint:1", "TargetConditions": "Dead() and Tagged('SW_HARVESTABLE')"}, using="Target_Help"))

shouts.append(entry("Shout_SW_TrophyRack", "SpellData", {
    "DisplayName": text("rack", "Trophy Rack"),
    "Description": text("rack:d", "Look over your trophies and choose which ones to wear. Outside a fight you can change them any time."),
    "Icon": "PassiveFeature_NaturalExplorer_BeastTamer", "UseCosts": "", "SpellProperties": "", "Cooldown": "",
    "SpellStyleGroup": "Class"}, using="Shout_Dash"))

# feature passives (descriptions only, Lua does the work)
FEATURES = [
    ("SW_Harvest", "Harvest", "PassiveFeature_SavageAttacks",
     "As a bonus action, take a trophy from a beast or monster that died recently. You pick which part from what the "
     "body has. Only beasts and monsters count: nothing humanoid that can talk, no undead, and the meenlock is the only fey."),
    ("SW_TrophyRack", "Trophy Rack", "PassiveFeature_NaturalExplorer_BeastTamer",
     "Your trophies go in a rack with no size limit. Outside a fight you can wear any of them, one per slot "
     "(Claws, Jaws, Hide, Senses, Legs, Heart): 2 at level 3, 3 at 5, 4 at 7, 5 at 9, 6 at 11."),
    ("SW_FirstHunt", "First Hunt", "PassiveFeature_AspectOfTheBeast_Wolf", "You start with two trophies from common beasts. Anything better you have to harvest."),
    ("SW_HuntersTally", "Hunter's Tally", "PassiveFeature_FavoredEnemy_BountyHunter",
     "Your claw and bite attacks count as magical. With 10 different trophies in your rack they get +1 to hit and "
     "damage, +2 at 20, +3 at 30."),
    ("SW_BarbedShots", "Barbed Shots", "Action_Ranger_RangersCompanion_Wolf",
     "When you hit with a ranged weapon attack, the hit also carries the extra effect of your worn Claws or Jaws "
     "trophy. Only one extra effect lands per turn, shared with your claw and bite attacks."),
    # was Quick Change, the id stays so nobody needs a respec
    ("SW_QuickChange", "Fresh Kill", "Skill_Druid_WildShape_DireWolf",
     "Once per short rest, when you Harvest during a fight you can put on a trophy from that body straight away: the "
     "new one, or one you already have from that creature."),
    ("SW_HuntersMemory", "Hunter's Memory", "Spell_Divination_ReapplyHuntersMark",
     "You remember the beasts you hunted before: pick two more trophies for your rack."),
    ("SW_ApexPredator", "Apex Predator", "PassiveFeature_AspectOfTheBeast_Tiger", "You can wear a second boss trophy."),
    ("SW_BecomeTheBeast", "Become the Beast", "Action_Barbarian_Rage_WolfTotem",
     "Once per short rest, as a bonus action, let your trophies take over for 3 turns: claw and bite attacks roll one "
     "extra damage die, you gain temporary hit points equal to your Ranger level that last until the form ends, and your Heart trophy recharges."),
    ("SW_PerfectPredator", "Perfect Predator", "PassiveFeature_SavageAttacker",
     "Every trophy damage die is one size bigger (d4 to d6 up to d12) and Armour Class hides give +2. Still Warm: for "
     "3 turns after Fresh Kill, the trophy you put on is stronger. Claws and Jaws carry their extra effect on every "
     "hit, Hide gives +2 Armour Class, Legs double your movement speed, Senses score a critical hit on a 19 or 20, "
     "and Heart gives one use without spending a charge."),
    ("SW_EndlessHunt", "Endless Hunt", "Action_Barbarian_Rage_WolfTotem", "Become the Beast lasts 5 turns."),
    ("SW_StrongHeart", "Strong Heart", "PassiveFeature_AspectOfTheBeast_Bear",
     "Your Heart trophy has 2 charges instead of 1. They all come back on a short rest."),
    ("SW_StrongerHeart", "Stronger Heart", "PassiveFeature_AspectOfTheBeast_Bear",
     "Your Heart trophy has 3 charges. They all come back on a short rest."),
    ("SW_MightyHeart", "Mighty Heart", "PassiveFeature_AspectOfTheBeast_Bear",
     "Your Heart trophy has 4 charges. They all come back on a short rest."),
    ("SW_KnowYourPrey", "Know Your Prey", "Spell_Divination_HuntersMark",
     "You add 1d4 to saving throws against creatures of a type you wear a trophy from (beasts, monstrosities, "
     "fiends...)."),
]
for passive_id, name, icon, desc in FEATURES:
    passives.append(entry(passive_id, "PassiveData", {"DisplayName": text(passive_id, name),
                                                      "Description": text(passive_id + ":d", desc),
                                                      "Icon": icon, "Properties": "Highlighted"}))
# vanilla's fighter 11 third attack, only started by a claw. the queue priorities sort it out with the ranger's own
# ExtraAttack the same way they do for a fighter
# split in two, check_data caps an "or" chain at 10 (a long one hung the menu load). only one claw matches a cast,
# and the second EXTRA_ATTACK_2 is skipped by vanilla's own HasAnyExtraAttack() check
claws = [f"SpellId('Target_SW_Claws_{trophy['id']}')" for trophy in TROPHIES if trophy["slot"] == "Claws"]
FLURRY = ["SW_FeralFlurry", "SW_FeralFlurry_2"]
# a third passive would need a new progression row, and level 11+ saves never get it. so the two just grow
half = (len(claws) + 1) // 2
for index, passive_id in enumerate(FLURRY):
    chunk = " or ".join(claws[index * half:(index + 1) * half])
    fields = {"Conditions": "not HasPassive('ExtraAttack_3',context.Source) and ((context.HasContextFlag(StatsFunctorContext.OnCast) "
              f"and ({chunk}) and HasUseCosts('ActionPoint', true) and not Tagged('EXTRA_ATTACK_BLOCKED',context.Source) "
              "and TurnBased(context.Source)) or (context.HasContextFlag(StatsFunctorContext.OnStatusApplied) "
              "and StatusId('EXTRA_ATTACK_2_Q')))"}
    if index == 0:
        fields.update({"DisplayName": text("SW_FeralFlurry", "Feral Flurry"), "Icon": "PassiveFeature_ExtraAttack",
                       "Description": text("SW_FeralFlurry:d",
                                           "When you attack with your claws, you can attack three times instead of twice.")})
    else:
        fields["Properties"] = "IsHidden"
    passives.append(entry(passive_id, "PassiveData", fields, using="ExtraAttack_2"))
# 10 claws a passive plus the one "or" around them is check_data's limit
assert half <= 10, "more claws than the two flurry passives cover"
# the extra charges, Server.lua puts them on while a heart with charges is worn
for number in (1, 2, 3):
    passives.append(entry(f"SW_HeartExtra_{number}", "PassiveData", {"Properties": "IsHidden",
                                                                      "Boosts": "ActionResource(SW_HeartCharge,1,0)"}))
for tier in (1, 2, 3):
    passives.append(entry(f"SW_Tally_{tier}", "PassiveData", {"DisplayName": text(f"tally{tier}", f"Hunter's Tally: +{tier}"),
        "Description": text(f"tally{tier}:d", f"Your claw and bite attacks get +{tier} to hit and +{tier} damage."),
        "Icon": "PassiveFeature_FavoredEnemy_BountyHunter", "Boosts": f"RollBonus(MeleeUnarmedAttack,{tier})"}))
TYPES = sorted({trophy["tag"] for trophy in TROPHIES})
for tag in TYPES:
    passives.append(entry(f"SW_Know_{tag}", "PassiveData", {"DisplayName": text("know" + tag, "Know Your Prey"),
        "Properties": "IsHidden", "Boosts": f"IF(Tagged('{tag}',context.Source)):RollBonus(SavingThrow,1d4)"}))

# one small passive per rider. a single passive OR-ing all of them froze the game's stats load for minutes
barbed = []
for trophy in TROPHIES:
    if not trophy.get("rider"):
        continue
    rider_cond, rider_effect, _ = trophy["rider"]
    passive_id = f"SW_Barbed_{trophy['id']}"
    barbed.append(passive_id)
    rider_check = rider_free(trophy["slot"])
    passives.append(entry(passive_id, "PassiveData", {"DisplayName": text("SW_BarbedShots", "Barbed Shots"),
        "Properties": "IsHidden;OncePerTurn", "StatsFunctorContext": "OnDamage",
        "Conditions": f"IsRangedWeaponAttack() and HasDamageEffectFlag(DamageFlags.Hit) and "
                      f"HasPassive('SW_T_{trophy['id']}',context.Source) and {rider_check}",
        # checked again here in case claws and jaws both pass the condition on the same arrow
        "StatsFunctors": (f"IF({rider_check} and {rider_cond}):{rider_effect}" if rider_cond
                          else f"IF({rider_check}):{rider_effect}")
                         + f";{RIDER_MARK}"}))

# designer's rule (2026-12-16): every creature needs at least one trophy of its own. shared plain ones are fine.
# two rows that do the same thing ("same as Boar Charge") count as shared. creatures whose rows nest inside
# another's (owlbear and mother owlbear, dog and mastiff) are one animal here
def effect_of(trophy):
    if trophy["slot"] in ("Claws", "Jaws"):
        return (trophy["slot"], trophy["die"], trophy["dmg"], trophy["rider"][:2], trophy.get("bonus", ())[:2],
                trophy.get("reach"))
    spell = trophy.get("spell")
    while spell in copies:
        spell = copies[spell]
    return (trophy["slot"], trophy.get("boosts", ""), spell, trophy.get("interrupt"),
            json.dumps(trophy.get("passive"), sort_keys=True), trophy.get("aura"))
same = {}
for trophy in TROPHIES:
    same.setdefault(effect_of(trophy), []).append(trophy["id"])
rows_of = {}
for trophy in TROPHIES:
    for creature in trophy["creatures"]:
        rows_of.setdefault(creature, set()).add(trophy["id"])
def kin(first, second):
    return rows_of[first] <= rows_of[second] or rows_of[second] <= rows_of[first]
plain = []
for creature, trophy_ids in sorted(rows_of.items()):
    own = [trophy for trophy in TROPHIES if trophy["id"] in trophy_ids and len(same[effect_of(trophy)]) == 1
           and all(kin(creature, other) for other in trophy["creatures"])]
    if not own:
        plain.append(creature)
if plain:
    sys.exit("no trophy of its own (every one is shared or a copy): " + ", ".join(plain))

public_dir = os.path.join(root, "Public", FOLDER)
stats_dir = os.path.join(public_dir, "Stats", "Generated", "Data")
os.makedirs(stats_dir, exist_ok=True)
for file_name, items in (("Passive.txt", passives), ("Spell_Target.txt", targets), ("Spell_Shout.txt", shouts),
                         ("Spell_Projectile.txt", projectiles), ("Spell_Rush.txt", rushes),
                         ("Status_BOOST.txt", statuses), ("Interrupt.txt", interrupts),
                         ("Spell_Teleportation.txt", teleports), ("Spell_Zone.txt", zones)):
    open(os.path.join(stats_dir, file_name), "w", newline="\n").write("".join(items))

xml_head = ('<?xml version="1.0" encoding="UTF-8"?>\n<save>\n    <version major="4" minor="8" revision="0" build="500"/>\n'
            '    <region id="%s">\n        <node id="root">\n            <children>\n')
xml_tail = '            </children>\n        </node>\n    </region>\n</save>\n'
attr = lambda attr_id, attr_type, value: f'                    <attribute id="{attr_id}" type="{attr_type}" value="{value}"/>\n'
def write(rel_path, region, body):
    path = os.path.join(public_dir, rel_path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w", newline="\n").write(xml_head % region + body + xml_tail)

TABLE = uid("progression-table")
SUBCLASS = uid("classdescription")
handle = lambda key, value: text(key, value).split(";")[0]
write("ClassDescriptions/ClassDescriptions.lsx", "ClassDescriptions",
      '                <node id="ClassDescription">\n'
      + attr("CharacterCreationPose", "guid", "0f07ec6e-4ef0-434e-9a51-1353260ccff8")
      + f'                    <attribute id="Description" type="TranslatedString" handle="{handle("subdesc", "Skinwalkers take trophies from the beasts and monsters they kill: claws, jaws, hides, eyes, legs and hearts. Outside a fight they choose which ones to wear, and fight with whatever those creatures had.")}" version="1"/>\n'
      + f'                    <attribute id="DisplayName" type="TranslatedString" handle="{handle("subname", "Skinwalker")}" version="1"/>\n'
      + attr("LearningStrategy", "uint8", 1) + attr("Name", "FixedString", "Skinwalker") + attr("ParentGuid", "guid", RANGER)
      + attr("PrimaryAbility", "uint8", 2) + attr("ProgressionTableUUID", "guid", TABLE)
      + attr("SoundClassType", "FixedString", "Ranger") + attr("SpellCastingAbility", "uint8", 5) + attr("UUID", "guid", SUBCLASS)
      + '                </node>\n')

# the old pool, every non-boss trophy. hunter's memory is gone but the list stays for saves that point at it
POOL = uid("passivelist:memory-late")
STARTER_POOL = uid("passivelist:starters")
STARTERS = ["Pincer", "WolfJaws", "FilthyBite", "HoundBite", "SewerHide", "ThickFat", "WolfNose", "CatEyes",
            "TruffleSnout", "RavenEyes", "CatLanding", "FrogLegs", "ChickenHeart", "Distract"]
assert all(any(trophy["id"] == starter and not trophy.get("boss") for trophy in TROPHIES) for starter in STARTERS)
write("Lists/PassiveLists.lsx", "PassiveLists",
      '                <node id="PassiveList">\n' + attr("Name", "FixedString", "SkinwalkerTrophies")
      # passive lists split on commas, spell lists on semicolons
      + attr("Passives", "LSString", ",".join("SW_Start_" + trophy["id"] for trophy in TROPHIES if not trophy.get("boss")))
      + attr("UUID", "guid", POOL) + '                </node>\n'
      # first hunt only offers plain act 1 critters, the good stuff has to be hunted
      + '                <node id="PassiveList">\n' + attr("Name", "FixedString", "SkinwalkerStarters")
      + attr("Passives", "LSString", ",".join("SW_Start_" + starter for starter in STARTERS))
      + attr("UUID", "guid", STARTER_POOL) + '                </node>\n')

RESOURCES = [
    ("SW_HeartCharge", "Heart", "ShortRest", "Uses of your Heart trophy's ability left before your next short rest: "
     "1, 2 from level 7, 3 from 11, 4 from 15."),
    ("SW_EtherealStride", "Ethereal Stride", "ShortRest", "Ethereal Stride uses left before your next short rest."),
    ("SW_ColossaPounce", "Colossa Pounce", "ShortRest", "Colossa Pounce uses left before your next short rest."),
    ("SW_GildedCharge", "Gilded Charge", "ShortRest", "Gilded Charge uses left before your next short rest."),
    ("SW_CavernLeap", "Cavern Leap", "ShortRest", "Cavern Leap uses left before your next short rest."),
    ("SW_ShadowyRetreat", "Shadowy Retreat", "ShortRest", "Shadowy Retreat uses left before your next short rest."),
]
resources_xml = ""
for key, label, rest, desc in RESOURCES:
    resources_xml += ('                <node id="ActionResourceDefinition">\n'
            + f'                    <attribute id="Description" type="TranslatedString" handle="{handle(key + ":d", desc)}" version="1"/>\n'
            + f'                    <attribute id="DisplayName" type="TranslatedString" handle="{handle(key, label)}" version="1"/>\n'
            + attr("Name", "FixedString", key) + attr("ReplenishType", "FixedString", rest)
            + attr("ShowOnActionResourcePanel", "bool", "true") + attr("UUID", "guid", uid("resource:" + key))
            + '                </node>\n')
write("ActionResourceDefinitions/ActionResourceDefinitions.lsx", "ActionResourceDefinitions", resources_xml)

# hunter's memory picks at 5-15 were cut, levelling up handed out trophies that harvesting should earn
ROWS = [  # level, spells (always prepared), passives, extra selectors. 13 and up only exist with PtA
    (3, "Target_Command_Container;Target_SW_Harvest;Shout_SW_TrophyRack",
     "SW_Harvest;SW_TrophyRack;SW_FirstHunt;SW_HuntersTally",
     f"SelectPassives({STARTER_POOL},2,SkinwalkerFirstHunt)"),
    (5, "Target_EnhanceAbility", ";".join(["SW_BarbedShots", *barbed]), ""),
    (7, "", "SW_QuickChange;SW_KnowYourPrey;SW_StrongHeart", ""),
    (9, "Target_SpeakWithDead", "", ""),
    (11, "Shout_SW_BecomeTheBeast", "SW_ApexPredator;SW_BecomeTheBeast;SW_StrongerHeart;SW_FeralFlurry;SW_FeralFlurry_2", ""),
    # become the beast moved to 11. the empty row stays so saves that got it at 12 still find their row,
    # Server.lua catchUp() covers anyone who was 11 when it moved
    (12, "", "", ""),
    (13, "Target_DominateBeast", "", ""),
    (15, "", "SW_PerfectPredator;SW_MightyHeart", ""),
    (17, "Target_HoldMonster", "", ""),
    (20, "", "SW_EndlessHunt", ""),
]
progressions, spell_lists = "", ""
for level, spells, passive_names, selector in ROWS:
    selectors = []
    if spells:
        list_id = uid(f"spelllist:{level}")
        selectors.append(f"AddSpells({list_id},,,,AlwaysPrepared)")
        spell_lists += ('                <node id="SpellList">\n' + attr("Comment", "LSString", f"Skinwalker {level}")
                        + attr("Spells", "LSString", spells) + attr("UUID", "guid", list_id) + '                </node>\n')
    if selector:
        selectors.append(selector)
    progressions += ('                <node id="Progression">\n' + attr("Level", "uint8", level)
                     + attr("Name", "LSString", "Skinwalker"))
    if passive_names:
        progressions += attr("PassivesAdded", "LSString", passive_names)
    progressions += attr("ProgressionType", "uint8", 1)
    if selectors:
        progressions += attr("Selectors", "LSString", ";".join(selectors))
    progressions += (attr("TableUUID", "guid", TABLE) + attr("UUID", "guid", uid(f"progression:{level}"))
                     + '                </node>\n')
# the old level 12 list, still named as the spell's source in saves from before the move
spell_lists += ('                <node id="SpellList">\n' + attr("Comment", "LSString", "Skinwalker 12 (old)")
                + attr("Spells", "LSString", "Shout_SW_BecomeTheBeast") + attr("UUID", "guid", uid("spelllist:12"))
                + '                </node>\n')
write("Progressions/Progressions.lsx", "Progressions", progressions)
write("Lists/SpellLists.lsx", "SpellLists", spell_lists)

# picker tab titles, keyed on the selector id (otherwise the tab says "Class Passives")
titles = [("SkinwalkerFirstHunt", "First Hunt", "Choose two trophies to start your rack with."),
          ("SkinwalkerHuntersMemory", "Hunter's Memory", "Choose two trophies from hunts you remember.")]
prog_descs = ""
for selector_id, label, desc in titles:
    prog_descs += ('                <node id="ProgressionDescription">\n'
                   + f'                    <attribute id="Description" type="TranslatedString" handle="{handle("pdesc:" + selector_id + ":d", desc)}" version="1"/>\n'
                   + f'                    <attribute id="DisplayName" type="TranslatedString" handle="{handle("pdesc:" + selector_id, label)}" version="1"/>\n'
                   + attr("SelectorId", "FixedString", selector_id) + attr("UUID", "guid", uid("pdesc:" + selector_id))
                   + '                </node>\n')
write("Progressions/ProgressionDescriptions.lsx", "ProgressionDescriptions", prog_descs)

# corpse markers. tags rather than statuses since dead characters keep their tags
TAGS = {"Harvestable": uid("tag:Harvestable")}
for tag_name, tag_id in TAGS.items():
    name = "SW_" + tag_name.upper()
    tag_path = os.path.join(public_dir, "Tags", tag_id + ".lsx")
    os.makedirs(os.path.dirname(tag_path), exist_ok=True)
    open(tag_path, "w", newline="\n").write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<save>\n    <version major="4" minor="8" revision="0" build="500"/>\n'
        '    <region id="Tags">\n        <node id="Tags">\n'
        f'            <attribute id="UUID" type="guid" value="{tag_id}"/>\n'
        f'            <attribute id="Name" type="FixedString" value="{name}"/>\n'
        '            <attribute id="Description" type="LSString" value="Skinwalker corpse marker"/>\n'
        '            <attribute id="Icon" type="FixedString" value=""/>\n'
        '            <children>\n                <node id="Categories">\n                    <children>\n'
        '                        <node id="Category">\n                            <attribute id="Name" type="LSString" value="Code"/>\n'
        '                        </node>\n                    </children>\n                </node>\n            </children>\n'
        '        </node>\n    </region>\n</save>\n')

lua = "-- generated by tools/sw_gen.py\nSW = SW or {}\nSW.Subclass = \"%s\"\nSW.Slots = {%s}\nSW.Tags = {\n" % (
    SUBCLASS, ", ".join(f'"{slot}"' for slot in SLOTS))
for tag_name, tag_id in TAGS.items():
    lua += f'    {tag_name} = "{tag_id}",\n'
lua += "}\nSW.Trophies = {\n"
for trophy in TROPHIES:
    lua += (f'    {trophy["id"]} = {{ slot = "{trophy["slot"]}", tag = "{trophy["tag"]}", '
            f'name = "{text("T" + trophy["id"], trophy["name"]).split(";")[0]}", '
            f'creatures = {{{", ".join(chr(34) + creature + chr(34) for creature in trophy["creatures"])}}}, '
            f'boss = {str(bool(trophy.get("boss"))).lower()}, charge = {str(trophy.get("charge", True)).lower()}, '
            f'starter = {str(trophy["id"] in STARTERS).lower()}, '
            f'icon = "{trophy["icon"]}", '
            f'desc = "h{uid("loca:T" + trophy["id"] + ":d").replace("-", "g")}"'
            + (f', hit = "{trophy["hit"]}"' if "hit" in trophy else "")
            + (f', sight = "{trophy["aura"]}"' if "aura" in trophy else "") + ' },\n')
lua += "}\nSW.KnowTags = {%s}\n" %", ".join(f'"{tag}"' for tag in TYPES)
lua += "SW.KnockStatuses = {%s}\n" % ", ".join(f"{status} = true" for status in KNOCK_STATUSES)
lua += "SW.BossOnly = {%s}\n" % ", ".join(f"{stat_name} = true" for stat_name in BOSS_ONLY)
lua += f'SW.HeartCharge = "{uid("resource:SW_HeartCharge")}"\n'

# bestiary names come from the creature column of TROPHIES.md, e.g. "Giant spider (Spider_Giant)".
# the boss table is further down, so FOR_Owlbear ends up as the mother owlbear
md_names = {}
for line in open(os.path.join(os.path.dirname(__file__), "..", "TROPHIES.md"), encoding="utf-8"):
    match = re.match(r"\| ([^|(]+?) \(([^)]*)\) \|", line)
    if match:
        for stat in re.findall(r"[A-Z][A-Za-z_]+", match.group(2)):
            md_names[stat] = match.group(1)
used = sorted({creature for trophy in TROPHIES for creature in trophy["creatures"]})
lua += "SW.Creatures = {\n" + "".join(f'    {creature} = "{md_names.get(creature, creature)}",\n' for creature in used) + "}\n"
lua_dir = os.path.join(root, "Mods", FOLDER, "ScriptExtender", "Lua")
os.makedirs(lua_dir, exist_ok=True)
open(os.path.join(lua_dir, "Trophies.lua"), "w", newline="\n").write(lua)

from xml.sax.saxutils import escape
os.makedirs(os.path.join(root, "Localization", "English"), exist_ok=True)
open(os.path.join(root, "Localization", "English", "Skinwalker.xml"), "w", encoding="utf-8", newline="\n").write(
    '<?xml version="1.0" encoding="utf-8"?>\n<contentList>\n'
    + "".join(f'  <content contentuid="{loca_handle}" version="1">{escape(value)}</content>\n'
              for loca_handle, value in loca.items())
    + "</contentList>\n")
print(len(TROPHIES), "trophies,", len(loca), "strings")

# Skinwalker trophy list

Every eligible creature gives 2 to 4 options, so a kill always comes with a real choice. Creature names come
from the game's stats (Gustav/Shared Character.txt, pulled 2026-12-12). Variants that inherit from a name count
as that creature (Bear_Brown counts as Bear). "Built" = in the pak, with any difference from the effect text noted.

## Slot baselines

No tiers: every trophy in a slot is a sidegrade worth about the same, trading die size against how strong its
rider is. Boss trophies are the only upgrades.

| Slot | Baseline |
|---|---|
| Claws (action, works with Extra Attack) | 1d8 + a normal rider. 1d10 with a minor rider, 1d6 with a strong one |
| Jaws (bonus action after a melee hit) | 1d6 + a normal rider, same trade (1d8 minor, 1d4 strong) |
| Hide | one of +1 AC, one resistance, +1 max HP per ranger level, or an equal small effect |
| Senses | one sense or a +2-sized bonus |
| Legs | a movement perk, or a charge/leap usable every turn only if it costs an action or has no AoE control |
| Heart (once per short rest) | about a 2nd level spell |

Riders: always a save against your spell DC, 1 turn long unless the row says otherwise. One rider per turn in
total: the first claw, bite or Barbed Shots hit each turn carries its rider, later ones only do damage.
Minor = shove, -3 m movement, disadvantage on the next attack, a save-or-1d4 extra damage. Normal = Prone,
Poisoned, Bleeding, Frightened. Strong = Restrained, Blinded, can't move. Riders are what Barbed Shots puts on arrows.
Hide caps from DESIGN.md still apply: never above +1 AC (+2 boss), one resistance, never immunity.

## Wildlife

| Creature (stats name) | Slot | Trophy | Effect | Built |
|---|---|---|---|---|
| Wolf (Wolf) | Jaws | Wolf Bite | 1d6 piercing, Str save or Prone | yes |
| | Senses | Wolf Nose | advantage on Perception | yes |
| | Heart | Pack Howl | bonus action, allies within 9 m add 1d4 to attack rolls for 2 turns | yes |
| Dire wolf (Wolf_Dire) | Jaws | Dire Bite | 1d8 piercing, Str save or Prone, +1d4 piercing if an ally is next to the target | yes, the +1d4 isn't a rider, so it doesn't count toward one rider per turn and isn't on Barbed Shots |
| | Senses | Pack Alert | you and allies within 9 m can't be Surprised | yes, a 9 m aura on you |
| | Heart | Alpha Howl | enemies within 6 m, Wis save or Frightened 1 turn | yes |
| Bear (Bear_Black and all bears) | Claws | Bear Claws | 1d10 slashing, Str save or shoved 3 m | yes |
| | Hide | Hive Hide | melee attackers that hit you take 1d4 piercing (bees in the fur) | yes |
| | Heart | Honey Feast | bonus action, heal 1d10 + ranger level and end Poisoned | yes, was Hibernate (same ids) |
| Cave bear (Bear_Cave) | Hide | Bear Hide | +1 max HP per ranger level | yes |
| | Heart | Maul | action, two claw-style hits for 1d8 each, Str save or Prone | yes |
| Boar (Boar) | Hide | Boar Hide | +1 AC | yes |
| | Legs | Boar Charge | move up to 6 m in a line and attack, Str save or Prone | yes, the gore is 1d6 piercing like the game's boar |
| | Heart | Relentless | drop to 1 HP instead of 0, once per long rest (not short) | yes, uses the half-orc's Relentless Endurance status, so a half-orc gets one use, not two |
| Hell boar (Boar_Hell) | Hide | Hellhide | fire resistance | yes |
| | Jaws | Burning Tusks | 1d6 piercing, Dex save or Burning | yes |
| | Legs | Hellfire Charge | Boar Charge that leaves a fire surface along the path | yes, but the fire patch (2 m) is where you stop, not along the whole path |
| Giant badger (Badger_Giant) | Claws | Digging Claws | 1d10 slashing, -3 m movement | yes, Dex save |
| | Legs | Dig In | can't be shoved or knocked Prone if you haven't moved this turn | yes, in combat only: put on at the start of your turn, gone once you move (Prone immunity + Grounded) |
| Hyena (Hyena) | Jaws | Scavenger Bite | 1d6 piercing, +1d4 if the target is below half HP | yes |
| | Heart | Rampage | when your melee hit drops a creature, move half speed and bite for free | yes, as 4.5 m movement plus an extra bonus action and Jaws Ready; the bite needs a Jaws trophy worn |
| | Senses | Smell Weakness | +2 to attack rolls against Bleeding creatures (Gaping Wound counts) | yes |
| | Legs | Hyena Lope | +3 m movement | yes |
| Dog, mastiff (Mastiff, Dog) | Jaws | Hound Bite | 1d6 piercing, Str save or held: can't move until your next turn | yes, held is a plain can't move (the game has no "can't move away from you") |
| | Senses | Watchdog | can't be Surprised | yes |
| Bat (Bat) | Senses | Bat Ears | blindsight 3 m (fight blinded or in darkness, notice invisible) | yes, Blind Fighting's boosts plus a 3 m See Invisibility aura (Dex save or revealed) |
| | Jaws | Blood Bite | 1d8 piercing, you regain 1 HP | yes |
| Raven (Raven) | Heart | Distract | bonus action, a target within 9 m has disadvantage on its attacks until its next turn | yes |
| | Senses | Raven Eyes | +2 to Perception | yes |
| Dire raven (Raven_Dire) | Jaws | Eye Peck | 1d8 piercing, disadvantage on its next attack | yes, Dex save |
| | Heart | Take Wing | fly up to 9 m, no opportunity attacks | yes, bonus action |
| | Senses | Carrion Sense | Harvest works on corpses up to 9 m away | yes, the Harvest spell itself gets 9 m range while worn (UnlockSpellVariant), still one button |
| Shadow-cursed raven (Raven_ShadowCursed) | Senses | Shadow Eyes | Devil's Sight: see normally in magical darkness, darkvision 12 m | yes, the game's Devil's Sight boosts, which have no range: it sees through magical darkness at any distance |
| | Hide | Cursed Feathers | necrotic resistance | yes |
| Eagle (Eagle, GiantEagle) | Senses | Eagle Eye | +1 to ranged attack rolls | yes |
| | Legs | Dive | jump up to 9 m, your next attack this turn deals +1d4 | yes, costs what a normal jump costs |
| Giant rat (Rat_Giant, Rat) | Jaws | Filthy Bite | 1d6 piercing, Con save or Poisoned | yes |
| | Hide | Sewer Hide | poison resistance | yes |
| Snake (Snake_Viper) | Jaws | Viper Fangs | 1d6 piercing, Con save or 1d4 poison | yes |
| | Heart | Shed Skin | bonus action, end Poisoned, Restrained or Webbed on yourself | yes |
| Frog (Frog) | Legs | Frog Legs | +4.5 m jump distance | yes |
| | Hide | Slick Skin | advantage on saves against Restrained and Webbed | yes, via the game's RESTRAINED_ADV tag (saves that check it: Web, Entangle and the like) |
| Crab (Crab) | Hide | Crab Shell | bludgeoning resistance | yes |
| | Claws | Pincer | 1d6 bludgeoning, Str save or can't move next turn | yes |
| Cat (Cat) | Legs | Cat's Landing | falls never knock you Prone, half falling damage | yes |
| | Senses | Cat Eyes | darkvision 12 m, advantage on Stealth in darkness or shadow | yes |
| Tressym (Tressym) | Senses | Tressym Eyes | notice invisible creatures within 6 m | yes, 6 m See Invisibility aura (Dex save or revealed) |
| | Legs | Tressym Glide | no falling damage, and a jump or leap that drops you 3 m or more gives advantage on your next melee attack this turn | yes, melee instead of "next to an enemy"; Lua compares your height before and after the spell |
| Chicken (Chicken) | Heart | Chicken Heart | below half HP, Disengage for free | yes, uses the Heart charge, only on enemy hits |
| | Senses | Early Riser | magic can't put you to sleep, and at the start of your turn you wake sleeping allies within 3 m | yes, the elf's sleep immunity |
| Ox (Ox) | Legs | Sure-Footed | advantage on saves against Prone and being shoved | half: advantage against slipping Prone (ice, grease) and +3 Athletics. In the 2024 rules a shove is a Str/Dex save, so Athletics no longer helps against it |
| | Hide | Ox Hide | advantage on Constitution saves (concentration too) | yes |
| Pig (Pig) | Senses | Truffle Snout | +5 to Perception for finding hidden objects and traps | yes, as advantage (the Dungeon Delver feat's boost) instead of +5 |
| | Hide | Thick Fat | cold resistance | yes |
| Deep rothe (Deep_Rothe) | Legs | Rothe Charge | same as Boar Charge | yes, the gore is 1d6 piercing like the game's boar |
| | Hide | Rothe Hide | +1 AC while an ally is within 2 m of you | yes, checked when you move or start a turn, not when the ally moves |
| | Senses | Underdark Eyes | darkvision 12 m, magical darkness doesn't blind you while you're in it | yes, instead of seeing through it within 3 m: the game's darkness boosts have no range |

## Spiders and creepers

| Creature | Slot | Trophy | Effect | Built |
|---|---|---|---|---|
| Giant spider (Spider_Giant) | Senses | Spider Eyes | darkvision 12 m, and invisible enemies standing in a web within 18 m are revealed (Dex save) | yes, an 18 m See Invisibility aura that only reaches creatures in webs |
| | Jaws | Spider Fangs | 1d6 piercing, Con save or Poisoned 2 turns | yes |
| | Legs | Scuttle | bonus action leap up to 9 m onto ledges | yes |
| Phase spider (Spider_Phase) | Heart | Phase Step | bonus action teleport 9 m | yes |
| | Jaws | Phase Fangs | 1d6 piercing plus 1d4 psychic, no save | yes |
| | Senses | Ethereal Sight | notice invisible creatures within 3 m | yes, 3 m See Invisibility aura (Dex save or revealed) |
| | Legs | Spring Legs | jump distance doubled | yes |
| Sword spider (Spider_Sword) | Legs | Blade Legs | Scuttle, plus no falling damage | yes |
| | Claws | Blade Limbs | 1d8 slashing, Con save or Bleeding 2 turns | yes |
| | Hide | Spider Plates | once per turn, a creature that hits you in melee makes a Dex save or can't move until the end of its next turn | yes |
| Ettercap (Ettercap) | Heart | Ettercap Web | cast Web, no slot | yes |
| | Claws | Ettercap Claws | 1d8 slashing, Con save or Poisoned | yes |
| | Legs | Web Walker | webs and web surfaces don't slow or stick you | yes |

## Underdark and monsters

| Creature | Slot | Trophy | Effect | Built |
|---|---|---|---|---|
| Owlbear (Owlbear, FOR_Owlbear) | Claws | Owlbear Talons | 1d10 slashing, Str save or shoved 3 m and Prone | yes |
| | Hide | Owlbear Hide | slashing resistance | yes |
| | Heart | Rending Hug | grab a Large or smaller target, Str save or Restrained 1 turn | yes, action; no size limit (couldn't find a size condition to trust) |
| Owlbear cub (Owlbear_Cub) | Legs | Tumble | standing up from Prone costs no movement | yes, gives back half your movement when Prone comes off |
| | Jaws | Cub Nip | 1d6 piercing, Str save or shoved 1.5 m | yes |
| Worg (Worg) | Jaws | Worg Bite | 1d6 piercing, Con save or Bleeding | yes, Bleeding 1 turn |
| | Senses | Worg Senses | +1 to hit Lightly or Heavily Obscured creatures, advantage on Perception in the dark | yes |
| | Legs | Run Down | after a melee hit, +3 m movement this turn | yes |
| | Hide | Dark Pelt | advantage on Stealth | yes |
| Hook horror (HookHorror) | Claws | Hooks | 1d8 piercing, Str save or pulled 1.5 m to you and Prone | yes |
| | Senses | Echolocation | blindsight 3 m | yes, same as Bat Ears |
| | Hide | Hook Horror Shell | piercing resistance | yes |
| Minotaur (Minotaur) | Legs | Gore Charge | 6 m dash and gore for 1d6 piercing, Str save or pushed 3 m and Prone | yes |
| | Heart | Reckless Fury | advantage on your attacks this turn, attacks on you have advantage until your next turn | yes, bonus action, the minotaur's Reckless Roar status for 1 turn |
| | Senses | Labyrinth Sense | can't be Surprised, +2 to Perception | yes |
| Shadow mastiff (Shadow_Mastiff) | Senses | Shadow Sight | superior darkvision 24 m | yes, same boost as Shadow Eyes |
| | Hide | Shadow Fur | necrotic resistance | yes |
| | Heart | Shadow Blend | bonus action, Invisible while in darkness until you attack | yes, the game's own Shadow Blend |
| | Jaws | Shadow Bite | 1d6 piercing, Wis save or Frightened | yes |
| Mimic (Mimic) | Heart | Disguise | pass for a chest until you attack or cast, the attack out of it deals +2d6 | yes, as Invisible until you attack or cast (moving is fine); you don't turn into a chest |
| | Jaws | Acid Maw | 1d6 piercing, Con save or 1d4 acid | yes |
| | Hide | Sticky Skin | melee attackers that hit you: Str save or Disarmed, once per turn | yes, Disarm is the game's DISARM status (weapon dropped) |
| Gremishka (Gremishka) | Heart | Spell Snack | reaction when a spell damages you: gain temp HP equal to 3 x spell level | yes, automatic (no reaction prompt), uses the Heart charge, cantrips give nothing, enemy spells only |
| | Hide | Arcane Hide | force resistance | yes |
| Alioramus (Alioramus) | Jaws | Raptor Bite | 1d6 piercing, Con save or Gaping Wound 3 turns: 1d4 slashing at the start of each of its turns, healing doesn't end it, counts as Bleeding | yes, bloodless types (undead, constructs, elementals, plants, oozes) skip it |
| | Legs | Raptor Sprint | +3 m movement | yes |
| Dilophosaurus (Dilophosaurus) | Heart | Venom Spit | 6 m, Con save or Blinded 1 turn | yes, action |
| | Senses | Ambush Eyes | +2 to initiative | yes |
| | Hide | Acid-Proof Hide | acid resistance | yes |

## Fiends (only the mindless ones)

| Creature | Slot | Trophy | Effect | Built |
|---|---|---|---|---|
| Merregon (Merregon) | Hide | Merregon Mail | +1 AC and fire resistance | yes |
| | Heart | Faceless Guard | reaction when an ally within 1.5 m is attacked: swap places and take the attack | yes, as a reaction that gives the attack Disadvantage (Protection style); no swap, a reaction can't redirect a hit |

## Aberrations (monster-shaped, 2026-12-16)

| Creature | Slot | Trophy | Effect | Built |
|---|---|---|---|---|
| Cloaker (Cloaker) | Heart | Phantasms | bonus action, two illusory copies of you like Mirror Image (+3 AC each, one pops on every miss), 10 turns | yes, Mirror Image's own statuses minus the third copy |
| | Jaws | Engulfing Bite | 1d6 piercing, Con save or Blinded until the end of its next turn | yes |
| Intellect devourer (IntellectDevourer) | Heart | Devour Intellect | action, touch, Int save or Stunned 1 turn | yes, 1.5 m like the devourer's own |
| | Hide | Brain Carapace | psychic resistance | yes |

## Fey (only the meenlock, the designer's pick, 2026-12-16)

| Creature | Slot | Trophy | Effect | Built |
|---|---|---|---|---|
| Meenlock (Meenlock) | Claws | Meenlock Claws | 1d8 slashing, Con save or Frightened 1 turn, frozen in place | yes, BG3's Frightened already stops movement. The meenlock's own is 3d4 and Paralyzed 2 turns |
| | Heart | Shadow Teleport | bonus action, teleport up to 16 m, only onto a Lightly or Heavily Obscured spot | yes, the meenlock's own sounds and landing rule, vanilla range (the 2024 mod cuts the meenlock's to 9 m) |

## Bosses (any level, one worn, two with Apex Predator at 11)

| Creature | Slot | Trophy | Effect |
|---|---|---|---|
| Phase spider matriarch (Spider_Phase_Queen) | Heart | Brood Mother | uses the Heart charge (once per short rest), summon 2 phase spiderlings for 3 turns |
| | Legs | Ethereal Stride | Phase Step twice per short rest |
| | Hide | Matriarch Carapace | +2 AC |
| Mother owlbear (FOR_Owlbear) | Claws | Matriarch Talons | 1d12 slashing, Con save or Bleeding 2 turns and Prone |
| | Hide | Thick Plumage | +2 AC |
| Bulette (Bulette) | Legs | Deadly Leap | once per short rest, bonus action, leap up to 9 m. Enemies within 3 m of the landing take 2d8 bludgeoning and fall Prone, Dex save for half and no Prone |
| | Hide | Bulette Plates | +2 AC |
| | Senses | Tremorsense | blindsight 3 m, can't be Blinded or Surprised, advantage on Perception |
| | Jaws | Bulette Bite | 1d10 piercing, Str save or Prone |
| Displacer beast (DisplacerBeast) | Hide | Displacement | in combat, the first attack against you each round has disadvantage (Cloak of Displacement's status, gone after the first attack, back on your turn) |
| | Claws | Tentacle Lash | 1d10 bludgeoning, 3 m reach, Str save or shoved 3 m and Prone |
| | Heart | Displacement Strike | bonus action + Heart charge, teleport with a creature within 3 m to a spot up to 18 m away, leave a 1 HP illusory displacer beast for 3 turns; the creature makes an Int save, 3d8 psychic (half on a save) |
| | Legs | Pounce | after using half your movement, your first melee hit deals +1d8 slashing, Str save or Prone |
| Alioramus Colossa (WYR_Alioramus_Female) | Heart | Frenzy Musk | uses the Heart charge, bonus action, you (not allies) resist all damage except psychic for 2 turns |
| | Legs | Colossa Pounce | twice per short rest, bonus action leap up to 6 m onto a target, enemies within 3 m of the landing make a Str save or go Prone. No landing damage |
| | Jaws | Colossa Bite | 1d8 piercing, Str save or Prone and -3 m movement |
| | Hide | Colossa Scales | damage you take is reduced by 2 |
| Gilded minotaur (LOW_DevilsFee_Minotaur) | Heart | Mammon's Hold | uses the Heart charge, action, melee touch, Con save or turned to gold for 1 turn (can't move or act, resists all damage) |
| | Legs | Gilded Charge | twice per short rest, action, 9 m charge, 2d8 piercing to everyone hit in the line, Str save or pushed 3 m and Prone |
| | Claws | Gilded Horns | 1d12 piercing, Str save or pushed 3 m and Prone |
| | Hide | Golden Hide | +2 AC |
| Ancient hook horror (HookHorror_boss) | Claws | Ancient Hooks | 1d12 piercing, Str save or pulled 1.5 m to you and Prone |
| | Hide | Ancient Shell | +2 AC |
| | Senses | Deep Echo | blindsight 6 m (6 m darkvision and a 6 m See Invisibility aura), can't be Blinded |
| | Legs | Cavern Leap | twice per short rest, bonus action, jump up to 9 m |
| Shadow mastiff alpha (Shadow_Mastiff_Alpha) | Hide | Shadow Veil | while Lightly or Heavily Obscured, resistance to bludgeoning, piercing and slashing |
| | Legs | Shadowy Retreat | twice per short rest, bonus action, only while obscured: Disengage and turn Invisible until you attack or cast |
| Spectator (Spectator, Spectator_Strong) | Heart | Eye Ray | action, 18 m, pick a ray: paralyzing (Con save or Paralyzed 1 turn), fear (Wis save or Frightened 2 turns) or wounding (3d10 necrotic, Con save for half) |
| | Jaws | Gazing Bite | 1d8 piercing, the target has disadvantage on saves against you until the end of your next turn |
| | Senses | Paranoia | can't be Surprised, advantage on saves against Stunned, Paralyzed and Frightened (a failed save is rolled again in Lua, the stun never lands if the second one passes) |
| Red dragon, Qudenos (Dragon_AdultRed) | Claws | Red Talon | 1d12 slashing, Dex save or Burning. While worn, advantage on Sleight of Hand |
| | Hide | Red Scales | fire resistance, melee attackers that hit you take 1d6 fire |
| | Senses | Dread Sense | advantage on attacks against Frightened creatures within 9 m |
| | Heart | Fire Breath | action, 9 m cone, 6d6 fire, Dex save for half. Doesn't scale |

The colossa, the gilded minotaur and the mastiff alpha inherit from a plain trophy creature, but their bodies only offer
their own boss trophies, not the plain alioramus, minotaur or shadow mastiff ones. The ancient hook horror comes from
Extra Encounters Plus; without that mod it just never shows up.

## Left out, and why

- Humanoid-shaped and can talk (the designer's rule since 2026-12-16, monster-shaped ones are fair game even if they
  talk): harpies, mind flayers, myconids, wood woads, driders, imps, quasits, humanoid devils and demons, cambions,
  djinn, azers, sahuagin, gnolls, dragonborn and kobolds. Qudenos in his act 3 dragonborn body counts as one of these.
- Not ruled on yet: flumphs. Beholders proper: only the spectator is built.
- Undead and fey (the meenlock is the one fey that's in): skeletons, ghouls, shadows, ghosts, dryads, hags, redcaps,
  Dribbles the fey mastiff, and Ansur the bronze dragon (his race is SkeletalDragon, tagged UNDEAD: undead parts are
  rotten, the designer's call).
- Constructs (steel watchers, golems, Grym, scarecrows, animated armour): out, the designer's call.
- Nothing without a body you could skin or carve: all elementals (mephits too, they burst when they die),
  oozes and jellies, and plants (blights, shambling mounds, shadow vines, corpse flowers). The designer's call.
- Squirrels and sheep: nothing worth taking that another creature doesn't already give.
- Every creature on the list gives at least 2 options, and never two in the same slot (designer's rule).
- Never in the game world (only in unused stats): polar bear, deer, panther, vulture, wolf spider, vampire squid,
  lemure and manes. Their best trophies moved to real creatures (checked 2026-12-13), the rest were dropped.
  Bear variants get the plain Bear trophies only for slots they don't have their own trophy in:
  cave bear = Bear Claws (its own Bear Hide and Maul).
- Every creature needs at least one trophy of its own (designer's rule, 2026-12-16). Shared or plain ones are fine
  next to it. sw_gen.py stops the build when a creature has none.

## Changes needed in the built ones
- Done in stage 3: Spider Fangs 1d6. Dice since the 2026-12-13 balance pass are in BALANCE.md, Applied.
- The five matriarch and mother owlbear boss trophies are built since stage 3. The bulette and displacer beast
  became bosses on 2026-12-13 (BALANCE.md, Boss upgrade), same ids, their old level-up pick passives kept.
- Magma Skin (magma mephit) was built in stage 1 and has to come out: no elementals any more.

Count: 42 creatures, 107 trophies, plus 34 boss ones from 10 bosses. Cave bears also get the plain Bear trophy in slots where they have none of their own.

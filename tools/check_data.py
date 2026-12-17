import glob, os, re, sqlite3, sys
import xml.etree.ElementTree as ET

# offline sanity check: lsx parses, stats lines are well formed, every name we point at exists
# (ours, or vanilla/AIO via the bg3-dev stats kb), every loca handle has a string
root = sys.argv[1]
KB = r"C:\Users\rboon\Tools\bg3-dev-mcp\kb\kb.sqlite"
GAMESTATS = r"C:\Users\rboon\BG3 Modpack Staging\v13\.cache\gamestats"
bad = []

for lsx_path in glob.glob(os.path.join(root, "**", "*.lsx"), recursive=True):
    try:
        ET.parse(lsx_path)
    except ET.ParseError as err:
        bad.append(f"{lsx_path}: {err}")

loca = {content.get("contentuid"): content.text
        for content in ET.parse(glob.glob(os.path.join(root, "Localization", "English", "*.xml"))[0]).getroot()}

ours, refs, costs = {}, [], []
icons = set(open(os.path.join(os.path.dirname(__file__), "vanilla_icons.txt")).read().split())
fx = set(open(os.path.join(os.path.dirname(__file__), "vanilla_fx.txt")).read().split())
line_re = re.compile(r'^(new entry "[^"]+"|type "\w+"|using "[^"]+"|data "\w+" "[^"]*")$')
for stats_path in glob.glob(os.path.join(root, "Public", "*", "Stats", "Generated", "Data", "*.txt")):
    entry_name = None
    for line_no, line in enumerate(open(stats_path, encoding="utf-8").read().splitlines(), 1):
        if not line:
            continue
        if not line_re.match(line):
            bad.append(f"{os.path.basename(stats_path)}:{line_no} odd line: {line}")
            continue
        match = re.match(r'new entry "(.+)"', line)
        if match:
            entry_name = match.group(1)
            ours[entry_name] = {}
            continue
        match = re.match(r'using "(.+)"', line)
        if match:
            refs.append((entry_name, "using", match.group(1)))
        match = re.match(r'data "(\w+)" "(.*)"', line)
        if match:
            field, value = match.groups()
            ours[entry_name][field] = value
            if field in ("DisplayName", "Description") and value.split(";")[0] not in loca:
                bad.append(f"{entry_name}.{field}: no loca for {value}")
            # a missing icon only shows up as a yellow swirl in game
            if field == "Icon" and value and value not in icons:
                bad.append(f"{entry_name}.Icon: no vanilla icon {value}")
            if field == "UseCosts":
                costs += [(entry_name, cost.split(":")[0]) for cost in value.split(";") if cost.startswith("SW_")]
            # looks are only ever borrowed from vanilla, a typo there just plays nothing
            if re.search(r"Effect|Sound|Animation", field):
                bad += [f"{entry_name}.{field}: not a vanilla effect or sound: {token}"
                        for token in re.split(r"[,;]", value) if token and token not in fx]
            if value.count("(") != value.count(")"):
                bad.append(f"{entry_name}.{field}: unbalanced parens")
            # a 35-way "or" condition hung the main menu load for minutes, split those up
            if value.count(" or ") > 10 or len(value) > 2000:
                bad.append(f"{entry_name}.{field}: expression too big ({len(value)} chars, {value.count(' or ')} ors)")
            for ref_name in re.findall(r"(?:UnlockSpell\(|ApplyStatus\((?:SELF,|SWAP,)?|RemoveStatus\((?:SELF,)?"
                                       r"|HasStatus\(')([A-Z][A-Za-z_0-9]+)", value):
                refs.append((entry_name, field, ref_name))
            for ref_name in re.findall(r"HasPassive\('(\w+)'", value):
                refs.append((entry_name, field, ref_name))
            if field in ("ContainerSpells", "SpellContainerID"):
                refs += [(entry_name, field, ref_name) for ref_name in value.split(";") if ref_name]

# OnDamaged runs with the attacker as source, so SELF lands on whoever hit you. no target = the owner.
# sticky skin and spider plates are meant for the attacker
for name, fields in ours.items():
    if name in ("SW_T_StickySkin", "SW_T_SpiderPlates"):
        continue
    if "OnDamaged" in fields.get("StatsFunctorContext", "") and "SELF," in fields.get("StatsFunctors", ""):
        bad.append(f"{name}.StatsFunctors: SELF in an OnDamaged passive hits the attacker")
# a status put on the attacker from OnDamaged has the attacker as its source, so its save would use their DC
for name, fields in ours.items():
    if "OnDamaged" not in fields.get("StatsFunctorContext", ""):
        continue
    for status in re.findall(r"ApplyStatus\(SELF,(\w+)", fields.get("StatsFunctors", "")):
        if "SourceSpellDC()" in ours.get(status, {}).get("OnApplyFunctors", ""):
            bad.append(f"{name}: {status} rolls its save against the attacker's own DC")

resources = set()
for lsx_path in glob.glob(os.path.join(root, "Public", "*", "**", "*.lsx"), recursive=True):
    for attr in ET.parse(lsx_path).getroot().iter("attribute"):
        if attr.get("id") in ("Spells", "PassivesAdded"):
            refs += [(os.path.basename(lsx_path), attr.get("id"), ref_name)
                     for ref_name in attr.get("value").split(";") if ref_name]
        if attr.get("id") == "Passives":
            # the game reads a semicolon passive list as empty, no error anywhere
            if ";" in attr.get("value"):
                bad.append(f"{lsx_path}: PassiveList Passives must be comma separated")
            refs += [(os.path.basename(lsx_path), "Passives", ref_name)
                     for ref_name in attr.get("value").split(",") if ref_name]
        if attr.get("id") == "Name" and "ActionResourceDefinitions" in lsx_path:
            resources.add(attr.get("value"))
        if attr.get("type") == "TranslatedString" and attr.get("handle") not in loca:
            bad.append(f"{lsx_path}: no loca for {attr.get('handle')}")

# the designer's rule: a creature offers at most one trophy per slot (boss trophies count separately)
seen = {}
for lua_path in glob.glob(os.path.join(root, "Mods", "*", "ScriptExtender", "Lua", "Trophies.lua")):
    for match in re.finditer(r'(\w+) = \{ slot = "(\w+)".*?creatures = \{([^}]*)\}.*?boss = (\w+)', open(lua_path).read()):
        trophy, slot, creatures, boss = match.groups()
        for creature in re.findall(r'"(\w+)"', creatures):
            other = seen.setdefault((creature, slot, boss), trophy)
            if other != trophy:
                bad.append(f"{creature} offers two {slot} trophies: {other} and {trophy}")

    # designer's rule: every heart costs the heart charge. relentless is the one long rest passive
    for heart in re.findall(r'(\w+) = \{ slot = "Heart"', open(lua_path).read()):
        if heart == "Relentless":
            continue
        passive = ours.get("SW_T_" + heart, {})
        if "ActionResource(SW_HeartCharge" not in passive.get("Boosts", ""):
            bad.append(f"SW_T_{heart}: heart doesn't give SW_HeartCharge")
        unlocks = re.findall(r"Unlock(?:Spell|Interrupt)\((\w+)\)", passive.get("Boosts", ""))
        for spell in unlocks:
            cost = ours.get(spell, {})
            if "SW_HeartCharge" not in cost.get("UseCosts", "") + cost.get("Cost", ""):
                bad.append(f"{spell}: heart spell doesn't cost SW_HeartCharge")
        if not unlocks and "SW_HeartCharge" not in passive.get("Conditions", ""):
            bad.append(f"SW_T_{heart}: heart passive doesn't check SW_HeartCharge")

# without the flag the hotbar unrolls a container into its children (eye ray did)
for name, fields in ours.items():
    if fields.get("ContainerSpells") or fields.get("SpellContainerID"):
        if "IsLinkedSpellContainer" not in fields.get("SpellFlags", ""):
            bad.append(f"{name}: container spell without IsLinkedSpellContainer")

# two trophies with the same name look like one listed twice in the level-up picker and the rack
names = {}
for name, fields in ours.items():
    if name.startswith("SW_T_") and fields.get("DisplayName"):
        shown = loca.get(fields["DisplayName"].split(";")[0])
        other = names.setdefault(shown, name)
        if other != name:
            bad.append(f"{other} and {name} are both called {shown}")

# the stats kb and the unpacked game stats only exist on the PC this is built on, elsewhere skip those checks
stats_kb = sqlite3.connect(KB) if os.path.exists(KB) else None
def known(name):
    return name in ours or stats_kb is None or stats_kb.execute("select 1 from stats_content where c0=?", (name,)).fetchone()
bad += [f"{who}.UseCosts: no resource {name}" for who, name in costs if name not in resources]
for who, field, name in refs:
    # status groups (RemoveStatus(SG_Poisoned)) aren't stats entries
    if not known(name) and not name.startswith("SG_"):
        bad.append(f"{who}.{field}: unknown {name}")

# a container field picked up through "using" turns the hotbar button into an empty spell panel.
# the kb json has no SpellContainerID, so vanilla comes from the unpacked game stats
vanilla = {}
for stats_path in glob.glob(os.path.join(GAMESTATS, "*", "Public", "*", "Stats", "Generated", "Data", "Spell_*.txt")):
    current = None
    for line in open(stats_path, encoding="utf-8", errors="replace"):
        match = re.match(r'(new entry|using|data) "([^"]+)"(?: "(.*)")?', line)
        if not match or (current is None and match.group(1) != "new entry"):
            continue
        if match.group(1) == "new entry":
            current = vanilla[match.group(2)] = {}
        elif match.group(1) == "using":
            current["using"] = match.group(2)
        else:
            current[match.group(2)] = match.group(3)
parents = {who: name for who, field, name in refs if field == "using"}
for name, fields in ours.items():
    if not name.startswith(("Shout_", "Target_", "Projectile_", "Rush_", "Zone_", "Teleportation_", "Throw_")):
        continue
    for key in ("ContainerSpells", "SpellContainerID"):
        parent = parents.get(name)
        while parent and key not in fields:
            above = ours.get(parent) or vanilla.get(parent, {})
            if key in above:
                if above[key]:
                    bad.append(f"{name}: inherits {key} from {parent}, blank it or use another base")
                break
            parent = parents.get(parent) or above.get("using")

print("\n".join(bad) if bad else f"data ok: {len(ours)} stats entries, {len(refs)} references, {len(loca)} strings")
sys.exit(1 if bad else 0)

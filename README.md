# Skinwalker

Source for Skinwalker, a trophy hunting ranger subclass for Baldur's Gate 3. Kill a beast or monster, take a piece of it, wear it and fight like it. Needs Script Extender and Compatibility Framework.

`mod` is the mod as it goes in the pak. Almost everything data side (stats, statuses, spells, loca and `Lua/Trophies.lua`) is written by `tools/sw_gen.py`, so change that instead of the generated files. `TROPHIES.md` is the full trophy list it reads creature names from. `tools/check_data.py` checks the result against the game's stats.

`build.sh` regenerates, syntax checks the Lua, runs the checks and packs `Skinwalker.pak` with LSLib's Divine (set `DIVINE` to your Divine.exe). Run it from Git Bash.

MIT licensed, see LICENSE. Subclass design by my girlfriend, who also made School of the Fractured Mind.

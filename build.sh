#!/bin/sh
# regenerates the data, checks the Lua, packs Skinwalker.pak. run from Git Bash in this folder
set -e
cd "$(dirname "$0")"
DIVINE=${DIVINE:-/c/Users/rboon/Tools/Divine/Divine.exe}
HERE=$(pwd -W)
STAGE="$HERE/build"

python -I tools/sw_gen.py "$HERE/mod"

# luac is 5.1, SE is 5.4: swap // so the parser takes it
mkdir -p .luacheck
for f in mod/Mods/*/ScriptExtender/Lua/*.lua; do
    sed 's#//#/#g' "$f" > .luacheck/check.lua
    luac -p .luacheck/check.lua || { echo "lua syntax error in $f"; exit 1; }
done
rm -rf .luacheck

python -I tools/check_data.py "$HERE/mod"

rm -rf build
cp -r mod build
for f in build/Public/*/Tags/*.lsx; do
    # Divine wants absolute paths
    "$DIVINE" -g bg3 -a convert-resource -s "$HERE/$f" -d "$HERE/${f%.lsx}.lsf" >/dev/null
    rm "$f"
done
"$DIVINE" -g bg3 -a convert-loca -s "$STAGE/Localization/English/Skinwalker.xml" -d "$STAGE/Localization/English/Skinwalker.loca" >/dev/null
rm build/Localization/English/Skinwalker.xml
"$DIVINE" -g bg3 -a create-package -s "$STAGE" -d "$HERE/Skinwalker.pak" -c lz4 >/dev/null
rm -rf build
ls -l Skinwalker.pak

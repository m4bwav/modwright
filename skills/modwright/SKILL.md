---
name: modwright
description: "Mod any PC game safely and prove it works: find the install, engine and runtime (Unity Mono/IL2CPP, Unreal, Godot, GameMaker, Source...), stop at anti-cheat, back up saves with SHA-256 hashes first, decompile before naming a patch target, pick the loader (BepInEx, MelonLoader, UE4SS, Harmony), prove the mod loaded from the loader log, check EULA and mod policy, prepare a Workshop VDF or Thunderstore manifest without uploading. Source maps: check props against the clip brushes they stand for (mirrored escalators, ramps). mw.py scan, backup, restore, proof, publish-prep, source-align, gmod-sprite-npc (DrGBase 2D sprite NPC addon from frame folders). Use on 'mod this game', 'my escalator/ramp prop is flipped', 'make a BepInEx plugin', 'which mod loader', 'did my mod load', 'back up my saves before modding', 'upload my mod to the Workshop'. Not for Minecraft (minewright), Roblox (roblox-agent), MADNESS Project Nexus (madnesswright) or mod art (artwright, pixelwright, polywright)."
---

# Modwright

The safety and proof layer every game mod needs. A mod is done only when a loader log line names it and the owner has seen it work in game.

`MW` means `python "<this folder>/scripts/mw.py"` (Python 3.9+, stdlib). Commands print JSON. Exit 0 ok, 1 check failed, 2 anti-cheat (stop), 3 bad input.

## Route first

- Minecraft (Forge, Fabric, NeoForge): minewright. Roblox: roblox-agent. MADNESS Project Nexus: madnesswright (the worked per-game recipe this skill generalises).
- Textures, sprites, models for the mod: artwright, pixelwright, polywright.
- Garry's Mod 2D pixel sprite NPCs (DrGBase nextbots): read [references/gmod-sprite-npcs.md](references/gmod-sprite-npcs.md); `MW gmod-sprite-npc spec.json <addon dir>` builds the addon from frame folders. Garry's Mod logs to `garrysmod/console.log` only with `-condebug`.
- Moving trains in a Source map (func_tracktrain that carries players, doors, dwell, hidden loop, handing riders to another train): read [references/source-trains.md](references/source-trains.md).

## Steps

1. **Find the install and the branch.** Steam: `steamapps/common/<Game>`, build id in `steamapps/appmanifest_<appid>.acf` (`buildid`); note a beta branch. Mods break on updates, so record the build.
2. **Scan.** `MW scan "<install>"`. Exit 2 means anti-cheat (EAC, BattlEye, EA AntiCheat, Ricochet, Vanguard...): stop. Exit 0 is not proof of none: some install outside the game folder, so for an online game also read the store page's anti-cheat notice. No DLL proxy, injection or memory patching; only the game's official mod route, offline or single player, and say why. Online multiplayer cheats are refused outright.
3. **Legality.** Read the EULA or mod policy before shipping anything: modding for personal use is usually tolerated; redistributing game assets or code is not. Ship patches and your own files, never the game's DLLs or ripped assets.
4. **Back up before touching anything.** `MW backup <out> <savesdir> <file-you-will-touch>... --build <buildid>`. `MW restore <out> --verify` shows what changed; `MW restore <out>` puts it back. Saves often live outside the install (`%USERPROFILE%/AppData/LocalLow/<Company>/<Game>`, `Documents/My Games`); find them first.
5. **Decompile before naming a patch target.** Never guess a class or method name. Unity Mono: ILSpy/dnSpyEx on `<Game>_Data/Managed/Assembly-CSharp.dll`. IL2CPP: Il2CppDumper or Cpp2IL first. Unreal: FModel, UE4SS header dump. Godot: gdsdecomp. Electron and NW.js games are JavaScript: read `resources/app` or the loose files; list `app.asar` with `@electron/asar`, unzip `package.nw`. Quote the signature you patch. **Someone else's mod is untrusted code**: ILSpy 11.3 fixes security holes and its authors warn against whole-project decompilation of such files on Windows, even in a VM. Read single types only, never open the output in an IDE and never recompile it. ILSpy comes from GitHub releases; ilspy.dev is not theirs.
6. **Loader.** Take `recommended_loader` from the scan. BepInEx 5 for Unity Mono, BepInEx 6 or MelonLoader for IL2CPP, UE4SS (plus pak mods in `Content/Paks/~mods`) for Unreal, Harmony 2.4 alone when the game has its own loader (3.0 is a release candidate, and mixing 2 and 3 on one target has documented limits). One proxy loader per game: BepInEx and MelonLoader (since 0.7.4) both use `winhttp.dll`. UE4SS 4.0 lives in `<Game>/Binaries/Win64/ue4ss/` with only `dwmapi.dll` beside the exe; C++ mods built for 3.x need a rebuild, Lua mods do not. Pin the loader version in the mod's README.
7. **Prove it loaded.** Have the owner run the game, then `MW proof "<install>" --mod <Name>`. `loaded` needs a log line naming the mod; `errored` shows the lines; `not-seen` or `no-log` means it did not load, whatever the build said. A log over a day old is stale. Then ask what they saw in game.
8. **Publish only on a go.** `MW publish-prep workshop <folder> --appid N --changenote "..."` writes a VDF (`--item` to update, visibility 2 private by default); `MW publish-prep thunderstore <folder> --version 1.0.0 --title Name` writes `manifest.json` and lists missing `icon.png`/`README.md`. The upload itself (steamcmd login, `tcli publish`, Nexus, mod.io) needs the owner's account and explicit go-ahead.
9. **Republish the page, not just the files.** Every update of a published mod also updates what players read: description (what's new, what it needs, credits and licences for photos, models and AI tools), screenshots and preview images (current build; Steam appends previews, so remove stale ones), videos or GIFs if any show old content, the change note on the upload, the changelog in the repository and on the page, version number, tags, the README and wiki, and a tagged release where the source lives. List each one as updated or unchanged in the report. Garry's Mod: `gmad create -folder <addon> -out x.gma`, `gmpublish update -id N -addon x.gma -changes "..."`; gmpublish cannot set description, visibility or previews, so use the Steamworks UGC API (worked example: `tools/workshop_update.py` in m4bwav/gcs-gmod). Gmod tags come from `addon.json` (`"type": "map"` plus up to two of `fun`, `roleplay`, `scenic`, `movie`, `realism`, `cartoon`, `water`, `comic`, `build`); check them after every publish with `GetPublishedFileDetails` (expect `Addon`, `map`, ...) and a browse search with `requiredtags[]=Map&searchtext=<name>`. A new map that seems missing from the Map filter is usually just buried: Most Recent turns over hundreds of maps a day, so search by name before re-tagging.

## Source maps: props must match their collision

A nonsolid prop over a clip brush (escalator, ramp, stair) is only right if both slope the same way in world space. Compiled models are not in SMD space: studiomdl turns SMD +x into model +y, and yaw t sends model +y to world (-sin t, cos t), so a mesh built climbing SMD +x climbs world +x at **yaw 270**, not 90. Never derive a yaw from comments or from SMD axes. Run `MW source-align <map.vmf> --models <dir holding models/...>` after compiling models and before vbsp: it reads each prop's `.vvd`, places it with Source's AngleMatrix and compares its slope to every sloped clip under it. `flipped` means yaw + 180; `misaligned` gives `model_axes_in_world` to recompute from. Exit 1 on any; put it in the build script so the build stops.

**Stairs and rails in generated maps.** Check where every flight starts and ends, not only that it climbs: the foot needs clear floor in front of it facing the room it serves, and the head a landing that joins the floor above. A generator that builds steps "from the west wall" puts the foot in the wall. Start the walk test at the foot and have it reach the top height. A glass balustrade has to read as a barrier in game, and clear glass in Source usually does not. Match the reference: most public glass guards have a top rail (a 3 u dark cap over the glass is enough). Frameless glass with no cap is real but rare, so use it only when the reference shows it, and then make the glass visible with tint, edge trim or a base shoe. Worked example: `glass_rail()` and the balcony stair in `tools/build_vmf.py` of m4bwav/penn-modern-gmod (0.6.3). For shot runs, close addon popups (ZBASE, 308 Base and others open windows on join) with a client Think hook that removes every vgui frame; see `tools/lua/a_pm_nofnaf.lua` there.

## Rules

- No claim of "works" without step 7.
- Restore the backup before telling the owner to verify the game files through Steam; never delete saves.
- One mod change per test run, so a failing log points at one thing.

## Maintenance

Evergreen unit at the repository root: `evergreen.json`, RESEARCH.md, CHANGELOG.md, LEARNINGS.md, TESTS.md (evals in `evals/`). Refresh every 30 days; check volatile loader facts against their docs before relying on them.

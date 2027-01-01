# Changelog

Reasons cite [RESEARCH.md](RESEARCH.md) (`R-`), [LEARNINGS.md](LEARNINGS.md) (`L-`) and [TESTS.md](TESTS.md) (`T-`).

## 0.3.0 (2027-01-01)
- `mw.py culprit` finds the mod that crashes a game, or the two or three that only crash together. It keeps the search in a file, says which mods to switch for the next start, and takes ok, crash or other as the answer. Needed mods stay on; a need read from the log is added with `--needs`; `--recent` asks about new mods first; `--undo` takes an answer back. It reads the needs from Thunderstore manifests. SKILL.md has a section for it, with the rule to follow by hand. Because: R-20270101-1.

## 0.2.10 (2026-12-22)
- `mw.py scan` names Electron and NW.js games, says whether their code is loose or packed, and suggests a mod route; before, both scanned as "unknown". A shell below the install root is reported in a note as a possible launcher or tool. Because: R-20261222-1.
- `mw.py source-align` reads maps whose quoted values contain `//` (a web address, a disabled output). It cut the text there, lost the rest of the map and reported 0 props checked with exit 0. Because: a map that is half read looks like a clean one.

## 0.2.9 (2026-12-21)
- `mw.py scan` stops at more anti-cheats: EA AntiCheat, Ricochet, AntiCheatExpert, BlackCipher, HackShield, TenProtect, NetEase, Anybrain and FredaikisAntiCheat, and more file names for Easy Anti-Cheat, BattlEye, EQU8, GameGuard, PunkBuster and XIGNCODE3. Before, a game with any of these scanned as clean (exit 0). Because: R-20261221-1.
- `mw.py scan` finds UE4SS where it is really installed (beside the shipping exe, both the 4.0 `ue4ss` folder and the old layout) and gives the path of its log; it looked only at the install root. It also warns when BepInEx and MelonLoader are both present. Because: R-20261221-2.
- SKILL.md steps 2, 5 and 6: a clean scan is not proof of no anti-cheat; reading someone else's mod safely; loader facts for UE4SS 4.0, MelonLoader 0.7.4 and Harmony 3. Because: R-20261221-1, R-20261221-2, R-20261221-3.

## 0.2.8 (2026-12-13)
- Reference: moving trains in Source maps (references/source-trains.md): a brush func_tracktrain carries players and a Lua-moved prop does not; speeds set from Lua and the braking curve; the hidden loop with a teleport node; a sensor for parented doors, which pass through players; unlit car interiors; handing riders to another train. Proved on gm_penn_modern 0.7.0.

## 0.2.7 (2026-12-13)
- Reference: clean a sprite's feet and leg gaps before rigging (pixelwright `debris`), keep hand-picked tables in still pixels, sway the lower body when a prop crosses the legs. From a play report: torn janitor legs, stray pixels at a priest's shoes, a shoe shard by an IV pole.

## 0.2.6 (2026-12-12)
- Reference: headshots on sprite NPCs (the base's 72-unit hull ends below a taller drawn head, so set `CollisionBounds` per NPC; flag in `OnTraceAttack`, scale in `OnTakeDamage`), decapitation (headless death frames, skull gib), visible projectiles (glow sprite and trail), and arm cuts measured from the hand (a fixed arm line made the hand pulse). All proved on Pixel Horde.

## 0.2.5 (2026-12-12)
- gmod-sprite-npc base: bot-to-bot collision is off from `CustomInitialize`, not only from `OnSpawn`, and `PH_Unstack` (every think) moves a bot that stands on another sprite bot, or hangs off the ground over 1 s without falling, to free floor beside it. In play, Pixel Horde bots spawned at one cursor spot still hung in the air on 0.2.3.

## 0.2.4 (2026-12-12)
- gmod-sprite-npc base: `trip*` frames are drawn on the floor found by a trace, like `death*` and `dead*`. In play, a tripped Pixel Horde zombie lay flat in mid-air.
- Leap note for sprite NPCs: DrGBase `Leap` lobs a high arc and sets the position along it, so in low rooms a bot snagged on a ceiling edge. Pixel Horde now uses its own low pounce under gravity that drops straight down when blocked.

## 0.2.3 (2026-12-12)
- gmod-sprite-npc base: NPCs no longer collide with each other (`COLLISION_GROUP_NPC_SCRIPTED`) and `CustomThink` pushes close ones apart. In play, Pixel Horde bots spawned together stood on each other's heads, hung in the air and drew as one clump.
- gmod-sprite-npc base: `PlaySpriteAnimAndWait` is time-bounded (frames + 1 frame). The DrGBase loop ends only when it sees the frame wrap, so bots far from the player sat in their spawn animation until he came close.

## 0.2.2 (2026-12-12)
- gmod-sprite-npc: the generated base draws `death*` and `dead*` frames on the floor found by a trace. In play, Pixel Horde corpses lay half under the floor.
- gmod-sprite-npcs.md: falls built from a joint rig that change posture, cuts measured from the figure, `pxw.py intact`, and checking a batch for extra limbs by eye.

## 0.2.1 (2026-12-12)
- references/gmod-sprite-npcs.md: methods proved on Pixel Horde (blood, specials, projectiles, exploder, own sounds, boss collision height, navmesh maps, cut-out holes gate) and how to stop the test copy by PID. These were only in the project's README, because its continue prompt read the reference without writing back to it.

## 0.2.0 (2026-12-11)
- New `mw.py gmod-sprite-npc spec.json OUT`: builds a Garry's Mod DrGBase sprite-nextbot addon from frame folders (shared base with spawn, chase, melee on a hit frame, hurt flinch, death and fade; one file per NPC; spawn icons; addon.json). Checks frame naming, gaps, four-view sets, square frames and alpha first. Reason: user request, pixel zombies for Garry's Mod in the style of a large sprite pack; tested in game with 30 NPCs (spawn, walk, attack, hurt, death all logged).
- `mw.py proof` reads `garrysmod/console.log` (written with `-condebug`).
- New reference `references/gmod-sprite-npcs.md`: how DrGBase draws sprites, the n/e/s/w view rule, point-sampled PNGs, coroutine animation calls, the self-test harness.

## 0.1.4 (2026-11-28)
- SKILL.md step 9: how Garry's Mod Workshop tags are set (addon.json type and tags) and how to check them after a publish; a map missing from the Map filter on Most Recent is usually buried, not untagged.

## 0.1.3 (2026-11-28)
- New `mw.py source-align <vmf> --models DIR`: for Source maps, reads each prop's compiled `.vvd`, places it with Source's AngleMatrix and checks it slopes the same way as the clip brushes under it (aligned, flipped, misaligned; exit 1 on any bad pair). Found all four escalators in gm_penn_modern mirrored against their clip ramps (yaw 90 used where 270 was right).
- SKILL.md: section on matching props to their collision, with the studiomdl axis rule.

## 0.1.2 (2026-11-24)
- SKILL.md step 9: when a mod is republished, update the description, screenshots and previews, videos, change note, changelog, version, README, wiki and release with it, and report each. Garry's Mod gmad/gmpublish route and a Steamworks UGC updater for what gmpublish cannot set.
- README: link the People Playground portal kit as a worked example, so readers can see a full run from scan to Workshop.

## 0.1.1 (2026-11-21)
- Fix: `publish-prep workshop` without `--visibility` wrote "None"; it now defaults to 2 (private), as SKILL.md says.
- Fix: `proof` matched the mod name as a substring, so `--mod Missing` hit another mod's `MissingMethodException`; it now matches whole identifiers.
- Regression tests for both.

## 0.1.0 (2026-11-21)
- First release: hub skill `modwright` and `mw.py` (scan for engine, runtime, anti-cheat and loaders; backup and restore with SHA-256 manifests; proof from loader logs; publish-prep for Workshop VDF and Thunderstore manifest).
- Eval suite of four cases on fake installs, with no-skill baselines.

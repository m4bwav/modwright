# modwright

![modwright banner](.github/images/banner.jpg)

Mod any PC game safely and prove the mod works. An agent plugin with one skill and a standard-library script.

- Finds the engine and runtime (Unity Mono or IL2CPP, Unreal, Godot, GameMaker, Source, Electron, NW.js and more) and the loader to use.
- Stops at anti-cheat (EAC, BattlEye, Vanguard, EA AntiCheat, Ricochet...): no injection, no memory patching, no online cheats.
- Backs up saves and every file it will touch with SHA-256 hashes, and restores or verifies them later.
- Decompiles before naming a patch target, never guesses a method name.
- Proves a mod loaded from the loader log (BepInEx, MelonLoader, UE4SS, UMM), and flags errors and stale logs.
- Finds the mod that crashes the game, or the two or three that only crash together, one start of the game at a time ([a search worked to its end](https://github.com/m4bwav/modwright/wiki/Recipes#find-the-mod-that-crashes-the-game)).
- For Garry's Mod and Source maps: builds sprite NPC addons from frame folders, and checks that ramps and escalators slope the same way as the clip brushes under them ([examples](https://github.com/m4bwav/modwright/wiki/Source-And-Garrys-Mod)).
- Prepares a Steam Workshop VDF or Thunderstore manifest without uploading.

Not for Minecraft (minewright), Roblox (roblox-agent) or MADNESS Project Nexus (madnesswright).

## Install

New to this? Start with [Getting started](https://github.com/m4bwav/modwright/wiki/Getting-Started): it walks through installing Python and the plugin, step by step per OS.

In Claude Code:

```
/plugin marketplace add m4bwav/modwright
/plugin install modwright@modwright
```

Google Antigravity: `agy plugin install https://github.com/m4bwav/modwright`.

Or copy `skills/modwright` into your own plugin. Needs [Python 3.9+](https://github.com/m4bwav/modwright/wiki/Install-Python) (standard library only).

## Use

Ask in plain words: "mod this game", "which mod loader should I use", "back up my saves before modding", "did my mod load", "my modded game crashes, which mod is it", "upload my mod to the Workshop". The script runs on its own too. Every command prints JSON except `scan`, which prints `key: value` lines unless given `--json`; exit codes are 0 ok, 1 check failed, 2 anti-cheat (stop), 3 bad input.

```
python skills/modwright/scripts/mw.py scan "C:/Games/MyGame" [--json]
python skills/modwright/scripts/mw.py backup backups/1 "C:/Users/me/AppData/LocalLow/Co/Game" --build 123456
python skills/modwright/scripts/mw.py restore backups/1 --verify
python skills/modwright/scripts/mw.py proof "C:/Games/MyGame" --mod CoolMod [--log path/to/loader.log]
python skills/modwright/scripts/mw.py culprit search.json --from "C:/Games/MyGame/BepInEx/plugins" --recent CoolMod   # then: culprit search.json --answer ok|crash|other
python skills/modwright/scripts/mw.py source-align station.vmf --models models_out
python skills/modwright/scripts/mw.py gmod-sprite-npc marsh.json marshfolk --clean
python skills/modwright/scripts/mw.py publish-prep thunderstore mymod --version 1.0.0 --title CoolMod
python skills/modwright/scripts/mw.py publish-prep workshop mymod --appid 480 --changenote "First" --visibility 2
```

`publish-prep` also takes `--item`, `--preview`, `--description`, `--url` and repeated `--dep`. The Workshop VDF is written next to the folder, as `mymod.workshop.vdf`.

## Example

[people-playground-portal-kit](https://github.com/m4bwav/people-playground-portal-kit) is a People Playground contraption made with modwright: scanned, saves backed up, built, proved in game, and published to the Steam Workshop. It unlocks the Uncharted Territory achievement.

Full documentation, with every command's options and verified output: the [wiki](https://github.com/m4bwav/modwright/wiki).

## License

MIT. See [LICENSE](LICENSE).

# Research: modwright

Findings that back [SKILL.md](skills/modwright/SKILL.md). Changes they caused are in [CHANGELOG.md](CHANGELOG.md); lessons in [LEARNINGS.md](LEARNINGS.md); test runs in [TESTS.md](TESTS.md); schedule and state in `evergreen.json`. First pass in full: [ai-docs/research/2026-11-21-modding-landscape.md](ai-docs/research/2026-11-21-modding-landscape.md).

## Current understanding

- Loaders on 2026-12-21: BepInEx 5.4.23.6 for Unity Mono; BepInEx 6 only as bleeding-edge builds (be.794, 2026-12-18, new Il2CppInterop and Cpp2IL) for IL2CPP; MelonLoader 0.7.5 for both; UE4SS 4.0.0 for Unreal 4.7 to 5.8; Harmony 2.4.2 stable with 3.0 in release candidates; Unity Mod Manager 0.34.2.
- Proof of load stays a loader log line naming the mod, then what the owner saw. Research benchmarks converge on the same: run the change in the real game, with checks of state and of what must not have changed.
- Anti-cheat detection from files is a list that ages. SteamDB's public rules are the best source; a clean scan does not prove there is none.
- Downloaded mods are untrusted code (L-009), and so is the act of decompiling them.
- Uploads: steamcmd VDF keys and Thunderstore manifest fields unchanged; Nexus's upload API updates existing mods only, as far as could be read.

## Open questions

- Has the Nexus Upload API left open beta, and can it create a page? nexusmods.com refuses automated fetches; ask the owner to look when a Nexus upload comes up.
- Does BepInEx 6 get a tagged release with IL2CPP support? Only bleeding-edge builds on 2026-12-21.
- When does Harmony 3.0 become stable, and do BepInEx (HarmonyX) and MelonLoader move to it?

## Search plan

Subject:

- Releases through the API: BepInEx/BepInEx, BepInEx/Il2CppInterop, LavaGang/MelonLoader, UE4SS-RE/RE-UE4SS, pardeike/Harmony, SamboyCoding/Cpp2IL, icsharpcode/ILSpy, GDRETools/gdsdecomp, newman55/unity-mod-manager, thunderstore-io/thunderstore-cli; builds.bepinex.dev/projects/bepinex_be
- docs.ue4ss.com/installation-guide.html; thunderstore.io/package/create/docs/; partner.steamgames.com/doc/features/workshop/implementation (SteamCmd section)
- SteamDatabase/FileDetectionRuleSets `rules.ini`, section AntiCheat: diff against the marker list in mw.py
- Forums: github.com/BepInEx/BepInEx/discussions and issues, github.com/UE4SS-RE/RE-UE4SS/discussions, `Steam Workshop malware <month year>`

Tooling:

- rehan-remade/universal-modder (the nearest neighbour) commits and skills; GitHub code search `UE4SS filename:SKILL.md`, `BepInEx filename:SKILL.md`; `https://skills.sh/api/search?q=modding`; the MCP registry for bepinex, unreal, unity

Practice:

- `game modding coding agent <year>`; universal-modder's `knowledge/` field notes for games modwright is asked about

Testing:

- export.arxiv.org API: `abs:modding AND abs:agent`, sorted by date (GameSWE, IGMBench)

Noisy: general web search for loader status (old Thunderstore mirrors). nexusmods.com answers 403.

## Findings log

### R-20270101-1 · 2027-01-01 · Which mod crashes the game: count the starts, and mind the pair
- Summary: a person starts the game, so starts are the cost. Simulated on the real mod lists of 25 public Minecraft modpacks (15 to 288 mods, needs from their metadata), 20 draws each, with one guilty mod or a pair that only crashes together. Trying the halves alone, needed mods kept on, names the right mod in 5 to 8 starts when one is guilty; of a pair it names an innocent mod in 83 to 95% of the draws, since both halves run. One mod off at a time takes 18, 46 and 97 starts (lists up to 50, 120, 400) and fails in a fifth of the draws, when a library is guilty. Delta debugging without the needs takes hundreds. Searching for the shortest start of the list that still crashes, with every mod behind what it needs, names one guilty mod after 6, 7 and 9 starts and the whole pair after 13, 16 and 19, right every time. By hand, for things that need nothing of each other: half of the suspects off and all else on found a guilty one in all of 4,000 draws with a pair; half on and all else off in 12%. A crash that shows in only half of the starts misleads the search (15 other lists): with four starts per answer the game ran again in 94 to 100%, with one in 50 to 67%. A need that nobody declared and no log names stops the search after five starts without an answer.
- Track: subject, tooling
- Sources: Andreas Zeller, Why Programs Fail, 2nd ed., chapters 5 and 13 (the idea of halving a failing set); https://docs.modrinth.com/api/ (mod lists); https://code.visualstudio.com/blogs/2021/02/16/extension-bisect (first start with everything off)
- Magnitude: 0.4
- Applied: 0.3.0. Simulated only; not yet used on a crashing game.

### R-20261222-1 · 2026-12-22 · Web games in a desktop shell: Electron and NW.js markers
- Summary: `scan` answered "unknown" for every Electron and NW.js game. Electron loads `resources/app.asar`, then `resources/app/`; asar integrity is off by default and stops a changed archive when on. NW.js games ship loose files with `package.json`, a `package.nw` zip, or that zip appended to the exe, so `nw.dll` or `nw.pak` is the marker that always works (MACX looks for `nw.exe` and misses renamed games). Either shell below the install root may be a launcher, a map editor or a test fixture, and file names cannot tell, so scan says so and does not call it the engine. SteamDB notes that a Construct game packed in `package.nw` cannot be told from any other NW.js game.
- Track: subject, tooling
- Sources: https://github.com/ishandutta2007/MACX, https://github.com/electron/electron/blob/main/docs/tutorial/application-distribution.md, https://github.com/electron/electron/blob/main/docs/tutorial/fuses.md, https://docs.nwjs.io/For%20Users/Package%20and%20Distribute/, https://github.com/SteamDatabase/FileDetectionRuleSets, https://github.com/CCDirectLink/CCLoader
- Magnitude: 0.3
- Applied: next release

### R-20261221-1 · 2026-12-21 · Anti-cheats the scan did not know
- Summary: SteamDB's detection rules (MIT, last changed 2026-08-03) list anti-cheats and file names missing from mw.py: EA AntiCheat, Ricochet (`Randgrid.sys`), AntiCheatExpert, BlackCipher, HackShield, TenProtect, NetEase, Anybrain, FredaikisAntiCheat, and further names for Easy Anti-Cheat, BattlEye, EQU8, GameGuard, PunkBuster and XIGNCODE3. A game carrying only those scanned as clean, the one mistake here that can cost the owner an account. One rule left out: `Cerebro.dll` for Anybrain, too common a name.
- Track: subject, testing
- Sources: https://github.com/SteamDatabase/FileDetectionRuleSets/blob/main/rules.ini
- Magnitude: 0.5
- Applied: 0.2.9

### R-20261221-2 · 2026-12-21 · UE4SS 4.0.0, MelonLoader 0.7.4 and 0.7.5, BepInEx 5.4.23.6, Harmony 3 release candidates
- Summary: UE4SS 4.0.0 (2026-11-12) moves everything but the `dwmapi.dll` proxy into `ue4ss/` beside the shipping exe (old installs keep working), supports Unreal 4.7 to 5.8, and breaks C++ mods (FName, soft pointers, FText) while Lua mods are unaffected; `--disable-ue4ss` starts the game without it. Checking this showed that `mw.py scan` never found UE4SS in a normal install. MelonLoader 0.7.4 (2026-12-19) changes the default Windows proxy to `winhttp.dll`, BepInEx's own, moves to .NET 10 and handles newer IL2CPP metadata with nightly Cpp2IL; 0.7.5 (2026-12-21) stops downloading .NET by itself on Windows and works on antivirus false positives. BepInEx 5.4.23.6 (2026-10-23) is mostly macOS fixes. Harmony 3.0.0-rc.11 (2026-12-12) adds Infix patches; 2.4.2 stays stable. Il2CppInterop 1.6.0, Cpp2IL pre-release.21, gdsdecomp 2.7.4. Thunderstore manifest: same five fields, names up to 128 characters, packages up to 10 GB. steamcmd VDF keys unchanged; Valve describes the route as for testing.
- Track: subject
- Sources: https://github.com/UE4SS-RE/RE-UE4SS/releases/tag/v4.0.0, https://docs.ue4ss.com/installation-guide.html, https://github.com/LavaGang/MelonLoader/releases, https://github.com/BepInEx/BepInEx/releases/tag/v5.4.23.6, https://builds.bepinex.dev/projects/bepinex_be, https://github.com/pardeike/Harmony/releases, https://thunderstore.io/package/create/docs/, https://partner.steamgames.com/doc/features/workshop/implementation
- Magnitude: 0.45
- Applied: 0.2.9

### R-20261221-3 · 2026-12-21 · ILSpy 11.3: do not decompile untrusted projects on Windows
- Summary: ILSpy 11.3 (2026-12-12) is a security release. Its notes warn against whole-project decompilation of possibly malicious code on Windows, even in a virtual machine, against opening the result in an IDE and against recompiling it, and say that ilspy.dev is not theirs. This skill tells agents to read downloaded mod code (L-009), so the warning belongs in step 5.
- Track: subject, practice
- Sources: https://github.com/icsharpcode/ILSpy/releases/tag/v11.3, https://github.com/icsharpcode/ILSpy/issues/4463
- Magnitude: 0.4
- Applied: 0.2.9

### R-20261221-4 · 2026-12-21 · Benchmarks that test mods in the live game; neighbours
- Summary: GameSWE (submitted 2026-11-29): 150 tasks from open-source mods of 12 games, each compiled, loaded into the real game with its pinned third-party mods and judged by tests that must newly pass and tests that must keep passing; the best agent resolves 69.0 percent, between 40.0 and 93.3 percent by game. IGMBench (submitted 2026-10-01): 110 Minecraft and Terraria tasks with executable, behaviour, preservation and visual checks. Both support step 7 and suggest one more check: what must not have changed. Tooling: universal-modder is at 10.3 thousand stars and grows a shared knowledge base per game; no UE4SS-specific skill or MCP server found. Malware: no new Workshop, Thunderstore or Nexus case dated November or December 2026 found.
- Track: tooling, practice, testing
- Sources: https://arxiv.org/abs/2611.39516, https://arxiv.org/abs/2610.02331, https://github.com/rehan-remade/universal-modder
- Magnitude: 0.2
- Applied: none (note)

### R-20261121-1 · 2026-11-21 · First pass (was R-001)
- Summary: Engine file markers, anti-cheat markers, loaders (BepInEx 5/6, MelonLoader, UE4SS, Harmony, UMM), loader log paths, Workshop VDF and Thunderstore manifest fields. Nearest competitor rehan-remade/universal-modder; modwright is the safety and proof layer.
- Track: subject, tooling
- Sources: [ai-docs/research/2026-11-21-modding-landscape.md](ai-docs/research/2026-11-21-modding-landscape.md)
- Magnitude: n/a (initial)
- Applied: 0.1.0

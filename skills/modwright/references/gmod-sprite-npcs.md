# Garry's Mod: 2D pixel sprite NPCs (DrGBase)

Read this before making sprite enemies or allies for Garry's Mod. Learned 2026-12-11 by studying a large DrGBase sprite pack and DrGBase itself, then building and testing a 30-NPC pack in game.

## How a sprite NPC works

- **DrGBase** (Workshop 1560118657) is the base. Its `drgbase_nextbot_sprite` draws the current frame as a square quad that faces the camera, yawing around the vertical axis only. The quad is as tall as the collision box, and its bottom edge sits on the ground.
- **Frames** are PNGs under `materials/<SpriteFolder>`, named `<anim><n>.png` from 1 with no gaps. Four-view animations use `n_`, `e_`, `s_` and `w_` prefixes, eight-view ones add `ne_`, `se_`, `sw_` and `nw_`. `n` means the camera is in front of the NPC (show the face), `s` behind it (show the back), and `w` means the camera sees the NPC's left side, so the sprite faces screen-left. `e` faces screen-right.
- **Frames must be square**, with the feet on the bottom row. A tall frame is squashed into the square.
- **`Material(png)` without the `smooth` flag is point-sampled**, so pixel art stays crisp at its native size. No upscale is needed.
- **The frame rate** is `ENT.FramesPerSecond`. An animation event fires on a frame: `self:SpriteAnimEvent(anim, frame, fn)`. That's where a melee hit lands, through `self:Attack({damage, type, viewpunch, range, angle})`.
- **`PlaySpriteAnimAndWait(anim)`** runs inside the NPC's coroutine. Use it in `OnSpawn`, `OnMeleeAttack` and `OnDeath`. From a damage hook, wrap it in `self:CallInCoroutine(fn)`.
- **Death:** set `ENT.RagdollOnDeath = false`. `OnDeath` plays the death animation, holds a one-frame dead pose and fades the alpha (`SetRenderMode(RENDERMODE_TRANSCOLOR)`; the sprite draw uses `GetColor()`). The NPC is removed when `OnDeath` returns.
- **Navmesh:** NPCs path only where the map has a navmesh. gm_construct ships one. On other maps, run `nav_generate` in single player.

## What the big Dead Ahead style pack does (for reference, never copy its files)

- It uses one side view per NPC, mirrored through a `_` subfolder of flipped PNGs, and wrote its own draw function. DrGBase's built-in four-view support does better with less code.
- Frames are 72x72 for most states, wider canvases for death and spawn. A basic zombie has 8 move, 7 melee, 9 death, 12 spawn, 4 idle and 9 extra-idle frames.
- Each NPC file is a data table: frame prefixes, `SpawnHealth`, `BaseSpeed`, `MeleeDamage`, `MeleeAttackRange`, melee hit frames, a pause chance and pause time while walking, and sound lists. A shared base holds the logic.
- It adds speech bubbles, revival and possession on top. Those come later; a first pack needs walk, idle, attack, hurt, death and spawn.

## Build and prove

1. Frames per NPC in DrGBase naming, then a spec JSON: `addon`, `title`, `category`, `fps`, and `npcs` entries with `class`, `name`, `frames`, `health`, `speed`, `damage`, `range`, `hit_frame`, `height` and `hurt_chance`.
2. `mw.py gmod-sprite-npc spec.json garrysmod/addons/<addon> --clean` checks frame names, gaps, views, squareness and alpha, then writes the shared base (spawn rise, chase, melee on the hit frame, hurt flinch with a cooldown, death, fade, wander), one file per NPC, spawn icons and `addon.json`. It uses HL2 zombie sounds, so no audio ships.
3. Launch `gmod.exe -condebug -windowed +maxplayers 1 +map gm_construct` directly. Steam's `-applaunch` with arguments can stop at a confirmation dialog. Then run `mw.py proof <GarrysMod> --mod <addon>`. The generated autorun prints `[<addon>] ... loaded N nextbots`.
4. **Test without clicking.** Use a separate local harness addon gated by a `data/<name>.txt` flag. Its server autorun spawns NPCs in front of the player on `PlayerInitialSpawn`, logs `GetSpriteAnim()`, `GetSpriteFrame()` and health every 0.1 s, damages one and kills one, and calls `ply:ConCommand("jpeg")` for screenshots. Other addons' pop-up windows can cover the first screenshots. Move the harness out of `addons/` afterwards.
5. Stopping the test: `gmod.exe` starts several `gmod_win64.exe`. Record the PIDs before launch, and after the harness logs its done line stop only the new ones. Never stop every copy, since the user may be playing. If a copy is already running, a second one will not start and the log stays empty, so check `tasklist` first.

## Methods proved on Pixel Horde (2026-12-12, all self-tested)

The spec's per-NPC `lua` field holds extra Lua for each NPC file. All of the following goes through it, with no change to the shared base.
- **Blood:** `ENT:OnTraceAttack` plays `util.Effect("BloodImpact")` at the hit point and puts a `Blood` decal on the wall 160 units along the shot (brush only) or on the floor below. Only traced hits (bullets, melee) call it. `TakeDamageInfo` and explosions do not, so a harness has to fire real bullets (`ply:FireBullets`) to test it.
- **Special moves by temperament:** leap (`RangeAttackRange` plus DrGBase `self:Leap(enemy, 420)`, strike on landing), a roar on first sight followed by a run speed-up (`OnUpdateSpeed`), a random trip while chasing, a dance at patrol points. Give each a cooldown kept in `self`.
- **Ranged enemy:** `DrGBase.CreateProjectile` + `AimProjectile` (a bugbait model, 800 speed). On impact, decals and a timed damage puddle (`util.BlastDamage` per tick, allies spared).
- **Exploder:** swell frames, then an explosion effect, decals, `util.ScreenShake` and `util.BlastDamage`, both when next to the target and on death. The blast hurts other NPCs too, which is intended.
- **Own sounds:** set `OnSpawn/Idle/Damage/DeathSounds` per NPC, and ship mono 44.1 kHz 16-bit WAV under `sound/<addon>/`. Log `EntityEmitSound` in the harness to prove each one played. The base's HL2 `OnDamageSounds` can still fire now and then, so override it as well.
- **Scale:** `mw.py` derives the collision height from `height`. A 2x boss gets a box over 400 units tall that snags on ceilings and doors. Cap it separately from the sprite scale.
- **Navmesh:** gm_construct, gm_grand_central and gm_penn_station ship one. Other maps need `sv_cheats 1; nav_generate`.
- **Bots stacked in the air:** the hull (width 18) is much narrower than the drawn sprite, and nextbots collide with each other, so a group spawned in one spot climbs onto each other's heads, hangs in the air and reads as one clump. Since modwright 0.2.3 the base sets `COLLISION_GROUP_NPC_SCRIPTED` on spawn (still solid to world and players) and `CustomThink` pushes bots within 28 units apart through `loco:SetVelocity`.
- **Stuck in the spawn animation:** DrGBase's `PlaySpriteAnimAndWait` ends only when the coroutine sees the frame number wrap. The engine updates far nextbots rarely, so it can sample the same frame each time and loop the spawn animation until a player comes close. The 0.2.3 base overrides it with a time limit of (frames + 1) frame durations.
- **Corpses on the floor:** DrGBase draws an upright quad from `GetPos()`, and a dying nextbot can sink, so a body lying along the frame's bottom row showed half under the floor. Since modwright 0.2.2 the generated base draws `death*` and `dead*` frames itself, standing on the floor found by a downward trace (`MASK_SOLID_BRUSHONLY`, 1 unit up). Other anims go to `baseclass.Get("drgbase_nextbot_sprite").DrawTranslucent`. `self.BaseClass` in a shared base points back at the base itself and recurses.
- **Falls that change posture:** rotating the whole sprite reads as a plank tipping over. Cut the still into upper body, front arm, thighs and shins and pose them by joint angles: the arm flings out, a knee buckles, the eyes shut (bright eye pixels become skin with a dark lid line). Do the same for a trip: foot catches, arms fly forward, face plant, push up. Measure each cut from the figure, never from fractions of its box. The arm line sits just behind the front hand (the front-most skin blob, face hue, between shoulder and hip). The leg split is the emptiest column inside the legs' own span (weighted to the gap between the boots), joined to the crotch by a slanted line, and each leg is kept as one connected piece. A backpack put a box-fraction split outside the legs and left a floating boot. Gate every frame set with pixelwright `pxw.py intact STILL FRAMES`. A frame that still breaks apart is repaired (drop crumbs, slide loose pieces back until they touch), then posed again with fewer joints, so no broken frame ships.
- **Extra limbs from the generator:** image models add arms (a pizza man holding a box also got two free hands). Check each batch by eye on one labelled sheet, and rerender with a prompt that leaves no free hand to invent.
- **Sprite cut-outs:** if the art was rendered on a coloured background, gate every cut with pixelwright `pxw.py holes CUT --source UNCUT --fill FINAL` (pixelwright 1.24.0 or later) before building frames. A colour cut close to skin tones bit see-through holes in every face, and this showed only in game.


## Cutout walks: cut the legs on a seam, not a line (2026-12-12)
When a walk is made by splitting one still into two swinging legs, a straight cut from crotch to boot gap runs through a leg and a shoe: half a shoe and a strip of trouser swing with the wrong leg, and the legs look torn apart in play. Cut along a seam instead: the cheapest top-down path (one column a row, at most 1 px sideways) where background costs 0, dark outline is cheap and bright cloth or skin is dear, kept inside each row's own span (else it runs round the outside and one "leg" is empty). Check every still: the share of seam pixels through bright pixels per leg row should stay under about 0.35, and each leg should get 25-75% of the leg pixels. Never split skirts or gowns, and lift props out before splitting. Pixel Horde's `legcheck.py` found 19 of 33 stills badly cut by the straight line.

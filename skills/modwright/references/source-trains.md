# Moving trains in Source maps (Garry's Mod)

Proved in m4bwav/penn-modern-gmod 0.7.0 (2026-12-13): `tools/build_vmf.py` trains(), `tools/lua/pm_trains_sv.lua`, test `tools/train.sh`.

- **Carry players with a brush train.** A `func_tracktrain` (MOVETYPE_PUSH) carries standing, walking and jumping players with no code. A `prop_dynamic` moved with `SetPos` does not. Make the car floors, walls and roofs brushes of the train (inside faces visible, outside nodraw), give it a `tools/toolsorigin` brush at the train centre on the rail, and parent the visible car model to it as a `prop_dynamic`. Compile that model without `$staticprop`.
- **Drive it from Lua.** Use spawnflags 1|2|16|512 and orientationtype 0 on `path_track` nodes at rail height (height 0). A Tick hook calls `Fire("SetSpeedReal", v)` every 0.05 s and `Fire("Stop")` at the mark. Braking with v = sqrt(2*60*d), clamped to 12..450 u/s, stopped 1.6-1.8 u from the mark.
- **Loop out of sight.** Run the path S -> P (platform) -> H (hidden) -> S and set the teleport flag (path_track spawnflag 16) on S, so H -> S is a jump. A train whose first target is the node right before the teleport node drives the whole path back to it instead of jumping. Start it one node earlier.
- **Doors.** Parented `func_door` leaves move with the train and block players once closed. While closing they pass through a player and never fire Blocked, so add a Lua doorway sensor: when someone stands in a doorway, open again and retry after 4 s.
- **Lighting.** Brush lightmaps stay where vrad baked them, so give the car interiors UnlitGeneric materials. A parented model is lit where it is, so it goes dark in unlit tunnels, which is what you want.
- **Hand riders to another train.** Car frame = rotate(pos - train origin, -train yaw). Carry over the velocity minus the train's velocity, and add the yaw difference to the player's view. Do it while both trains are hidden. Detect the teleport by the jump in position and move riders by the same delta.
- **Stock sounds** (ship with GMod, no licence entry): `ambient/machines/train_wheels_loop1.wav` for the rumble, `buttons/bell1.wav` for the door chime.
- **Ship the Lua in the addon** (`lua/autorun/server`). Without it the BSP alone shows the trains standing still in the tunnels.

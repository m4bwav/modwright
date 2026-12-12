import json
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "modwright" / "scripts"))
import gmod_sprite  # noqa: E402
import mw  # noqa: E402


def png(path, w=8, h=8, alpha=True):
    """Tiny valid PNG, standard library only."""
    ctype, bpp = (6, 4) if alpha else (2, 3)
    raw = b"".join(b"\x00" + b"\x80" * (w * bpp) for _ in range(h))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, ctype, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


class GmodSprite(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name)
        self.f = self.d / "frames" / "z1"
        self.f.mkdir(parents=True)

    def tearDown(self):
        self.t.cleanup()

    def frames(self, names, **kw):
        for n in names:
            png(self.f / n, **kw)

    def spec(self, **npc):
        s = {"addon": "testhorde", "title": "Test Horde", "npcs": [dict({"class": "npc_testhorde_z1", "name": "Z1",
                                                                          "frames": "frames/z1"}, **npc)]}
        p = self.d / "spec.json"
        p.write_text(json.dumps(s))
        return p

    def four(self, anim, n):
        return [f"{d}_{anim}{i}.png" for d in "nesw" for i in range(1, n + 1)]

    def test_builds_four_view_addon(self):
        self.frames(self.four("walk", 4) + self.four("attack", 4) + ["death1.png", "death2.png"])
        r = gmod_sprite.build(self.spec(hit_frame=3), self.d / "out")
        self.assertTrue(r["ok"], r)
        out = self.d / "out"
        lua = (out / "lua/entities/npc_testhorde_z1.lua").read_text()
        self.assertIn('ENT.Base = "npc_testhorde_base"', lua)
        self.assertIn('ENT.SpriteFolder = "testhorde/npc_testhorde_z1/"', lua)
        self.assertIn("ENT.PH_HitFrame = 3", lua)
        base = (out / "lua/entities/npc_testhorde_base.lua").read_text()
        self.assertIn('ENT.Base = "drgbase_nextbot_sprite"', base)
        self.assertIn('Attack({damage = self.PH_Damage', base)
        self.assertNotIn("{{", base)
        self.assertIn("COLLISION_GROUP_NPC_SCRIPTED", base)  # bots stood on each other's heads
        self.assertIn("CurTime() < limit", base)  # spawn anim looped on rarely updated bots
        self.assertTrue((out / "materials/testhorde/npc_testhorde_z1/e_walk4.png").exists())
        self.assertTrue((out / "materials/entities/npc_testhorde_z1.png").exists())
        self.assertEqual(json.loads((out / "addon.json").read_text())["type"], "npc")
        self.assertIn("loaded 1 nextbots", (out / "lua/autorun/testhorde_init.lua").read_text())
        self.assertEqual(r["npcs"][0]["four_view"], ["attack", "walk"])
        self.assertIn("idle", r["npcs"][0]["missing_optional"])

    def test_rejects_bad_frames(self):
        self.frames(["walk1.png", "walk3.png"])                      # gap
        self.frames(["n_attack1.png", "e_attack1.png"])             # missing s and w
        png(self.f / "idle1.png", 8, 12)                            # not square
        png(self.f / "hurt1.png", alpha=False)                      # no alpha
        r = gmod_sprite.build(self.spec(), self.d / "out")
        self.assertFalse(r["ok"])
        txt = " | ".join(r["problems"])
        for want in ("no gap", "needs n, e, s and w", "square", "no alpha"):
            self.assertIn(want, txt)

    def test_hit_frame_outside_attack(self):
        self.frames(["walk1.png", "attack1.png", "attack2.png"])
        r = gmod_sprite.build(self.spec(hit_frame=5), self.d / "out")
        self.assertFalse(r["ok"])
        self.assertIn("hit_frame 5", r["problems"][0])

    def test_base_unstacks_bots(self):
        self.frames(["walk1.png", "walk2.png"])
        r = gmod_sprite.build(self.spec(), self.d / "out")
        self.assertTrue(r["ok"])
        base = "".join(f.read_text(encoding="utf-8") for f in (self.d / "out").rglob("*.lua"))
        self.assertIn("function ENT:PH_Unstack()", base)
        self.assertIn("self:PH_Unstack()", base)
        self.assertNotIn("{{", base)  # format escapes resolved to plain Lua tables

    def test_cli_and_proof_reads_gmod_console_log(self):
        self.frames(["walk1.png", "walk2.png"])
        self.assertEqual(mw.main(["gmod-sprite-npc", str(self.spec()), str(self.d / "out")]), 0)
        log = self.d / "GarrysMod" / "garrysmod" / "console.log"
        log.parent.mkdir(parents=True)
        log.write_text("[testhorde] Test Horde: loaded 1 nextbots\n")
        self.assertEqual(mw.proof(self.d / "GarrysMod", "testhorde")["verdict"], "loaded")


if __name__ == "__main__":
    unittest.main()

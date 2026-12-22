import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "modwright" / "scripts"))
import mw  # noqa: E402


class Tree:
    def __init__(self, paths):
        self.d = tempfile.TemporaryDirectory()
        for p in paths:
            f = Path(self.d.name) / p
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(b"")

    def __enter__(self):
        return self.d.name

    def __exit__(self, *a):
        self.d.cleanup()


class Scan(unittest.TestCase):
    def check(self, paths, **want):
        with Tree(paths) as d:
            r = mw.scan(d)
        for k, v in want.items():
            self.assertEqual(r[k], v, (k, r))
        return r

    def test_unity_mono(self):
        self.check(["Game.exe", "UnityPlayer.dll", "Game_Data/Managed/Assembly-CSharp.dll"],
                   engine="Unity", runtime="Mono", recommended_loader="BepInEx 5 (or MelonLoader)")

    def test_unity_il2cpp_bepinex6(self):
        self.check(["UnityPlayer.dll", "GameAssembly.dll",
                    "Game_Data/il2cpp_data/Metadata/global-metadata.dat",
                    "BepInEx/core/BepInEx.Unity.IL2CPP.dll"],
                   runtime="IL2CPP", loaders_installed=["BepInEx 6 (IL2CPP)"])

    def test_bepinex5_log(self):
        r = self.check(["UnityPlayer.dll", "BepInEx/core/BepInEx.dll"], loaders_installed=["BepInEx 5"])
        self.assertEqual(r["loader_logs"], ["BepInEx/LogOutput.log"])

    def test_unreal(self):
        self.check(["Game/Binaries/Win64/Game-Win64-Shipping.exe", "Game/Content/Paks/Game.pak"],
                   engine="Unreal")

    def test_godot(self):
        self.check(["game.exe", "game.pck"], engine="Godot")

    def test_anticheat_exit_code(self):
        with Tree(["UnityPlayer.dll", "EasyAntiCheat/settings.json"]) as d:
            self.assertEqual(mw.main(["scan", d]), 2)
            self.assertEqual(mw.scan(d)["anticheat"], ["Easy Anti-Cheat"])

    def test_anticheat_markers_from_steamdb_rules(self):
        for path, name in [
            ("EAAntiCheat.GameServiceLauncher.exe", "EA AntiCheat"),
            ("__Installer/EAAntiCheat.Installer.exe", "EA AntiCheat"),
            ("Randgrid.sys", "Ricochet"),
            ("Game/Binaries/Win64/AntiCheatExpert/ACE-Base64.dll", "AntiCheatExpert"),
            ("BlackCipher/BlackCall64.aes", "BlackCipher"),
            ("HShield/HSInst.dll", "HackShield"),
            ("GameGuard.des", "nProtect GameGuard"),
            ("x3.xem", "XIGNCODE3"),
            ("Game/Binaries/Win64/EasyAntiCheat_x64.dll", "Easy Anti-Cheat"),
            ("Game/Binaries/Win64/BattlEye/BEService_x64.exe", "BattlEye"),
            ("NeacSafe64.sys", "NetEase Anti-Cheat Expert"),
        ]:
            with self.subTest(path):
                self.check(["Game.exe", path], anticheat=[name])

    def test_clean_game_has_no_anticheat(self):
        self.check(["Game.exe", "UnityPlayer.dll", "Game_Data/Plugins/steam_api64.dll", "Game_Data/ace.txt"],
                   anticheat=[])

    def test_ue4ss_beside_the_shipping_exe(self):
        w = "Game/Binaries/Win64/"
        r = self.check([w + "Game-Win64-Shipping.exe", w + "dwmapi.dll", w + "ue4ss/UE4SS.dll"],
                       loaders_installed=["UE4SS"])  # 4.0 layout
        self.assertEqual(r["loader_logs"], [w + "ue4ss/UE4SS.log"])
        r = self.check([w + "Game-Win64-Shipping.exe", w + "UE4SS.dll", w + "Mods/mods.txt"],
                       loaders_installed=["UE4SS"])  # old layout
        self.assertEqual(r["loader_logs"], [w + "UE4SS.log"])
        r = self.check(["UE4SS.dll"], loaders_installed=["UE4SS"])  # scan pointed at Win64 itself
        self.assertEqual(r["loader_logs"], ["UE4SS.log"])

    def test_two_proxy_loaders_warn(self):
        r = self.check(["UnityPlayer.dll", "BepInEx/core/BepInEx.dll", "MelonLoader/Latest.log"])
        self.assertTrue(any("winhttp.dll" in n for n in r["notes"]), r["notes"])

    def test_other_engines(self):
        self.check(["data.win"], engine="GameMaker")
        self.check(["www/js/rpg_core.js"], engine="RPG Maker MV/MZ")
        self.check(["Skyrim.esm"], engine="Bethesda Creation")

    def test_electron(self):
        r = self.check(["myapp.exe", "resources/app.asar", "resources/app.asar.unpacked/a.node"],
                       engine="Electron", runtime="app.asar")
        self.assertIn("integrity", r["notes"][0])
        self.check(["myapp.exe", "resources/app/package.json"], engine="Electron", runtime="app folder")
        self.check(["My.app/Contents/Resources/app/package.json"], engine="Electron", runtime="app folder")

    def test_nwjs(self):
        self.check(["CrossCode.exe", "nw.dll", "package.json", "assets/data/database.json"],
                   engine="NW.js", runtime="app folder")
        self.check(["game.exe", "nw.dll", "package.nw"], engine="NW.js", runtime="package.nw")
        self.check(["game.exe", "nw.dll", "package.nw/package.json"], engine="NW.js", runtime="app folder")
        # zip appended to the exe: a package.json that belongs to something else is not the game's
        self.check(["app.exe", "nw.dll", "tools/package.json"], engine="NW.js", runtime="package.nw")
        self.check(["game", "lib/libnw.so", "package.json"], engine="NW.js", runtime="app folder")
        self.check(["G.app/Contents/Resources/app.nw/package.json"], engine="NW.js", runtime="app folder")

    def test_web_shell_does_not_hide_the_real_engine(self):
        self.check(["Game.exe", "UnityPlayer.dll", "launcher/resources/app.asar"], engine="Unity")
        self.check(["nw.dll", "package.json", "www/js/rpg_core.js"], engine="RPG Maker MV/MZ")
        r = self.check(["game.exe", "data/world.bin", "Launcher/resources/app.asar"], engine="unknown", runtime=None)
        self.assertIn("Electron app in Launcher/", r["notes"][0])
        self.check(["game.exe", "resources/config.json", "package.json"], engine="unknown")

    def test_nwjs_below_the_root_is_only_a_note(self):
        for sub, files in (("launcher/", ["package.nw"]), ("launcher/", ["package.json", "index.html"]),
                           ("tools/mapeditor/", ["package.json"]), ("test/fix/", []), ("Win/", ["app.exe"])):
            r = self.check(["game.exe", "data/world.bin", sub + "nw.dll"] + [sub + f for f in files],
                           engine="unknown", runtime=None)
            self.assertIn(f"NW.js app in {sub}:", r["notes"][0])

    def test_second_exe_deeper_gives_a_launcher_note(self):
        for shell in ("resources/app.asar", "nw.dll"):
            r = self.check(["Launcher.exe", shell, "bin/x64/Game.exe"])
            self.assertTrue(any("bin/x64/Game.exe" in n for n in r["notes"]), r)
        r = self.check(["G.exe", "resources/app.asar", "resources/app.asar.unpacked/node_modules/7z/7za.exe",
                        "_CommonRedist/vcredist/vc.exe"], engine="Electron")
        self.assertFalse(any("launcher" in n for n in r["notes"]), r)

    def test_rpg_maker_in_a_macos_bundle(self):
        self.check(["Game.app/Contents/MacOS/nwjs", "Game.app/Contents/Resources/app.nw/package.json",
                    "Game.app/Contents/Resources/app.nw/www/js/rpg_core.js"], engine="RPG Maker MV/MZ")

    def test_unknown_and_bad_path(self):
        self.check(["readme.txt"], engine="unknown", loaders_installed=[])
        self.assertEqual(mw.main(["scan", "Z:/no/such/dir"]), 3)


class Safety(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.root = Path(self.d.name)

    def tearDown(self):
        self.d.cleanup()

    def w(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return p

    def test_backup_restore_roundtrip(self):
        save = self.w("saves/slot1.sav", "hp=10")
        cfg = self.w("game/config.ini", "a=1")
        r = mw.backup(self.root / "bk", [str(self.root / "saves"), str(cfg)], build="123")
        self.assertEqual(r["files"], 2)
        save.write_text("hp=0", encoding="utf-8")
        cfg.unlink()
        v = mw.restore(self.root / "bk", verify_only=True)
        self.assertEqual(len(v["live_differs"]), 2)
        self.assertEqual(save.read_text(encoding="utf-8"), "hp=0")
        r = mw.restore(self.root / "bk")
        self.assertEqual(r["restored"], 2)
        self.assertEqual(save.read_text(encoding="utf-8"), "hp=10")
        self.assertTrue(cfg.is_file())
        self.assertEqual(r["build"], "123")

    def test_backup_corruption_detected(self):
        self.w("saves/a.sav", "x")
        mw.backup(self.root / "bk", [str(self.root / "saves")])
        (self.root / "bk/files/0/a.sav").write_text("tampered", encoding="utf-8")
        self.assertFalse(mw.restore(self.root / "bk")["backup_ok"])

    def test_backup_refuses_nonempty(self):
        self.w("bk/x", "1")
        self.w("s/a", "1")
        with self.assertRaises(ValueError):
            mw.backup(self.root / "bk", [str(self.root / "s")])

    def test_proof_bepinex_loaded(self):
        self.w("BepInEx/LogOutput.log", "[Info   :   BepInEx] Loading [CoolMod 1.2.0]\n"
               "[Message:   BepInEx] Chainloader startup complete\n")
        self.assertEqual(mw.proof(self.root, "CoolMod")["verdict"], "loaded")
        self.assertEqual(mw.proof(self.root, "OtherMod")["verdict"], "not-seen")

    def test_proof_errored(self):
        self.w("MelonLoader/Latest.log", "[12:00] Failed to load Melon Assembly CoolMod.dll\n")
        self.assertEqual(mw.proof(self.root, "CoolMod")["verdict"], "errored")

    def test_proof_name_is_whole_identifier(self):
        # 0.1.0 bug: --mod Missing matched another mod's MissingMethodException
        self.w("BepInEx/LogOutput.log", "[Info   :   BepInEx] Loading [Missing 1.0.0]\n"
               "[Error  : Other] System.MissingMethodException: Other.Missing.Run\n")
        self.assertEqual(mw.proof(self.root, "Missing")["verdict"], "loaded")

    def test_publish_workshop_cli_default_visibility(self):
        # 0.1.0 bug: CLI without --visibility wrote "None"
        self.w("mod/a.txt", "1")
        self.assertEqual(mw.main(["publish-prep", "workshop", str(self.root / "mod"),
                                  "--appid", "1", "--changenote", "x"]), 0)
        vdf = (self.root / "mod.workshop.vdf").read_text(encoding="utf-8")
        self.assertIn('"visibility"\t\t"2"', vdf)

    def test_proof_ue4ss_and_nolog(self):
        self.assertEqual(mw.proof(self.root, "X")["verdict"], "no-log")
        self.w("Game/Binaries/Win64/ue4ss/UE4SS.log", "Starting Lua mod 'FastTravel'\n")
        self.assertEqual(mw.proof(self.root, "FastTravel")["verdict"], "loaded")

    def test_publish_workshop_needs_changenote(self):
        self.w("mod/a.txt", "1")
        with self.assertRaises(ValueError):
            mw.publish_prep("workshop", self.root / "mod", appid="1")
        r = mw.publish_prep("workshop", self.root / "mod", appid="1", changenote="first")
        vdf = Path(r["wrote"]).read_text(encoding="utf-8")
        self.assertIn('"changenote"\t\t"first"', vdf)
        self.assertIn('"publishedfileid"\t\t"0"', vdf)

    def test_publish_thunderstore(self):
        self.w("pkg/README.md", "hi")
        with self.assertRaises(ValueError):
            mw.publish_prep("thunderstore", self.root / "pkg", version="1.0")
        r = mw.publish_prep("thunderstore", self.root / "pkg", version="1.0.0", title="Cool_Mod")
        self.assertEqual(r["missing"], ["icon.png"])


class SourceAlign(unittest.TestCase):
    """A ramp prop compiled to climb model +y over a clip wedge climbing world +x: yaw 270 lines
    them up, yaw 90 is the mirrored escalator you ride through the air."""

    WEDGE = (((-100, -50, 0), (100, -50, 0), (100, 50, 0)),
             ((-100, -50, 0), (100, -50, 100), (100, 50, 100)),
             ((100, -50, 0), (100, 50, 0), (100, 50, 100)),
             ((-100, -50, 0), (100, -50, 0), (100, -50, 100)),
             ((-100, 50, 0), (100, 50, 0), (100, 50, 100)))

    def run_align(self, yaw, before=""):
        import struct
        verts = [(x, y, (y + 100) / 2) for x in (-50, 0, 50) for y in range(-100, 101, 25)]
        body = b"".join(bytes(16) + struct.pack("<8f", *v, 0, 0, 1, 0, 0) for v in verts)
        head = b"IDSV" + struct.pack("<3i8i3i", 4, 0, 1, len(verts), *[0] * 7, 0, 64, 64)
        head += struct.pack("<i", 64 + len(body))
        def plane(pl):
            return " ".join(f"({p[0]} {p[1]} {p[2]})" for p in pl)

        sides = "".join(f'side\n{{\n"plane" "{plane(pl)}"\n"material" "TOOLS/TOOLSPLAYERCLIP"\n}}\n' for pl in self.WEDGE)
        vmf = before + (f'world\n{{\n"classname" "worldspawn"\nsolid\n{{\n{sides}}}\n}}\nentity\n{{\n"classname" "prop_static"\n'
               f'"origin" "0 0 0"\n"angles" "0 {yaw} 0"\n"model" "models/t/ramp.mdl"\n}}\n')
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "models/t").mkdir(parents=True)
            (Path(d) / "models/t/ramp.vvd").write_bytes(head + body)
            (Path(d) / "m.vmf").write_text(vmf)
            return mw.source_align(Path(d) / "m.vmf", [d])

    def test_aligned_yaw(self):
        r = self.run_align(270)
        self.assertEqual((r["props_checked"], r["bad"]), (1, 0), r)

    def test_mirrored_yaw_is_flipped(self):
        r = self.run_align(90)
        self.assertEqual(r["pairs"][0]["verdict"], "flipped", r)
        self.assertIn("fix", r)

    def test_url_in_an_earlier_entity_does_not_hide_the_prop(self):
        # a // inside quotes is text; cutting it there swallowed the rest of the map: 0 props checked, exit 0
        ent = 'entity\n{\n"classname" "point_clientcommand"\n"message" "see https://example.com/a // b"\n}\n'
        r = self.run_align(90, before="// a real comment with a { brace\n" + ent)
        self.assertEqual((r["props_checked"], r["bad"]), (1, 1), r)

    def test_vmf_tree_comments_and_quotes(self):
        self.assertEqual(mw._vmf_tree('a // "x" {\n{ "k" "http://h/p" // tail\nbare v//c\n"e" "" }'),
                         [("a", [("k", "http://h/p"), ("bare", "v"), ("e", "")])])

    def test_quarter_turn_is_misaligned(self):
        self.assertEqual(self.run_align(0)["pairs"][0]["verdict"], "misaligned")


if __name__ == "__main__":
    unittest.main()

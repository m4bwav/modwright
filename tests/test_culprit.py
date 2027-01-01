import json
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "modwright" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import culprit  # noqa: E402


class Culprit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.state = self.dir / "s.json"

    def begin(self, lines, **kw):
        (self.dir / "mods.txt").write_text("\n".join(lines), encoding="utf-8")
        return culprit.culprit(self.state, mods=self.dir / "mods.txt", **kw)

    def play(self, step, bads, needs=None, log=False):
        """Answer as a game would that crashes with every mod of a set on; a start with a mod missed gives no answer."""
        starts = []
        while step["verdict"] == "start":
            on = set(json.loads(self.state.read_text(encoding="utf-8"))["now"])
            starts.append(on)
            self.assertLess(len(starts), 200)
            miss = [(m, d) for m, ds in (needs or {}).items() if m in on for d in ds if d not in on]
            said = "other" if miss else "crash" if any(b <= on for b in bads) else "ok"
            step = culprit.culprit(self.state, answer=said, needs=[f"{m} <- {d}" for m, d in miss[:1]] if log else ())
        return step, starts

    def test_one_bad_mod_among_sixty(self):
        mods = [f"m{i}" for i in range(60)]
        for bad in ("m0", "m31", "m59"):
            with self.subTest(bad):
                self.state.unlink(missing_ok=True)
                end, starts = self.play(self.begin(mods), [{bad}])
                self.assertEqual((end["verdict"], end["off"], end["culprits"][0]["mods"]), ("found", [bad], [bad]))
                self.assertLessEqual(len(starts), 9)
                self.assertEqual(starts[0], set())
                self.assertNotIn("doubt", end)

    def test_a_pair_is_named_and_only_one_of_it_goes_off(self):
        rnd = random.Random(3)
        mods = [f"m{i}" for i in range(60)]
        for _ in range(20):
            pair = set(rnd.sample(mods, 2))
            self.state.unlink(missing_ok=True)
            end, starts = self.play(self.begin(mods), [pair])
            self.assertEqual(set(end["culprits"][0]["mods"]), pair)
            self.assertEqual(len(end["off"]), 1)
            self.assertLessEqual(len(starts), 17)

    def test_two_bad_mods_apart_are_both_found(self):
        end, _ = self.play(self.begin([f"m{i}" for i in range(20)]), [{"m3"}, {"m11"}])
        self.assertEqual(sorted(end["off"]), ["m11", "m3"])
        self.assertIn("doubt", end)

    def test_no_start_lacks_a_needed_mod(self):
        needs = {"a": ["lib"], "b": ["lib", "core"], "lib": ["core"], "d": ["a"]}
        lines = ["d <- a", "b <- LIB; core", "a <- lib", "x", "y", "# a remark", "", "lib <- core", "core", "z"]
        for bad in ("lib", "d", "core", "z"):
            with self.subTest(bad):
                self.state.unlink(missing_ok=True)
                end, starts = self.play(self.begin(lines), [{bad}], needs)
                self.assertEqual(end["culprits"][0]["mods"], [bad])
                for on in starts:
                    self.assertFalse([m for m in on for d in needs.get(m, ()) if d not in on])
        end = culprit.culprit(self.state)
        self.assertEqual(end["verdict"], "found")

    def test_a_library_goes_off_with_the_mods_that_need_it(self):
        end, starts = self.play(self.begin(["lib", "a <- lib", "b <- a", "c"]), [{"lib"}], {"a": ["lib"], "b": ["a"]})
        self.assertEqual((end["culprits"][0]["switch_off"], end["culprits"][0]["needed_by"]), ("lib", ["a", "b"]))
        self.assertEqual(starts[-1], {"c"})

    def test_of_a_pair_the_one_goes_off_that_nothing_needs(self):
        end, _ = self.play(self.begin(["x", "lib", "a <- lib", "b <- lib"]), [{"lib", "x"}], {"a": ["lib"], "b": ["lib"]})
        self.assertEqual(end["off"], ["x"])

    def test_needs_that_circle(self):
        end, starts = self.play(self.begin(["c", "d", "e", "a <- b", "b <- a"]), [{"b"}], {"a": ["b"], "b": ["a"]})
        self.assertEqual((end["verdict"], sorted(end["off"])), ("found", ["a", "b"]))
        for on in starts:
            self.assertEqual("a" in on, "b" in on)

    def test_a_need_from_the_log_lets_a_stuck_search_go_on(self):
        mods = [f"m{i}" for i in range(40)]
        needs = {"m1": ["m38"]}
        stuck, starts = self.play(self.begin(mods), [{"m20"}], needs)
        self.assertEqual(stuck["verdict"], "stuck")
        self.assertLessEqual(len(starts), 7)
        self.assertIn("m20", stuck["suspects"])
        end, _ = self.play(culprit.culprit(self.state, needs=["M1 <- m38"]), [{"m20"}], needs)
        self.assertEqual((end["verdict"], end["off"]), ("found", ["m20"]))

    def test_earlier_starts_settle_others(self):
        """BepInEx starts the game without a mod whose needed mod is off, so a crash of a and b without d was b's."""
        st = {"mods": list("abcd"), "needs": {"a": ["d"], "b": [], "c": [], "d": []}, "recent": [],
              "answers": [{"on": ["a", "b"], "said": "crash"}, {"on": ["c", "d"], "said": "ok"}]}
        search = culprit.Search(st)
        for on, want in (("b", "crash"), ("bc", "crash"), ("c", "ok"), ("d", "ok"), ("cd", "ok")):
            self.assertEqual(search.said(on, "", []), want)
        for on in ("ad", "acd"):
            with self.assertRaises(culprit.Ask):
                search.said(on, "", [])

    def test_the_first_mod_found_is_said_at_once(self):
        """Without one of a pair the crash is gone: nobody has to make the starts that find the other one."""
        step, pair = self.begin([f"m{i}" for i in range(50)]), {"m9", "m33"}
        while "found_so_far" not in step:
            on = set(json.loads(self.state.read_text(encoding="utf-8"))["now"])
            step = culprit.culprit(self.state, answer="crash" if pair <= on else "ok")
        self.assertEqual(step["found_so_far"], ["m33"])
        self.assertLessEqual(step["starts"], 7)

    def test_recent_mods_are_asked_about_first(self):
        step = self.begin([f"m{i}" for i in range(100)], recent=["M7", "m50"])
        self.assertEqual(step["on"], 0)
        culprit.culprit(self.state, answer="ok")
        now = json.loads(self.state.read_text(encoding="utf-8"))["now"]
        self.assertEqual(len(now), 98)
        self.assertNotIn("m7", now)
        end, starts = self.play(culprit.culprit(self.state), [{"m50"}])
        self.assertEqual(end["off"], ["m50"])
        self.assertLessEqual(len(starts), 4)

    def test_the_game_itself(self):
        self.begin(["a", "b"])
        self.assertEqual(culprit.culprit(self.state, answer="crash")["verdict"], "not-a-mod")

    def test_undo_asks_the_same_again(self):
        self.begin([f"m{i}" for i in range(16)])
        culprit.culprit(self.state, answer="ok")
        now = json.loads(self.state.read_text(encoding="utf-8"))["now"]
        culprit.culprit(self.state, answer="crash")
        step = culprit.culprit(self.state, undo=True)
        self.assertEqual((json.loads(self.state.read_text(encoding="utf-8"))["now"], step["starts"]), (now, 1))

    def test_what_to_switch_leads_from_one_start_to_the_next(self):
        step, on = self.begin([f"m{i}" for i in range(30)]), {f"m{i}" for i in range(30)}
        while step["verdict"] == "start":
            on = on - set(step["switch_off"]) | set(step["switch_on"])
            self.assertEqual(on, set(json.loads(self.state.read_text(encoding="utf-8"))["now"]))
            self.assertEqual(step["on"], len(on))
            step = culprit.culprit(self.state, answer="crash" if {"m4", "m22"} <= on else "ok")
        self.assertEqual(set(step["culprits"][0]["mods"]), {"m4", "m22"})

    def test_mod_folder_with_manifests(self):
        for name, man in (("A-Lib", '{"dependencies": ["BepInEx-BepInExPack-5.4.2100"]}'), ("B-Mod", '{"dependencies": ["A-Lib-1.0.2", "C-Gone-2.0.0"]}'),
                          ("D-Odd", "[1]"), ("E-Bad", "{broken"), ("F-List", '{"dependencies": [5, null]}')):
            (self.dir / "plugins" / name).mkdir(parents=True)
            (self.dir / "plugins" / name / "manifest.json").write_text("\ufeff" + man, encoding="utf-8")
        (self.dir / "plugins" / "loose.dll").write_bytes(b"")
        (self.dir / "plugins" / "readme.txt").write_text("x", encoding="utf-8")
        step = culprit.culprit(self.state, folder=self.dir / "plugins")
        self.assertEqual((step["of"], step["not_in_the_list"]), (6, ["B-Mod needs C-Gone"]))
        self.assertEqual(json.loads(self.state.read_text(encoding="utf-8"))["needs"]["B-Mod"], ["A-Lib"])

    def test_command_line_and_bad_input(self):
        def run(*a):
            r = subprocess.run([sys.executable, str(SCRIPTS / "mw.py"), "culprit", str(self.state), *a], capture_output=True, text=True, encoding="utf-8")
            return r.returncode, r.stdout, r.stderr
        lst = self.dir / "l.txt"
        lst.write_text("only\n", encoding="utf-8")
        self.assertEqual(run("--mods", str(lst))[0], 3)
        self.assertEqual(run("--answer", "ok")[0], 3)   # no search yet
        self.assertFalse(self.state.exists())
        lst.write_text("one\nzwölf\n", encoding="utf-8")
        code, out, _ = run("--mods", str(lst))
        self.assertEqual((code, json.loads(out)["verdict"]), (0, "start"))
        self.assertEqual(run("--mods", str(lst))[0], 3)   # never writes over a search
        self.assertEqual(run("--needs", "one <- nobody")[0], 3)
        self.assertEqual(run("--needs", "one")[0], 3)
        self.assertEqual(run("--undo")[0], 3)
        self.assertEqual(run("--answer", "ok")[0], 0)
        self.state.write_text("[]", encoding="utf-8")
        self.assertEqual(run("--answer", "ok")[0], 3)


if __name__ == "__main__":
    unittest.main()

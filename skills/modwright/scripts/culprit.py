"""Which mod crashes the game, or which two or three together: asks for one game start at a time. Used by `mw.py culprit`.

Provenance: written fresh. Idea: cut a failing set down by halves and keep what still fails (Zeller, Why Programs Fail,
2nd ed., ch. 5 and 13). Changed for mods: a mod stands behind the mods it needs, and the search looks for the shortest
start of that list that still crashes. Each mod found costs about log2(number of mods) starts, a pair is found as
surely as a single mod, and no start lacks a needed mod that is known.
"""
import json
import os
import re
from pathlib import Path

ARROW = "<-"
LOADER = re.compile(r"BepInExPack|BepInEx_?pack|MelonLoader", re.I)

PATIENCE = 5  # starts in one round that do not get far enough, before the log has to say which mod is missed


class Ask(Exception):
    """The next start that has to be made: the mods that are on, and why."""


def parse_line(line):
    name, _, needs = line.partition(ARROW)
    return name.strip(), [n.strip() for n in needs.split(";") if n.strip()]


def read_list(path):
    """{mod: [needed]} from a text file: one mod per line, `Mod <- Needed; Needed` when it needs others, # for a remark."""
    mods = {}
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        if line.strip() and not line.lstrip().startswith("#"):
            name, needs = parse_line(line)
            if not name:
                raise ValueError(f"no mod name in the line: {line.strip()[:80]}")
            mods.setdefault(name, []).extend(needs)
    return mods


def read_folder(path):
    """{mod: [needed]} from a mod folder: each subfolder or mod file is a mod; a Thunderstore manifest.json names its needs."""
    mods = {}
    for p in sorted(Path(path).iterdir(), key=lambda p: p.name.lower()):
        if p.is_dir():
            try:
                man = json.loads((p / "manifest.json").read_text(encoding="utf-8-sig"))
                deps = man.get("dependencies") if isinstance(man, dict) else None
            except (OSError, ValueError):
                deps = None
            deps = [d for d in deps if isinstance(d, str)] if isinstance(deps, list) else []
            mods[p.name] = [n for n in (re.sub(r"-\d+(\.\d+)*$", "", d) for d in deps) if not LOADER.search(n)]
        elif p.suffix.lower() in (".dll", ".pak", ".jar", ".zip", ".esp", ".esm", ".esl", ".mod"):
            mods[p.name] = []
    return mods


def close(mods, needs):
    """The mods and all that they need."""
    out, todo = set(mods), list(mods)
    while todo:
        for d in needs[todo.pop()]:
            if d not in out:
                out.add(d)
                todo.append(d)
    return out


def working(mods, needs):
    """The mods that can load: without those whose needed mod is off."""
    out = set(mods)
    while True:
        lame = {m for m in out if any(d not in out for d in needs[m])}
        if not lame:
            return frozenset(out)
        out -= lame


def in_order(mods, needs):
    """The list with every mod behind the ones it needs, else as it came."""
    out, seen = [], set()
    for first in mods:
        stack = [(first, iter(needs[first]))] if first not in seen else []
        seen.add(first)
        while stack:
            mod, rest = stack[-1]
            d = next(rest, None)
            if d is None:
                out.append(mod)
                stack.pop()
            elif d not in seen:
                seen.add(d)
                stack.append((d, iter(needs[d])))
    return out


class Search:
    def __init__(self, st):
        self.mods, self.needs, self.recent = st["mods"], st["needs"], set(st["recent"])
        self.so_far = []  # the mods found in this round
        self.answers = [(frozenset(a["on"]), working(a["on"], self.needs), a["said"]) for a in st["answers"]]

    def said(self, on, why, suspects):
        """ok, crash or other for these mods: from an earlier start when one settles it, else asks for a start."""
        on = frozenset(on)
        able = working(on, self.needs)
        for _, mods, said in self.answers:
            if said == "crash" and mods <= able:
                return "crash"
            if said == "ok" and able <= mods:
                return "ok"
        if any(said == "other" and mods == on for mods, _, said in self.answers):
            return "other"
        raise Ask(on, why, suspects)

    def smallest(self, live):
        """A set of mods that crashes the game, none of which can be left out. (found, None), or (found, suspects) when stuck."""
        found, rest = [], in_order([m for m in live if m not in self.recent] + [m for m in live if m in self.recent], self.needs)
        while not found or self.said(close(found, self.needs), "do these alone crash it", found) != "crash":
            base = close(found, self.needs)
            lo, hi, no_answer = 0, len(rest), set()
            if not hi:
                return found, []
            tail = next((i for i, m in enumerate(rest) if m in self.recent and self.recent.issuperset(rest[i:])), None)
            while hi - lo > 1:
                cuts = [i for i in range(lo + 1, hi) if i not in no_answer]
                if not cuts or len(no_answer) >= PATIENCE:
                    return found, rest[lo:hi]
                cut = tail if tail in cuts and not found and lo == 0 and hi == len(rest) else min(cuts, key=lambda i: abs(i - (lo + hi) / 2))
                said = self.said(base | close(rest[:cut], self.needs), "which half holds it", rest[lo:hi])
                if said == "crash":
                    hi = cut
                elif said == "ok":
                    lo = cut
                else:
                    no_answer.add(cut)
            found.append(rest[hi - 1])
            self.so_far = found
            rest = rest[:hi - 1]
        return found, None

    def run(self):
        """The verdict; raises Ask while a start is missing."""
        said = self.said((), "is it a mod at all", self.mods)
        if said != "ok":
            return {"verdict": "not-a-mod", "then": "The game " + ("crashes" if said == "crash" else "does not run") + " with every mod off: "
                    "verify the game files, and look at the loader, the graphics driver and the save before any mod."}
        live, sets, off = list(self.mods), [], []
        while True:
            found, suspects = self.smallest(live)
            if suspects is not None:
                return {"verdict": "stuck", "culprits": sets, "suspects": found + suspects, "off": off,
                        "then": "Too many starts without an answer. Read the loader log for a mod that is missed by name and add it "
                                "with --needs \"Mod <- Needed\": the search goes on from here. Or switch the suspects off together and go on without them."}
            drop = min(reversed(found), key=lambda m: sum(m in close([x], self.needs) for x in live))
            gone = [m for m in live if drop in close([m], self.needs)]
            sets.append({"mods": found, "switch_off": drop, "needed_by": [m for m in gone if m != drop],
                         "was_on_too": sorted(close(found, self.needs) - set(found))})
            live, off, self.so_far = [m for m in live if m not in gone], off + gone, []
            said = self.said(live, "does all the rest run", off)
            if said != "crash":
                out = {"verdict": "found", "culprits": sets, "off": off,
                       "then": "All the other mods run together." if said == "ok" else "The start with all the other mods gave no answer: try it once more by hand."}
                if len(sets) > 1 or len(sets[0]["mods"]) > 2:
                    out["doubt"] = ("More than one pair is rare. Does the crash come at every start? If not, an ok proved little: "
                                    "search again in a new file and answer ok only after several good starts.")
                return out


def name_of(text, mods):
    hit = [m for m in mods if m.casefold() == text.strip().casefold()]
    if len(hit) != 1:
        raise ValueError(f"no mod of that name in the list: {text.strip()}")
    return hit[0]


def load(path):
    st = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(st, dict) or not all(isinstance(st.get(k), t) for k, t in (("mods", list), ("needs", dict), ("recent", list), ("answers", list))):
        raise ValueError(f"{path} is no culprit file")
    return st


def save(path, st):
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(json.dumps(st, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def culprit(path, mods=None, folder=None, recent=(), answer=None, needs=(), undo=False):
    """One step: take the answer to the last start, say which mods to switch for the next, or name the culprit."""
    out = {}
    if mods or folder:
        if Path(path).exists():
            raise ValueError(f"{path} holds a search already: go on with --answer, or take another file name")
        got = read_list(mods) if mods else read_folder(folder)
        if len(got) < 2:
            raise ValueError(f"{len(got)} mods in {mods or folder}: nothing to search")
        by_case = {m.casefold(): m for m in got}
        st = {"mods": list(got), "recent": [name_of(r, got) for r in recent], "answers": [],
              "needs": {m: sorted({by_case[n.casefold()] for n in ns if n.casefold() in by_case} - {m}) for m, ns in got.items()}}
        lost = [f"{m} needs {n}" for m, ns in got.items() for n in dict.fromkeys(ns) if n.casefold() not in by_case]
        if lost:
            out["not_in_the_list"] = lost  # a crash often ends here already
        st["answers"].append({"on": st["mods"], "said": "crash"})
    else:
        st = load(path)
    if undo:
        if len(st["answers"]) < 2:
            raise ValueError("no answer to take back")
        st["answers"].pop()
    for line in needs:
        mod, wants = parse_line(line)
        if not wants:
            raise ValueError("--needs takes \"Mod <- Needed\"")
        mod = name_of(mod, st["mods"])
        st["needs"][mod] = sorted(set(st["needs"][mod]) | {name_of(w, st["mods"]) for w in wants} - {mod})
    if answer:
        if st.get("now") is None:
            raise ValueError("no start is waiting for an answer")
        st["answers"].append({"on": st["now"], "said": answer})
    before = st["answers"][-1]["on"]
    search = Search(st)
    try:
        out.update(search.run())
        st["now"] = None
    except Ask as a:
        on, why, suspects = a.args
        st["now"] = [m for m in st["mods"] if m in on]
        out.update(verdict="start", why=why, suspects=len(suspects), on=len(on), of=len(st["mods"]),
                   switch_off=[m for m in before if m not in on], switch_on=[m for m in st["now"] if m not in before],
                   then="Start the game, do what crashed it, then --answer ok, crash or other (other: it did not get that far).")
        if search.so_far:
            out["found_so_far"] = search.so_far
            out["then"] += (f" You may stop here: with {search.so_far[0]} off and all others on the crash should be gone. "
                            "Going on tells whether it is that mod alone or one it does not get on with.")
    out["starts"] = len(st["answers"]) - 1
    save(path, st)
    return out

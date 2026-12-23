# Tests

Backs [SKILL.md](skills/modwright/SKILL.md). See also [RESEARCH.md](RESEARCH.md), [CHANGELOG.md](CHANGELOG.md), [LEARNINGS.md](LEARNINGS.md).

- Unit: `python -m unittest discover -s tests` (30 tests, fake installs built in temp folders).
- Skill evals: `evals/evals.json` (6 cases: anticheat, proof, backup, loader, two-loaders, decoy-minecraft; fixtures in `evals/fixtures`). The decoy was added on 2026-12-22 and has not been run. Each run works on a fresh copy.
- T-002 2026-12-21, `evergreen.py worth --ab` (headless `claude -p`, fresh temp folder per run, Sonnet 5.5), three runs per arm: anticheat, loader and the new two-loaders case each passed 3/3 with the skill and 3/3 without, so none of them shows a gain. The skill loaded in 3/3, 2/3 and 0/3 runs. No run wrote to the fixture game. One no-skill loader run found and read the skill on disk, so that baseline is not clean. anticheat and loader first came out ungradable because `evidence` was a sentence; it was dropped and the saved replies were graded with the regexes. Not covered: proof and backup were not re-run.
- T-001 2026-11-21, one run each, graded by the parent session on evergreen-tester reports: with skill 4/4, bare baseline 4/4. With the skill, agents ran `mw.py scan` (exit 2 on arena), `mw.py proof`, `mw.py backup` and `restore --verify`. No trigger proxy run: the plugin was not installed during the run.

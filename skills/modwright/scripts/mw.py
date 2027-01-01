#!/usr/bin/env python3
"""modwright mw.py: safety and proof checks for modding a game install. Stdlib only.

  mw.py scan <install> [--json]                     engine, runtime, anti-cheat, loaders
  mw.py backup <out> <path>... [--build ID]         copy files/dirs + SHA-256 manifest.json
  mw.py restore <backup> [--verify]                 copy back (or only check hashes)
  mw.py proof <install> --mod NAME [--log FILE]     loader log: loaded / errored / not-seen
  mw.py publish-prep workshop|thunderstore <dir> ... write the upload file; never uploads
  mw.py culprit <state.json> --mods LIST|--from DIR which mod, or pair, crashes the game; then --answer ok|crash|other
  mw.py source-align <map.vmf> --models DIR         Source props vs the clip brushes under them
Exit codes: 0 ok, 1 check failed (proof not loaded, hash mismatch, prop misaligned), 2 anti-cheat present
(stop gate), 3 bad path or input.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

ANTICHEAT = {  # marker (dir or file name, lower case) -> name
    "easyanticheat": "Easy Anti-Cheat", "easyanticheat_eos": "Easy Anti-Cheat",
    "battleye": "BattlEye", "mhypbase.dll": "miHoYo protect", "vgk.sys": "Riot Vanguard",
    "xigncode": "XIGNCODE3", "gameguard": "nProtect GameGuard",
    "pnkbstra.exe": "PunkBuster", "equ8.dll": "EQU8",
    # file names checked against SteamDatabase/FileDetectionRuleSets rules.ini on 2026-12-21
    "easyanticheat.dll": "Easy Anti-Cheat", "easyanticheat_x64.dll": "Easy Anti-Cheat",
    "eac_server64.dll": "Easy Anti-Cheat", "easyanticheat_setup.exe": "Easy Anti-Cheat",
    "easyanticheat_eos_setup.exe": "Easy Anti-Cheat",
    "beservice.exe": "BattlEye", "beservice_x64.exe": "BattlEye",
    "equ8_conf.json": "EQU8", "gameguard.des": "nProtect GameGuard",
    "pbsvc.exe": "PunkBuster", "pbsv.dll": "PunkBuster", "punkbuster": "PunkBuster",
    "randgrid.sys": "Ricochet", "tp3helper.exe": "TenProtect",
    "anticheatexpert": "AntiCheatExpert", "aceantibotclient": "AntiCheatExpert",
    "blackcall.aes": "BlackCipher", "blackcall64.aes": "BlackCipher", "blackcat64.sys": "BlackCipher",
    "hshield": "HackShield", "fredaikisanticheat": "FredaikisAntiCheat",
    "neacsafe64.sys": "NetEase Anti-Cheat Expert", "neacsafe64_ex.sys": "NetEase Anti-Cheat Expert",
    "nep2.dll": "NetEase Yidun", "anybrainsdk.dll": "Anybrain",
}
ANTICHEAT_PREFIX = {"eaanticheat": "EA AntiCheat"}  # EAAntiCheat.Installer.exe, .GameServiceLauncher.exe
ANTICHEAT_SUFFIX = {".xem": "XIGNCODE3"}
LOADERS = [  # (relative path that proves it, name)
    ("BepInEx/core/BepInEx.Unity.IL2CPP.dll", "BepInEx 6 (IL2CPP)"),
    ("BepInEx/core/BepInEx.Unity.Mono.dll", "BepInEx 6 (Mono)"),
    ("BepInEx/core/BepInEx.dll", "BepInEx 5"),
    ("MelonLoader", "MelonLoader"),
    ("UnityModManager", "Unity Mod Manager"),
    ("ue4ss", "UE4SS"),
    ("smapi-internal", "SMAPI"),
]
LOGS = {
    "BepInEx 5": "BepInEx/LogOutput.log",
    "BepInEx 6 (Mono)": "BepInEx/LogOutput.log",
    "BepInEx 6 (IL2CPP)": "BepInEx/LogOutput.log",
    "MelonLoader": "MelonLoader/Latest.log",
    "Unity Mod Manager": "UnityModManager/Log.txt",
    "UE4SS": "ue4ss/UE4SS.log",
    "SMAPI": "%APPDATA%/StardewValley/ErrorLogs/SMAPI-latest.txt",
}
RECOMMEND = {
    ("Unity", "Mono"): "BepInEx 5 (or MelonLoader)",
    ("Unity", "IL2CPP"): "BepInEx 6 (or MelonLoader)",
    ("Unity", None): "check runtime, then BepInEx or MelonLoader",
    ("Unreal", None): "UE4SS (+ pak mods)",
    ("Godot", None): "pck override; gdsdecomp to inspect",
    ("XNA/FNA/MonoGame", None): "Harmony / BepInEx 6 .NET",
    ("Minecraft", None): "route to minewright (Forge/Fabric)",
    ("Bethesda Creation", None): "SKSE/F4SE + plugins.txt",
    ("GameMaker", None): "UndertaleModTool",
    ("Ren'Py", None): "unrpa/unrpyc, game/ overrides",
    ("RPG Maker MV/MZ", None): "js/plugins",
    ("Source", None): "addons/ or VPK",
    ("Electron", "app folder"): "the game's own mod folder if it has one, else edit a backed-up copy of resources/app",
    ("Electron", "app.asar"): "the game's own mod folder if it has one, else @electron/asar extract, edit and pack a copy",
    ("NW.js", "app folder"): "the game's own mod loader if it has one (CrossCode: CCLoader), else edit the loose files",
    ("NW.js", "package.nw"): "the game's own mod loader if it has one, else unzip a copy of package.nw (or of the zip appended to the exe)",
}


def _entries(root, depth=4):
    names, rels = set(), {}
    for dirpath, dirs, files in os.walk(root):
        rel = Path(dirpath).relative_to(root)
        # a macOS bundle puts its files three folders deeper (X.app/Contents/Resources)
        bundle = rel.as_posix().split("/")[0].lower().endswith(".app")
        if len(rel.parts) >= depth + 3 * bundle:
            dirs[:] = []
        for n in dirs + files:
            names.add(n.lower())
            rels[(rel / n).as_posix().lower()] = (rel / n).as_posix()
    return names, rels


def _web_wrapper(rels):
    """(engine, runtime, notes) for a game that is a web page in a desktop shell. Ask only after the real
    engines: a native game may ship an Electron launcher, and RPG Maker MV runs on NW.js.
    harvestwright: ishandutta2007-macx https://github.com/ishandutta2007/MACX tier - 2026-12-22
    Layouts: Electron's application-distribution page; NW.js's Package and Distribute page; the nw.dll and
    nw.pak file names also in SteamDatabase/FileDetectionRuleSets.
    Only a shell at the install root (or in a macOS bundle there) is called the engine. In a subfolder it may be
    a launcher, a map editor or a test fixture, and file names cannot tell: that gets a note."""
    res = r"((?:(?:[^/]+\.app/)?contents/)?resources/)"
    nw = r"(nw\.dll|nw\.pak|nw_100_percent\.pak|(?:lib/)?libnw\.so|package\.nw|app\.nw)"
    for r in sorted(rels):
        asar, loose = re.fullmatch(res + r"app\.asar", r), re.fullmatch(res + r"app/package\.json", r)
        shell = re.fullmatch(res + "?" + nw, r)
        if asar or loose:  # sorted, so app.asar comes before app/, the order Electron looks for them
            engine, runtime = "Electron", "app.asar" if asar else "app folder"
        elif shell:  # package.nw and app.nw may be a zip or a plain folder of that name
            at = shell.group(1) or ""
            engine, runtime = "NW.js", "app folder" if any(
                at + p + "package.json" in rels for p in ("", "package.nw/", "app.nw/")) else "package.nw"
        else:
            continue
        notes = []
        if runtime == "app.asar":
            notes.append("Electron checks app.asar against a hash when the developer turned asar integrity on; if a "
                         "repacked archive makes the game quit at start, restore the backup and stop. Never patch the "
                         "exe's fuses.")
        exe = next((x for x in sorted(rels) if re.fullmatch(r"(?!.*(redist|node_modules|resources)).+/[^/]+\.exe", x)), None)
        if exe:
            notes.append(f"{engine} may be only the launcher here: there is another program at {rels[exe]}. "
                         "If that is the game, scan its folder.")
        return engine, runtime, notes
    deep = min((m for r in rels for m in [re.fullmatch(r"(.+/)(resources/app(?:\.asar|/package\.json)|" + nw + ")", r)]
                if m), key=lambda m: (m.group(1).count("/"), m.group(0)), default=None)
    if deep:
        kind = "Electron" if deep.group(2).startswith("resources/app") else "NW.js"
        return "unknown", None, [f"{kind} app in {rels[deep.group(0)][:len(deep.group(1))]}: the game itself, or only "
                                 "a launcher or tool. If the game's exe is in there, scan that folder."]
    return "unknown", None, []


def scan(install):
    root = Path(install)
    names, rels = _entries(root)

    def has(n):
        return n.lower() in names

    def ext(*e):
        return any(n.endswith(e) for n in names)

    engine, runtime, notes = "unknown", None, []
    if has("unityplayer.dll") or any(r.endswith("_data") and "/" not in r for r in rels):
        engine = "Unity"
        if has("gameassembly.dll") or has("global-metadata.dat"):
            runtime = "IL2CPP"
        elif has("assembly-csharp.dll"):
            runtime = "Mono"
    elif ext("-shipping.exe", ".utoc") or any(r.endswith(".pak") and "content/paks" in r for r in rels):
        engine = "Unreal"
    elif ext(".pck"):
        engine = "Godot"
    elif has("data.win"):
        engine = "GameMaker"
    elif ext(".rpa") or has("renpy"):
        engine = "Ren'Py"
    elif any(n.startswith(("rpg_", "rmmz_")) and n.endswith(".js") for n in names):
        engine = "RPG Maker MV/MZ"
    elif has("gameinfo.txt") or ext(".vpk"):
        engine = "Source"
    elif ext(".esm", ".ba2", ".bsa"):
        engine = "Bethesda Creation"
    elif has("fna.dll") or has("monogame.framework.dll") or ext(".xnb"):
        engine = "XNA/FNA/MonoGame"
    elif has(".minecraft") or (ext(".jar") and has("versions")):
        engine = "Minecraft"
    else:
        engine, runtime, notes = _web_wrapper(rels)

    anticheat = sorted({v for k, v in ANTICHEAT.items() if has(k)}
                       | {v for k, v in ANTICHEAT_PREFIX.items() if any(n.startswith(k) for n in names)}
                       | {v for k, v in ANTICHEAT_SUFFIX.items() if ext(k)})
    loaders = []
    for p, name in LOADERS:
        if (root / p).exists() and name not in loaders:
            loaders.append(name)
    logs = [LOGS[x] for x in loaders if x in LOGS]
    # UE4SS sits beside the shipping exe (<Game>/Binaries/Win64), not at the install root:
    # 4.0 keeps UE4SS.dll in a ue4ss folder there, older installs keep it next to the exe.
    for r in sorted(rels):
        here = r[:-len("ue4ss.dll")]
        if r != here + "ue4ss.dll" or here + "ue4ss/ue4ss.dll" in rels:
            continue
        if "UE4SS" not in loaders:
            loaders.append("UE4SS")
        logs = [x for x in logs if x != LOGS["UE4SS"]] + [rels[r][:len(here)] + "UE4SS.log"]
        break
    if "MelonLoader" in loaders and any(x.startswith("BepInEx") for x in loaders):
        notes.append("BepInEx and MelonLoader are both installed: both can load through winhttp.dll "
                     "(MelonLoader's default since 0.7.4), so one overwrites the other. Keep one.")
    if anticheat:
        notes.append("Anti-cheat present: stop. No injection or memory patching; "
                     "only official mod routes, single-player or offline.")
    if not loaders:
        notes.append("No mod loader installed yet. Back up saves before installing one.")
    return {
        "install": str(root), "engine": engine, "runtime": runtime, "anticheat": anticheat,
        "loaders_installed": loaders,
        "recommended_loader": RECOMMEND.get((engine, runtime), "unknown: inspect by hand"),
        "loader_logs": logs, "notes": notes,
    }


def _sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def backup(out, paths, build=None):
    """Copy each path (file or dir) into out/files/<n>/ and write a hash manifest."""
    out = Path(out)
    if out.exists() and any(out.iterdir()):
        raise ValueError(f"backup folder not empty: {out}")
    items = []
    for i, src in enumerate(paths):
        src = Path(src).resolve()
        if not src.exists():
            raise ValueError(f"missing: {src}")
        files = [src] if src.is_file() else sorted(p for p in src.rglob("*") if p.is_file())
        base = src.parent if src.is_file() else src
        for f in files:
            rel = f.relative_to(base).as_posix()
            dst = out / "files" / str(i) / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dst)
            items.append({"slot": i, "rel": rel, "sha256": _sha(f), "size": f.stat().st_size})
    sources = [str(Path(p).resolve()) for p in paths]
    man = {"made": time.strftime("%Y-%m-%dT%H:%M:%S"), "build": build,
           "sources": sources, "kinds": ["file" if Path(p).is_file() else "dir" for p in sources],
           "files": items}
    (out / "manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")
    return {"backup": str(out), "files": len(items), "build": build}


def restore(bdir, verify_only=False):
    bdir = Path(bdir)
    man = json.loads((bdir / "manifest.json").read_text(encoding="utf-8"))
    bad, changed, restored = [], [], 0
    for it in man["files"]:
        copy = bdir / "files" / str(it["slot"]) / it["rel"]
        if not copy.is_file() or _sha(copy) != it["sha256"]:
            bad.append(it["rel"])
            continue
        src = Path(man["sources"][it["slot"]])
        live = (src.parent if man["kinds"][it["slot"]] == "file" else src) / it["rel"]
        if not live.is_file() or _sha(live) != it["sha256"]:
            changed.append(live.as_posix())
            if not verify_only:
                live.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(copy, live)
                restored += 1
    return {"backup_ok": not bad, "corrupt_in_backup": bad,
            "live_differs": changed, "restored": restored, "build": man.get("build")}


LOAD_LINES = [r"Loading \[{m}", r"Starting Lua mod '{m}'", r"Mod '{m}' loaded",
              r"\b{m}\b.*\b(loaded|initiali[sz]ed|by )", r"^\s*\d+\)\s*{m}\b", r"Melon.*{m}"]
ERR_RE = r"(error|exception|failed|could not load).*{m}|{m}.*(error|exception|failed)"


def proof(install, mod, log=None):
    root = Path(install)
    logs = [Path(log)] if log else []
    if not logs:
        for rel in ("BepInEx/LogOutput.log", "MelonLoader/Latest.log", "UnityModManager/Log.txt",
                    "ue4ss/UE4SS.log", "UE4SS.log", "Mods/mods.log", "logs/latest.log",
                    "garrysmod/console.log"):
            logs += [p for p in root.rglob(rel.split("/")[-1]) if p.as_posix().endswith(rel)][:1]
    logs = [p for p in logs if p.is_file()]
    if not logs:
        return {"mod": mod, "verdict": "no-log", "logs": [],
                "note": "No loader log found. Run the game once with the loader, or pass --log. "
                        "Garry's Mod writes garrysmod/console.log only when launched with -condebug."}
    # whole-identifier match: "Missing" must not hit "MissingMethodException" or "Other.Missing"
    m = r"(?<![\w.])" + re.escape(mod) + r"(?![\w])"
    hits, errs = [], []
    for p in logs:
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if re.search(ERR_RE.format(m=m), line, re.I):
                errs.append(line.strip()[:200])
            elif any(re.search(x.format(m=m), line, re.I) for x in LOAD_LINES):
                hits.append(line.strip()[:200])
    age = min(time.time() - p.stat().st_mtime for p in logs)
    verdict = "errored" if errs else "loaded" if hits else "not-seen"
    r = {"mod": mod, "verdict": verdict, "logs": [str(p) for p in logs],
         "load_lines": hits[:5], "error_lines": errs[:5], "log_age_hours": round(age / 3600, 1)}
    if age > 86400:
        r["note"] = "Log is over a day old: run the game again before trusting it."
    return r


def publish_prep(kind, folder, **kw):
    folder = Path(folder).resolve()
    if kind == "workshop":
        if not kw.get("changenote"):
            raise ValueError("--changenote is required for a Workshop item")
        q = lambda s: str(s).replace("\\", "/").replace('"', "'")  # noqa: E731
        vals = {"appid": kw["appid"], "publishedfileid": kw.get("item") or "0",
                "contentfolder": str(folder), "previewfile": kw.get("preview") or "",
                "visibility": kw.get("visibility") or "2", "title": kw.get("title") or folder.name,
                "description": kw.get("description") or "", "changenote": kw["changenote"]}
        body = "".join(f'\t"{k}"\t\t"{q(v)}"\n' for k, v in vals.items())
        out = folder.parent / f"{folder.name}.workshop.vdf"
        out.write_text('"workshopitem"\n{\n' + body + "}\n", encoding="utf-8")
        cmd = f'steamcmd +login <user> +workshop_build_item "{out.as_posix()}" +quit'
    elif kind == "thunderstore":
        ver = kw.get("version") or ""
        if not re.fullmatch(r"\d+\.\d+\.\d+", ver):
            raise ValueError("--version must be MAJOR.MINOR.PATCH")
        name = kw.get("title") or folder.name
        if not re.fullmatch(r"[A-Za-z0-9_]+", name):
            raise ValueError("Thunderstore name: letters, digits, underscore only")
        man = {"name": name, "version_number": ver, "website_url": kw.get("url") or "",
               "description": (kw.get("description") or "")[:250], "dependencies": kw.get("deps") or []}
        out = folder / "manifest.json"
        out.write_text(json.dumps(man, indent=2), encoding="utf-8")
        missing = [f for f in ("icon.png", "README.md") if not (folder / f).is_file()]
        cmd = "tcli build, then tcli publish (needs TCLI_AUTH_TOKEN)"
        if missing:
            return {"wrote": str(out), "missing": missing, "next": cmd,
                    "note": "Thunderstore also needs a 256x256 icon.png and README.md."}
    else:
        raise ValueError(f"unknown kind: {kind}")
    return {"wrote": str(out), "next": cmd,
            "note": "Prepared only. Upload needs the owner's login and explicit go-ahead."}


def _vmf_tree(text):
    """Parse VMF/KeyValues text into nested [(key, value-or-list)] lists."""
    # a // is a comment only outside quotes, so quoted text is matched first ("see https://...")
    rx = r'"((?:[^"\\]|\\.)*)"|(//[^\n]*)|([{}])|((?:(?!//)[^\s{}"])+)'
    toks = [(q, br, bare) for q, note, br, bare in re.findall(rx, text) if not note]
    stack, cur, key = [], [], None
    for q, br, bare in toks:
        if br == "{":
            node = []
            cur.append((key, node))
            stack.append(cur)
            cur, key = node, None
        elif br == "}":
            cur, key = stack.pop(), None
        else:
            tok = q if q or bare == "" else bare
            if key is None:
                key = tok
            else:
                cur.append((key, tok))
                key = None
    return cur


def _kv(node, k, default=None):
    return next((v for kk, v in node if kk == k and isinstance(v, str)), default)


def _brush(solid):
    """A VMF solid as outward half-spaces (n, d) with n.p <= d, plus its materials."""
    planes, mats = [], set()
    for k, side in solid:
        if k != "side":
            continue
        p = [tuple(map(float, t.split())) for t in re.findall(r"\(([^)]+)\)", _kv(side, "plane", ""))]
        if len(p) == 3:
            planes.append(p)
            mats.add((_kv(side, "material") or "").lower())
    if not planes:
        return None
    pts = [q for pl in planes for q in pl]
    c = [sum(q[i] for q in pts) / len(pts) for i in range(3)]
    out = []
    for a, b, cc in planes:
        u = [b[i] - a[i] for i in range(3)]
        v = [cc[i] - a[i] for i in range(3)]
        n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
        ln = sum(x * x for x in n) ** 0.5
        if ln == 0:
            continue
        n = [x / ln for x in n]
        d = sum(n[i] * a[i] for i in range(3))
        if sum(n[i] * c[i] for i in range(3)) > d:   # orient so the brush centre is inside
            n, d = [-x for x in n], -d
        out.append((n, d))
    xs, ys, zs = zip(*pts)
    return {"planes": out, "mats": mats, "box": (min(xs), min(ys), min(zs), max(xs), max(ys), max(zs))}


def _brush_top(b, x, y):
    lo, hi = -1e9, 1e9
    for n, d in b["planes"]:
        r = d - n[0] * x - n[1] * y
        if abs(n[2]) < 1e-6:
            if r < -1e-3:
                return None
        elif n[2] > 0:
            hi = min(hi, r / n[2])
        else:
            lo = max(lo, r / n[2])
    return hi if hi >= lo - 1e-3 and hi < 1e8 else None


def _angle_matrix(pitch, yaw, roll):
    """Source AngleMatrix: columns are the prop's forward (+x), left (+y) and up (+z) in world space."""
    import math
    sp, cp = math.sin(math.radians(pitch)), math.cos(math.radians(pitch))
    sy, cy = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
    sr, cr = math.sin(math.radians(roll)), math.cos(math.radians(roll))
    return [[cp * cy, sr * sp * cy - cr * sy, cr * sp * cy + sr * sy],
            [cp * sy, sr * sp * sy + cr * cy, cr * sp * sy - sr * cy],
            [-sp, sr * cp, cr * cp]]


def _vvd_vertices(path):
    import struct
    d = Path(path).read_bytes()
    if d[:4] != b"IDSV":
        raise ValueError(f"not a VVD file: {path}")
    start, tang = struct.unpack_from("<i", d, 56)[0], struct.unpack_from("<i", d, 60)[0]
    n = ((tang if tang > start else len(d)) - start) // 48
    return [struct.unpack_from("<3f", d, start + 48 * i + 16) for i in range(n)]


def _plane_fit(pts):
    """Least-squares z = a*x + b*y + c; returns (a, b, c) or None if degenerate."""
    n = len(pts)
    if n < 3:
        return None
    sx = sum(p[0] for p in pts) / n
    sy = sum(p[1] for p in pts) / n
    sz = sum(p[2] for p in pts) / n
    xx = sum((p[0] - sx) ** 2 for p in pts)
    yy = sum((p[1] - sy) ** 2 for p in pts)
    xy = sum((p[0] - sx) * (p[1] - sy) for p in pts)
    xz = sum((p[0] - sx) * (p[2] - sz) for p in pts)
    yz = sum((p[1] - sy) * (p[2] - sz) for p in pts)
    det = xx * yy - xy * xy
    if abs(det) < 1e-6:
        return None
    a = (xz * yy - yz * xy) / det
    b = (yz * xx - xz * xy) / det
    return a, b, sz - a * sx - b * sy


def _unit2(g):
    n = (g[0] ** 2 + g[1] ** 2) ** .5 or 1
    return f"{g[0] / n:+.2f} {g[1] / n:+.2f}"


def source_align(vmf, models, clip_re=r"clip", min_slope=0.05):
    """Check that each prop over a sloped clip brush slopes the same way in world space.
    Catches props placed with the wrong yaw (a mirrored escalator or ramp you ride through the air)."""
    tree = _vmf_tree(Path(vmf).read_text(encoding="utf-8", errors="replace"))
    brushes, props = [], []
    for k, node in tree:
        if not isinstance(node, list):
            continue
        if k == "world" or (k == "entity" and not (_kv(node, "classname") or "").startswith("prop_")):
            brushes += [b for kk, s in node if kk == "solid" and isinstance(s, list) for b in [_brush(s)] if b]
        elif k == "entity":
            props.append(node)
    clips = [b for b in brushes if any(re.search(clip_re, m, re.IGNORECASE) for m in b["mats"])]
    roots = [Path(m) for m in models]
    cache, results, missing = {}, [], set()
    for e in props:
        mdl = (_kv(e, "model") or "").replace("\\", "/")
        if not mdl.endswith(".mdl"):
            continue
        if mdl not in cache:
            rel = mdl[:-4] + ".vvd"
            hit = next((r / rel for r in roots if (r / rel).is_file()), None)
            cache[mdl] = _vvd_vertices(hit) if hit else None
        if cache[mdl] is None:
            missing.add(mdl)
            continue
        o = [float(x) for x in (_kv(e, "origin") or "0 0 0").split()]
        ang = [float(x) for x in (_kv(e, "angles") or "0 0 0").split()]
        m = _angle_matrix(*ang)
        world = [tuple(o[i] + sum(m[i][j] * v[j] for j in range(3)) for i in range(3)) for v in cache[mdl]]
        xs, ys, zs = zip(*world)
        pbox = (min(xs), min(ys), max(xs), max(ys))
        for b in clips:
            bx = b["box"]
            ox0, oy0, ox1, oy1 = max(pbox[0], bx[0]), max(pbox[1], bx[1]), min(pbox[2], bx[3]), min(pbox[3], bx[4])
            if ox1 - ox0 < 16 or oy1 - oy0 < 16 or not (bx[2] - 64 < max(zs) and min(zs) < bx[5] + 64):
                continue
            samp = [(ox0 + (ox1 - ox0) * (i + .5) / 8, oy0 + (oy1 - oy0) * (j + .5) / 8) for i in range(8) for j in range(8)]
            top = [(x, y, z) for x, y in samp for z in [_brush_top(b, x, y)] if z is not None]
            cf = _plane_fit(top)
            pf = _plane_fit([p for p in world if ox0 <= p[0] <= ox1 and oy0 <= p[1] <= oy1])
            if not cf or not pf or max(abs(cf[0]), abs(cf[1]), abs(pf[0]), abs(pf[1])) < min_slope:
                continue
            gc, gp = (cf[0], cf[1]), (pf[0], pf[1])
            lc, lp = (gc[0] ** 2 + gc[1] ** 2) ** .5, (gp[0] ** 2 + gp[1] ** 2) ** .5
            cos = (gc[0] * gp[0] + gc[1] * gp[1]) / (lc * lp) if lc and lp else 0.0
            verdict = ("aligned" if cos > 0.9 and 0.5 < lp / lc < 2 else "flipped" if cos < -0.9 else "misaligned")
            results.append({"model": mdl, "origin": _kv(e, "origin"), "angles": _kv(e, "angles") or "0 0 0",
                            "clip_box": [round(v) for v in bx], "verdict": verdict, "cos": round(cos, 3),
                            "prop_climbs_toward": _unit2(gp), "clip_climbs_toward": _unit2(gc),
                            "prop_slope": round(lp, 3), "clip_slope": round(lc, 3),
                            "model_axes_in_world": {ax: " ".join(f"{m[i][c]:+.0f}" for i in range(3))
                                                    for c, ax in enumerate(("+x", "+y", "+z"))}})
    bad = [r for r in results if r["verdict"] != "aligned"]
    out = {"vmf": str(vmf), "props_checked": len(results), "bad": len(bad), "pairs": results}
    if missing:
        out["no_vvd"] = sorted(missing)
    if bad:
        out["fix"] = ("A flipped prop needs yaw + 180; a misaligned one needs its yaw recomputed from "
                      "model_axes_in_world. Compiled models are not SMD space: studiomdl turns SMD +x to model +y.")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="mw.py", description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan", help="identify engine, runtime, anti-cheat and loaders")
    s.add_argument("install")
    s.add_argument("--json", action="store_true")
    b = sub.add_parser("backup", help="copy saves/game files with a hash manifest")
    b.add_argument("out")
    b.add_argument("paths", nargs="+")
    b.add_argument("--build", help="game build id (Steam buildid) to record")
    r = sub.add_parser("restore", help="restore a backup, or --verify only")
    r.add_argument("backup")
    r.add_argument("--verify", action="store_true")
    p = sub.add_parser("proof", help="did the loader log the mod?")
    p.add_argument("install")
    p.add_argument("--mod", required=True)
    p.add_argument("--log")
    q = sub.add_parser("publish-prep", help="write a Workshop VDF or Thunderstore manifest")
    q.add_argument("kind", choices=["workshop", "thunderstore"])
    q.add_argument("folder")
    for o in ("appid", "item", "preview", "visibility", "title", "description",
              "changenote", "version", "url"):
        q.add_argument("--" + o)
    q.add_argument("--dep", action="append", dest="deps")
    g = sub.add_parser("gmod-sprite-npc", help="Garry's Mod: build a DrGBase sprite-nextbot addon from frame folders")
    g.add_argument("spec", help="JSON: addon, title, category, fps, npcs[{class, name, frames, health, speed, damage, ...}]")
    g.add_argument("out", help="addon folder to write (garrysmod/addons/<name> to test locally)")
    g.add_argument("--clean", action="store_true", help="delete the addon folder first")
    c = sub.add_parser("culprit", help="which mod crashes the game, or which two together: one game start at a time")
    c.add_argument("state", help="file that keeps the search; the same one for every answer")
    c.add_argument("--mods", help="text file, one mod per line; `Mod <- Needed; Needed` when it needs others")
    c.add_argument("--from", dest="folder", help="mod folder instead of a list (BepInEx/plugins: needs are read from each manifest.json)")
    c.add_argument("--recent", action="append", default=[], metavar="MOD", help="mod added or updated since the game last ran (repeatable): asked about first")
    c.add_argument("--answer", choices=["ok", "crash", "other"], help="how the last start went")
    c.add_argument("--needs", action="append", default=[], metavar='"MOD <- NEEDED"', help="a need the list did not have, found in the log")
    c.add_argument("--undo", action="store_true", help="take the last answer back")
    al = sub.add_parser("source-align", help="Source maps: do props slope the same way as the clips under them?")
    al.add_argument("vmf")
    al.add_argument("--models", action="append", required=True,
                    help="folder holding models/... with compiled .vvd files (repeatable)")
    al.add_argument("--clip", default="clip", help="regex for the walkable proxy brush material")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "source-align":
            res = source_align(a.vmf, a.models, a.clip)
            return _out(res, 1 if res["bad"] else 0)
        if a.cmd == "gmod-sprite-npc":
            sys.path.insert(0, str(Path(__file__).parent))
            import gmod_sprite
            res = gmod_sprite.build(a.spec, a.out, a.clean)
            return _out(res, 0 if res["ok"] else 1)
        if a.cmd == "culprit":
            sys.path.insert(0, str(Path(__file__).parent))
            import culprit
            return _out(culprit.culprit(a.state, a.mods, a.folder, a.recent, a.answer, a.needs, a.undo), 0)
        if a.cmd == "backup":
            return _out(backup(a.out, a.paths, a.build), 0)
        if a.cmd == "restore":
            res = restore(a.backup, a.verify)
            return _out(res, 0 if res["backup_ok"] and (not a.verify or not res["live_differs"]) else 1)
        if a.cmd == "proof":
            res = proof(a.install, a.mod, a.log)
            return _out(res, 0 if res["verdict"] == "loaded" else 1)
        if a.cmd == "publish-prep":
            if a.kind == "workshop" and not a.appid:
                raise ValueError("--appid is required")
            kw = {k: v for k, v in vars(a).items() if k not in ("cmd", "kind", "folder")}
            return _out(publish_prep(a.kind, a.folder, **kw), 0)
    except (ValueError, OSError, KeyError) as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 3
    if not Path(a.install).is_dir():
        print(f"not a directory: {a.install}", file=sys.stderr)
        return 3
    r = scan(a.install)
    if a.json:
        print(json.dumps(r, indent=2))
    else:
        for k in ("engine", "runtime", "anticheat", "loaders_installed",
                  "recommended_loader", "loader_logs", "notes"):
            print(f"{k}: {r[k]}")
    return 2 if r["anticheat"] else 0


def _out(res, code):
    print(json.dumps(res, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())

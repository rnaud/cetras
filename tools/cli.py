"""CETRAS agent CLI. Stdout is exactly one JSON document except for --help."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import agent_cli
import art_bible
import arrivals
import campaign
import redraw
import campaign_rom
import encounters
import cartridge
import components
import contract
import console_check
import budget
import project_code
import resources_snes
import route_search
import mcp_server
import migrate
from pixels import PIXELS
import motion
import score
import sequence
import starters as genre_starters
from ai import MODEL, SLOTS, UI_SLOTS, brief, generate, pose_brief, stage_pose
from art import compile_art
from contract import (
    SCHEMA,
    CIRCUIT, SCENE, NATIVE, COMPONENTS,
    REPLAY,
    DETAILS,
    CUES,
    digest,
    merge,
    check_game,
)
from native import ROOT, OPEN, PV, LUNA, CACHE, build, copy_whole, inspect_rom, run
from play import replay, strict, inputs
from review import review, compare, encoder

REVIEW = Path(os.environ.get("DEV_REVIEW", CACHE / "review"))
CREATOR_KIT = (ROOT / "creator.json").is_file()
DEFAULT = ROOT / ("templates/circuit" if CREATOR_KIT else "games/liberation")


def read(path):
    return json.loads(sys.stdin.read() if str(path) == "-" else Path(path).read_text())


def save(path, value):
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as tmp:
        json.dump(value, tmp, indent=2)
        tmp.write("\n")
    os.replace(tmp.name, path)


def district_edit(base, overlay, changes):
    """Compose edits while retaining explicit deletions and inherited siblings."""
    if not isinstance(changes, dict):
        return changes
    if not isinstance(base, dict):
        base = {}
    if not isinstance(overlay, dict):
        # Reopening a removed object must not resurrect hidden base fields.
        overlay = {key: None for key in base}
    result = overlay.copy()
    for key, value in changes.items():
        result[key] = district_edit(base.get(key), overlay.get(key, {}), value)
    return result


def export_rom(rom, project, patch=None, campaign=False, pv=False):
    """Copy a built ROM to the repository's gitignored roms/ (AGENTS.md) as
    <project>[-<patch>][-campaign][-pv].sfc. Projects outside the repository,
    and the scratch projects tests make under .cache/, are not exported."""
    project = Path(project).resolve()
    root = ROOT.resolve()
    if root not in project.parents or (root / ".cache") in project.parents or project == root:
        return None
    name = project.name
    if patch and str(patch) != "-":
        name += "-" + Path(patch).stem
    name += ("-campaign" if campaign else "") + ("-pv" if pv else "")
    dest = root / "roms" / (name + ".sfc")
    dest.parent.mkdir(exist_ok=True)
    copy_whole(rom, dest)
    return dest


def arguments():
    p = agent_cli.Parser(prog="cetras", description=__doc__)
    cmds = p.add_subparsers(dest="command", required=True)
    if (ROOT / "tools/lab").is_dir():
        lab = cmds.add_parser("demos", help="offline native games for SNES modes 0 through 7")
        lab.add_argument("action", choices=("list", "build", "test", "timeout", "trials", "release", "reel", "art", "capture"))
        lab.add_argument("--scene", default="all", help="one scene ID, or all")
        lab.add_argument("--stage", type=Path, help="convert cached demo sources to a new offline pack")
        lab.add_argument("--art-pack", type=Path, help="compile an offline demo art pack")
        lab.add_argument("--generate", metavar="JOB",help="explicit paid image request for demos art")
        lab.add_argument("--direction", type=Path, help="versioned camera and lighting JSON")
        lab.add_argument("--out", type=Path, help="new release or capture directory, artwork cache or MP4 file")
        lab.add_argument("--reference", type=Path, help="matching earlier release for a split-screen reel")
        lab.add_argument("--package", type=Path, help="tested demo release to record")
    discover = cmds.add_parser("capabilities", help="discover commands, inputs and project features offline")
    discover.add_argument("--project", type=Path, help="inspect a project without loading its code or art")
    describe = discover.add_argument("--describe", help="include arguments for one command")
    cmds.add_parser("doctor", help="report local dependencies")
    s = cmds.add_parser("repair-sprites", help="test a traffic layer change against linked patrol replays")
    s.add_argument("cases", nargs="+", help="one or more controller recordings, or - for stdin")
    s.add_argument("--project", type=Path, required=True)
    s.add_argument("--patch", help="input campaign merge patch, or - for stdin")
    s.add_argument("--out", type=Path, help="new evidence directory, defaults to review storage")
    s = cmds.add_parser("redraw", help="stage reference sheets or request one Nano Banana 3 candidate")
    s.add_argument("--project", type=Path, default=DEFAULT)
    s.add_argument("--district")
    s.add_argument("--out", type=Path)
    mode = s.add_mutually_exclusive_group()
    mode.add_argument("--generate", metavar="JOB")
    mode.add_argument("--stage-actor", metavar="JOB", help="validate and stage a cached pose atlas offline")
    s = cmds.add_parser("tiled", help="edit grid levels (platformer, top-down, RPG) in the Tiled map editor")
    s.add_argument("action", choices=["export", "import"],
                   help="export: write one .tmj per room; import: write the maps back into game.json")
    s.add_argument("dir", type=Path, help="folder of Tiled files")
    s.add_argument("--project", type=Path, default=DEFAULT)
    s.add_argument("--force", action="store_true",
                   help="import even if game.json changed since the export")
    s = cmds.add_parser("editor", help="write the browser level editor for grid levels (platformer, top-down, RPG)")
    s.add_argument("--project", type=Path, default=DEFAULT)
    s.add_argument("--out", type=Path, required=True, help="folder for index.html and data.js")
    s = cmds.add_parser("watch", help="rebuild and replay on every change, one JSON line per cycle")
    s.add_argument("--project", type=Path, default=DEFAULT)
    s.add_argument("--replay", type=Path, help="replay to run each cycle (default: Start, then walk right)")
    s.add_argument("--frames", type=int, help="cut the replay to this many frames")
    s.add_argument("--capture", type=Path, help="PNG refreshed each cycle (default .cache/watch/NAME.png)")
    s.add_argument("--debug", action="store_true", help="build with CT_DEBUG (CPU meter)")
    s.add_argument("--emulator", help="command to restart with the ROM after each good build")
    s.add_argument("--interval", type=float, default=0.5, help="seconds between polls")
    s.add_argument("--once", action="store_true", help="run one cycle and exit")
    s.add_argument("--cycles", type=int, help="stop after this many cycles")
    s = cmds.add_parser("import-pixels",
                        help="convert an indexed PNG from any pixel editor to an exact .pixels.json sheet")
    s.add_argument("png", type=Path)
    s.add_argument("--out", type=Path, required=True, help="destination <key>.pixels.json")
    s.add_argument("--frame", metavar="WxH", help="cut a sheet into frames of this size, row by row")
    s.add_argument("--names", nargs="+", help="frame names in sheet order (default frame0, frame1 ...)")
    s.add_argument("--force", action="store_true", help="overwrite --out if it exists")
    s = cmds.add_parser("import-music",
                        help="convert a MIDI (type 0/1), MOD or XM file into a CETRAS score patch")
    s.add_argument("file", type=Path)
    s.add_argument("--out", type=Path, required=True, help="destination score patch (.json)")
    s.add_argument("--project", type=Path,
                   help="merge into this project's score (with --cue, replace only that cue)")
    s.add_argument("--cue", help="cue to replace: street, room, drive, boss, clear or 1..5")
    s.add_argument("--channels", metavar="REED,BASS,BRUSH",
                   help="source channels per lane, 1-based; join with + to merge, - for none")
    s.add_argument("--tempo-scale", type=float, default=1.0,
                   help="multiply the source tempo (2 plays twice as fast)")
    s.add_argument("--beats", type=int, choices=[3, 4], help="eighth pairs per bar (default from the file)")
    s.add_argument("--transpose", type=int, default=0, help="semitones added before folding into 36..88")
    s.add_argument("--rows-per-eighth", type=int, default=2,
                   help="tracker rows in one eighth note (default 2: 4 rows per beat)")
    schemas = ["game", "replay", "details", "circuit", "scene", "native", "components", "pixels", "campaign"]
    if (ROOT / "tools/lab").is_dir():
        schemas.append("direction")
    s = cmds.add_parser("schema", help="emit JSON Schema")
    s.add_argument(
        "kind", choices=schemas,
        nargs="?", default="scene" if CREATOR_KIT else "game",
    )
    s.add_argument("--kit", choices=list(contract.KIT_UNUSED),
                   help="with scene: the schema a game built by this genre kit must meet")
    s = cmds.add_parser("components", help="propose reusable scene definitions and a merge patch")
    s.add_argument("--project", type=Path, required=True)
    s.add_argument("--patch", help="proposed scene changes or -")
    s.add_argument("--library", help="import definitions from a library file or -")
    s.add_argument("--expect-library", help="require this SHA-256 for the imported definitions")
    s.add_argument("--export", type=Path, help="write the resulting library to a new file")
    s = cmds.add_parser("extend", help="append a district replay before a campaign restart")
    s.add_argument("previous", type=Path)
    s.add_argument("next_case", type=Path)
    s = cmds.add_parser("campaign", help="measure an ordered campaign against one cartridge")
    s.add_argument("--project", type=Path, default=DEFAULT)
    s.add_argument("--layout", action="store_true", help="include proposed banks and aliases")
    s.add_argument("--patch", help="merge patch for campaign.json, or - for stdin")
    s = cmds.add_parser(
        "new", help="create a project from a starter template"
    )
    s.add_argument("directory", type=Path)
    s.add_argument("--title", required=True)
    starters = ["scene", "native", "circuit", *genre_starters.GENRES]
    if not CREATOR_KIT:
        starters.insert(0, "street")
    s.add_argument("--template", choices=starters, default=starters[0])
    s = cmds.add_parser("coverage", help="compare campaign placements with reference mission scripts")
    s.add_argument("--project", type=Path, default=DEFAULT)
    s.add_argument("--require-routes", action="store_true",
                   help="fail if any source route rescue is missing or on the street")
    origin = s.add_mutually_exclusive_group()
    origin.add_argument("--patch", help="campaign merge patch or - for stdin")
    origin.add_argument("--manifest", help="use packaged campaign inputs instead of working files")
    s = cmds.add_parser("inspect", help="check a standalone .sfc header and checksum")
    s.add_argument("rom", type=Path)
    s.add_argument("--campaign", action="store_true", help="compare district assets using sibling .sym")
    s.add_argument("--review", type=Path, help="also inspect a campaign preview report")
    s.add_argument("--project", type=Path, default=DEFAULT)
    for name, help_text in (
        ("audit", "verify a packaged ROM and its recorded evidence offline"),
        ("console", "prepare or validate a physical NTSC SNES test record"),
        ("retest", "replay a packaged ROM in Luna without rebuilding"),
        ("saves", "reboot a packaged campaign at every byte of its recorded checkpoints"),
    ):
        s = cmds.add_parser(name, help=help_text)
        s.add_argument("directory", type=Path)
        s.add_argument("--expect", help="pin the ROM SHA-256")
        s.add_argument("--expect-manifest", help="pin the full manifest SHA-256")
        if name == "audit":
            s.add_argument("--project", type=Path, help="compare compiled art with linked bytes")
            s.add_argument("--game", help="legacy game.json file or - with --project")
        if name == "retest":
            s.add_argument("--rebuild-from", type=Path, help="also rebuild with project art")
            s.add_argument("--case", help="run one supplemental replay file or - instead of the archived suite")
        if name == "console":
            s.add_argument("--record", help="operator observations as JSON file, or - for stdin")
        if name == "saves":
            s.add_argument("--case", required=True, help="story replay file or - for stdin")
            s.add_argument("--all-districts", action="store_true", help="require a clear in every district")
        if name in ("audit", "console"):
            s.add_argument("--copy", type=Path, help="verify a separate cartridge file")
    s = cmds.add_parser(
        "art-bible",
        help="manage persistent art bible and offline SNES 4bpp asset acceptance",
    )
    s.add_argument("--project", type=Path, default=DEFAULT)
    ab_mode = s.add_mutually_exclusive_group(required=True)
    ab_mode.add_argument("--init", action="store_true", help="initialize art-bible.json from project art")
    ab_mode.add_argument("--accept", metavar="ASSET", help="validate and accept one art asset offline, or all")
    ab_mode.add_argument("--verify", action="store_true", help="verify all accepted assets against art-bible.json")
    s.add_argument("--style", default="16-bit SNES pixel art, crisp silhouettes, high-contrast 4bpp palettes")
    s.add_argument("--reference", type=Path, help="optional reference sheet to record SHA-256 provenance")
    s = cmds.add_parser(
        "migrate",
        help="check or apply versioned project schema migrations",
    )
    s.add_argument("--project", type=Path, default=DEFAULT)
    s.add_argument("--apply", action="store_true", help="write migrated game.json in place")
    s.add_argument("--expect", help="expected project revision guard for --apply")
    s = cmds.add_parser(
        "mcp",
        help="run optional stdio JSON-RPC 2.0 MCP adapter over the CETRAS CLI",
    )
    s = cmds.add_parser(
        "compare", help="compare two preview or diagnostic reports on the same replay"
    )
    s.add_argument("--before", type=Path, required=True)
    s.add_argument("--after", type=Path, required=True)
    for command, description in (
        ("preview", "export gameplay video, PNG stills and a diagnostic report"),
        (
            "diagnose",
            "collect sprite, timing, input, memory and strict hardware diagnostics",
        ),
        ("show", "read current project and revision"),
        ("score", "inspect the offline score and native pitch schedule"),
        ("validate", "check a project and compile its assets in memory"),
        ("apply", "save a validated patch with a revision guard"),
        ("build", "compile native LoROM and symbols"),
        ("release", "verify twice-built ROM and export a local release directory"),
        ("test", "build and run all project replays and hardware checks"),
        ("simulate", "synthesize and verify a winning controller route for a scene project"),
        ("replay", "build, run scripted inputs and inspect the result"),
        ("bench", "compare both SDKs with the same replays"),
        ("gestures", "check both sides of an argument against a saved preview"),
        ("framing", "measure visible hero proportions without exporting images"),
        ("animation", "inspect native character poses and bootstrap a manifest"),
        ("art", "prepare an image generation request (offline by default), or quantize kit PNGs into exact .pixels.json sheets"),
    ):
        s = cmds.add_parser(command, help=description)
        s.add_argument(
            "--project",
            type=Path,
            default=DEFAULT,
            help="directory containing game.json",
        )
        s.add_argument(
            "--district", help="use districts/ID/patch.json and its own replay suite"
        )
        s.add_argument("--stage", help="compose one campaign stage and its replay suite")
        if command in ("validate", "build", "bench", "test", "replay", "preview", "diagnose", "release"):
            s.add_argument("--campaign", action="store_true",
                           help="use one cartridge for the ordered stages")
        if command == "release":
            s.add_argument(
                "directory", type=Path, help="new directory for ROM, license and report"
            )
        if command != "show":
            s.add_argument(
                "--patch",
                required=command == "apply",
                help="JSON merge patch file, or - for stdin",
            )
        if command == "apply":
            s.add_argument(
                "--expect", required=True, help="effective project revision from show"
            )
        if command == "validate":
            s.add_argument("--full", action="store_true",
                           help="for kit projects, also print the generic scene-runtime report")
        if command == "simulate":
            s.add_argument("--out", type=Path, help="optional path to write the synthesized replay JSON")
        if command in ("build", "replay", "test", "preview", "diagnose"):
            s.add_argument("--sdk", choices=["open", "pv"], default="open")
        if command in ("build", "replay", "test"):
            s.add_argument("--debug", action="store_true",
                           help="compile with CT_DEBUG: CPU meter and kit debug overlays")
        if command in ("replay", "preview", "diagnose"):
            s.add_argument("case", help="replay JSON file, or - for stdin")
        if command == "preview":
            s.add_argument(
                "--stills",
                nargs="+",
                type=int,
                default=[],
                help="one-based PPU frames to retain",
            )
        if command == "replay":
            s.add_argument("--check-vram", action="append", default=[], metavar="OWNER=ASSET",
                           help="compare a declared native VRAM slice at the final game probe")
            s.add_argument("--require-sprite-budget", action="store_true",
                           help="fail on any 8/32 OBJ line above 32 objects or 34 tiles")
            s.add_argument("--require-actor", action="append", default=[], metavar="DISTRICT:ID",
                           help="check each named foot actor in OAM, repeat or use all")
            s.add_argument(
                "--trace", action="store_true", help="include state by emulated frame"
            )
            s.add_argument(
                "--capture",
                action="store_true",
                help="save last frame to review storage",
            )
        if command == "score":
            s.add_argument("--cue", choices=CUES, help="expand the selected cue into events")
        if command == "gestures":
            s.add_argument("report", type=Path, help="preview report next to selected PNGs")
        if command == "framing":
            s.add_argument(
                "--min-upright",
                type=int,
                help="require this many visible rows in every idle and run pose",
            )
        if command == "animation":
            s.add_argument("--player", choices=("p1", "p2"), required=True)
            s.add_argument(
                "--indices",
                action="store_true",
                help="return the indexed rows for every pose",
            )
            s.add_argument(
                "--details",
                help="stage a named indexed detail file from the art directory",
            )
        if command == "art":
            s.add_argument("slot", choices=[*SLOTS, *UI_SLOTS, "scenery", "pose", "quantize"],
                           help="quantize: write each kit PNG input's indexed result as <name>.pixels.json")
            s.add_argument("--key", help="quantize: only this art key (e.g. platformer_sprites)")
            s.add_argument("--force", action="store_true", help="quantize: replace an existing .pixels.json")
            s.add_argument("--player", choices=("p1", "p2"))
            s.add_argument("--clip", choices=list(motion.CLIPS))
            s.add_argument(
                "--index", type=int, help="one pose within a clip, zero-based"
            )
            s.add_argument(
                "--import-png", type=Path, help="stage an existing pose sheet offline"
            )
            s.add_argument(
                "--section", type=int, help="zero-based page index for scenery"
            )
            s.add_argument(
                "--prop", type=int, help="zero-based scenery index on that page"
            )
            s.add_argument("--direction", help="required except for quantize")
            s.add_argument("--model", default=MODEL)
            s.add_argument(
                "--generate",
                action="store_true",
                help="send one potentially paid Gemini request if uncached",
            )
    describe.choices = list(cmds.choices)
    args = p.parse_args()
    if args.command == "capabilities":
        args.commands = cmds
    return args


def verify(product, scenarios, pv):
    rom = Path(product["rom"])
    run([LUNA, "cart-check", rom])

    def check_case(item):
        name, case = item
        result = replay(rom, case, campaign=product.get("campaign"))
        check = strict(rom, case)
        result["input_sha256"] = digest(case)
        result["strict"] = check["ok"]
        if not check["ok"]:
            result["failures"].extend(check["faults"] or ["strict check failed"])
        silent = product.get("native", {}).get("audio") == "silent"
        if not pv and not silent and result["last"]["ticks"] >= 16 and not result["peak_pcm"]:
            result["failures"].append("no audio")
        return name, result

    reports = dict(map(check_case, scenarios.items()))
    product["scenarios"] = reports
    product["ok"] = not any(r["failures"] for r in reports.values())
    return product


def main(a):
    cmd = a.command
    if cmd == "capabilities":
        return agent_cli.discover(a, CREATOR_KIT)
    if cmd == "repair-sprites":
        from sprite_repair import repair
        if [a.patch, *a.cases].count("-") > 1:
            raise ValueError("only one input can use stdin")
        changes = read(a.patch) if a.patch is not None else {}
        cases = [read(path) for path in a.cases]
        if a.out is None:
            REVIEW.mkdir(parents=True, exist_ok=True)
            folder = Path(tempfile.mkdtemp(prefix="sprite-repair-", dir=REVIEW))
        else:
            folder = a.out
            folder.mkdir(parents=True, exist_ok=False)
        return repair(a.project, changes, cases, folder)
    if cmd == "demos":
        import lab
        if a.stage and (a.action != "art" or a.generate is not None or not a.out):
            raise ValueError("--stage requires demos art --out CACHE without --generate")
        if a.art_pack:
            if (a.scene not in ("swell","orbit","scope","vector") or a.action in ("art","reel","list")
                    or (a.scene in ("scope","orbit")) != bool(a.direction)):
                raise ValueError("--art-pack requires swell or vector alone, or orbit or scope with --direction")
        if a.action == "art":
            if a.scene not in ("swell","orbit","scope","vector") or a.reference or a.direction or a.package:
                raise ValueError("demos art requires --scene swell, orbit, scope or vector")
            if a.stage:
                if a.scene=="vector":
                    from lab.vector import stage
                elif a.scene=="scope":
                    from lab.terminal import stage
                elif a.scene=="orbit":
                    from lab.reef import stage
                else:
                    from lab.harbor import stage
                return stage(a.out,a.stage)
            from lab.paint import prepare
            return prepare(a.out,a.generate,a.scene)
        if a.generate is not None:
            raise ValueError("--generate requires demos art")
        plan = None
        if a.direction:
            plan = json.loads(a.direction.read_text())
            lab.direction.validate(plan)
        if a.action == "capture":
            if not a.package or not a.out or a.reference or a.direction or a.art_pack:
                raise ValueError("demos capture needs --package DIR and --out NEW_DIRECTORY")
            from lab.capture import capture
            return capture(a.package,a.scene,a.out)
        if a.action == "reel":
            if plan:
                raise ValueError("reel reads the direction embedded in the release")
            from lab.reel import record
            if not a.package or not a.out or a.scene != "all":
                raise ValueError("demos reel needs --package DIR --out NEW.mp4 and records all scenes")
            return record(a.package, a.out, a.reference)
        if a.reference:
            raise ValueError("--reference requires demos reel")
        if a.package:
            raise ValueError("--package requires demos capture or reel")
        if a.action == "release":
            if not a.out:
                raise ValueError("demos release requires --out")
            return lab.release(a.out, a.scene, plan, a.art_pack)
        if a.out:
            raise ValueError("--out requires demos release")
        return lab.main(a.action, a.scene, plan, a.art_pack)
    if cmd in ("audit", "retest", "console", "saves"):
        summary, rom, archive, report = cartridge.audit(
            a.directory, getattr(a, "copy", None), a.expect, a.expect_manifest
        )
        if cmd == "audit":
            if a.game and (not a.project or archive):
                raise ValueError("--game requires --project and a legacy release")
            if a.project:
                if summary["package_version"] == 2:
                    cartridge.campaign_assets(archive, report, rom, a.project)
                else:
                    game = archive["game"] if archive else read(a.game or a.project / "game.json")
                    cartridge.match_art(a.project, game, report, rom)
                summary["matched_art"] = True
            return summary
        if cmd == "console":
            record = None
            if a.record is not None:
                record = cartridge.mapping(read(a.record), "record")
            return dict(package=summary, **console_check.review(report, record))
        if not archive:
            raise ValueError("legacy release has no archived inputs or telemetry probes")
        if cmd == "saves":
            import savecheck
            return savecheck.verify(rom, archive, report, read(a.case), a.all_districts)
        if a.rebuild_from:
            if summary["package_version"] == 2:
                restored = cartridge.campaign_assets(archive, report, rom, a.rebuild_from)
                rebuilt = build(*restored.stages[0], bundle=restored)
            else:
                game = archive["game"]
                blobs = cartridge.match_art(a.rebuild_from, game, report, rom)
                rebuilt = build(game, blobs, src=project_code.sources(a.rebuild_from, game))
            if rebuilt["sha256"] != report["sha256"] or rebuilt["rom_assets"] != report["rom_assets"]:
                raise ValueError("rebuilt ROM or linked assets differ from package")
            summary["rebuilt_sha256"] = rebuilt["sha256"]
        product = {"rom": str(rom)}
        if "native" in report:
            product["native"] = report["native"]
        if "campaign" in report:
            product["campaign"] = report["campaign"]
        if a.case is not None:
            case = read(a.case)
            inputs(case)
            fresh = verify(product, {"supplemental": case}, False)
            return dict(**summary, ok=fresh["ok"], emulator=run([LUNA, "--version"]).strip(),
                        supplemental=fresh["scenarios"]["supplemental"])
        fresh = verify(product, archive["replays"], False)
        drift = cartridge.differences(report["scenarios"], fresh["scenarios"])
        return dict(**summary, ok=fresh["ok"] and not drift,
                    emulator=run([LUNA, "--version"]).strip(), rerun=fresh, differences=drift)
    if cmd == "tiled":
        import tiled
        game = read(a.project / "game.json")
        if a.action == "export":
            genre, names = tiled.export_project(game, a.dir, digest(game))
            return dict(ok=True, genre=genre, maps=[str(a.dir / f"{n}.tmj") for n in names],
                        tileset=str(a.dir / "tiles.tsj"))
        genre, names = tiled.import_project(game, a.dir, None if a.force else digest(game))
        check_game(game)
        save(a.project / "game.json", game)
        return dict(ok=True, genre=genre, rooms=names, project=str(a.project / "game.json"),
                    revision=digest(game))
    if cmd == "editor":
        import editor
        game = read(a.project / "game.json")
        genre = editor.export(game, a.out, digest(game))
        return dict(ok=True, genre=genre, page=str(a.out / "index.html"), data=str(a.out / "data.js"),
                    revision=digest(game))
    if cmd == "watch":
        import watch
        summary = watch.watch(a.project, a.replay, a.frames, a.capture, a.debug, a.emulator,
                              a.interval, 1 if a.once else a.cycles)
        return dict(ok=summary["last_ok"], **summary)
    if cmd == "import-pixels":
        import pixels
        if not a.out.name.endswith(".pixels.json"):
            raise ValueError("--out must end in .pixels.json")
        if a.out.exists() and not a.force:
            raise ValueError(f"{a.out}: already exists (add --force to overwrite)")
        size = [int(v) for v in a.frame.lower().split("x")] if a.frame else [None, None]
        spec = pixels.from_png(a.png, *size, names=a.names)
        a.out.write_text(json.dumps(spec, indent=1) + "\n")
        return dict(ok=True, out=str(a.out), frames=[f["name"] for f in spec["frames"]],
                    colours=sum(c != "000000" for c in spec["palette"]))
    if cmd == "import-music":
        import music_import
        if a.out.exists():
            raise ValueError(f"{a.out}: already exists")
        game = read(a.project / "game.json") if a.project else None
        patch, final, report = music_import.run(
            a.file, game, a.cue, a.channels, a.tempo_scale, a.beats, a.transpose, a.rows_per_eighth)
        if game is not None:
            check_game(merge(game, patch))
        save(a.out, patch)
        return dict(ok=True, out=str(a.out), report=report,
                    score=score.describe(final))
    if cmd == "art" and a.slot == "quantize":
        import art_quantize
        return art_quantize.quantize(a.project, a.key, a.force)
    if cmd == "art" and (a.key is not None or a.force):
        raise ValueError("--key and --force belong to art quantize")
    if cmd == "art" and a.direction is None:
        raise ValueError("art requires --direction")
    if cmd == "redraw":
        game = read(a.project / "game.json")
        if a.district:
            game = merge(game, campaign.district(a.project, a.district)[0])
        check_game(game)
        recipes = a.project / "redraw.json"
        if a.district and (a.project / "districts" / a.district / "redraw.json").is_file():
            recipes = a.project / "districts" / a.district / "redraw.json"
        return redraw.run(a.project, game, a.out, a.generate, recipes, a.stage_actor)
    if cmd == "extend":
        return sequence.extend(read(a.previous), read(a.next_case))
    if cmd == "migrate":
        return migrate.run_migration(a.project, apply=a.apply, expect=a.expect)
    if cmd == "mcp":
        mcp_server.serve()
        return None
    if cmd == "art-bible":
        if a.init:
            return art_bible.init_bible(a.project, style=a.style)
        if a.accept:
            return art_bible.accept_asset(a.project, a.accept, reference=a.reference)
        return art_bible.verify_bible(a.project)
    if cmd == "compare":
        return compare(a.before, a.after, REVIEW)
    if cmd == "components":
        if a.library == a.patch == "-":
            raise ValueError("only one input can use stdin")
        changes = read(a.patch) if a.patch is not None else {}
        incoming = read(a.library) if a.library is not None else None
        if a.library is not None and not isinstance(incoming, dict):
            raise ValueError("expected a component library object")
        result = components.propose(read(a.project / "game.json"), changes, incoming, a.expect_library)
        if a.export is not None:
            with a.export.open("x") as out:
                json.dump(result["patch"]["scene"]["components"], out, indent=2)
                out.write("\n")
        return result
    if cmd == "schema":
        if a.kit:
            if a.kind != "scene":
                raise ValueError("--kit applies to the scene schema")
            return {"schema": contract.kit_schema(a.kit)}
        if a.kind == "direction":
            from lab import direction
            return {"schema": direction.SCHEMA}
        return {
            "schema": {
                "game": SCHEMA, "replay": REPLAY, "details": DETAILS, "circuit": CIRCUIT,
                "scene": SCENE, "native": NATIVE, "components": COMPONENTS,
                "pixels": PIXELS, "campaign": campaign.SCHEMA,
            }[a.kind]
        }
    if cmd == "inspect":
        if a.campaign:
            current = campaign_rom.Bundle(a.project, campaign.config(a.project))
            result = cartridge.inspect_campaign(a.rom, current)
            if a.review:
                result["review"] = cartridge.inspect_review(read(a.review), current, result["sha256"])
            return result
        if a.review:
            raise ValueError("--review requires --campaign")
        return inspect_rom(a.rom)
    if cmd == "coverage":
        if a.manifest:
            archive = read(a.manifest)
            if not isinstance(archive, dict):
                raise ValueError("expected a campaign manifest object")
            coverage = encounters.archived(a.project, archive)
        else:
            changes = read(a.patch) if a.patch is not None else {}
            if not isinstance(changes, dict):
                raise ValueError("campaign patch must be an object")
            coverage = encounters.report(a.project, campaign.config(a.project, changes))
        if a.require_routes:
            routes = coverage["rescue_routes"]
            coverage["ok"] = bool(routes["required"]) and not routes["missing"]
        return coverage
    if cmd == "release":
        if a.patch is not None and not a.campaign:
            raise ValueError("release --patch requires --campaign")
        source = cartridge.source_id()
    bundle = None
    if cmd == "campaign" or getattr(a, "campaign", False):
        if getattr(a, "stage", None) is not None or getattr(a, "district", None) is not None:
            raise ValueError("choose a campaign or a single stage")
        patch = getattr(a, "patch", None)
        if patch == "-" and getattr(a, "case", None) == "-":
            raise ValueError("only one input can use stdin")
        changes = read(patch) if patch is not None else {}
        if not isinstance(changes, dict):
            raise ValueError("campaign patch must be an object")
        spec = campaign.config(a.project, changes)
        if cmd == "campaign":
            return campaign.plan(a.project, spec, a.layout)
        bundle = campaign_rom.Bundle(a.project, spec)
    if cmd == "doctor":
        import numpy
        import PIL
        tools = {
            "open": OPEN / "bin/cc65816",
            "pv": PV / "devkitsnes/bin/816-tcc",
            "luna": LUNA,
        }
        found = {k: str(v) if os.access(v, os.X_OK) else None for k, v in tools.items()}
        return dict(
            ok=bool(found["open"] and found["luna"] and shutil.which("make")),
            tools=found,
            ffmpeg=encoder(),
            make=shutil.which("make"),
            cache=str(CACHE),
            creator_kit=CREATOR_KIT,
            python=dict(version=sys.version.split()[0], isolated=bool(sys.flags.isolated),
                        numpy=numpy.__version__, pillow=PIL.__version__,
                        numpy_path=numpy.__file__, pillow_path=PIL.__file__),
        )
    if cmd == "new":
        if a.template in genre_starters.GENRES:
            game, replays = genre_starters.build_preset(ROOT, a.template, a.title)
            check_game(game)
            a.directory.mkdir(parents=True, exist_ok=False)
            shutil.copytree(ROOT / "templates/circuit/art", a.directory / "art")
            if a.template == "shmup":
                shutil.copyfile(ROOT / "templates/scene/art/shmup_starter.json", a.directory / "art/shmup_starter.json")
            elif a.template == "rungun":
                shutil.copyfile(ROOT / "templates/scene/art/rungun_starter.json", a.directory / "art/rungun_starter.json")
            named = json.dumps(game)
            for sheet in sorted((a.directory / "art").iterdir()):
                stem = sheet.name.split(".")[0]
                if f'"{stem}"' not in named:
                    sheet.unlink()  # starter art this game never names
            (a.directory / "ART.md").write_text(genre_starters.art_notes(a.template, game))
            (a.directory / "replays").mkdir()
            for rname, rdata in replays.items():
                save(a.directory / "replays" / rname, rdata)
            save(a.directory / "game.json", game)
            return dict(project=str(a.directory), revision=digest(game), template=a.template)
        source = DEFAULT if a.template == "street" else ROOT / "templates" / a.template
        game = read(source / "game.json")
        game["title"] = a.title
        check_game(game)
        a.directory.mkdir(parents=True, exist_ok=False)
        assets = ROOT / "templates/circuit" if a.template == "scene" else source
        shutil.copytree(assets / "art", a.directory / "art")
        if (source / "src").is_dir():
            shutil.copytree(source / "src", a.directory / "src")
        shutil.copyfile(source / "ART.md", a.directory / "ART.md")
        shutil.copytree(source / "replays", a.directory / "replays")
        if (source / "redraw.json").is_file():
            shutil.copyfile(source / "redraw.json", a.directory / "redraw.json")
        save(a.directory / "game.json", game)
        return dict(project=str(a.directory), revision=digest(game))
    path = a.project / "game.json"
    if bundle:
        game, blobs = bundle.stages[0]
    else:
        base = game = read(path)
    suite = a.project
    district = {}
    if a.stage is not None:
        if a.district is not None:
            raise ValueError("choose either --stage or --district")
        if cmd == "apply":
            raise ValueError("--stage combines several files, apply to the base or district")
        game, suite, district = campaign.resolve(a.project, base, campaign.config(a.project), a.stage)
    elif a.district is not None:
        overlay, suite = campaign.district(a.project, a.district)
        path = suite / "patch.json"
        game = merge(base, overlay)
        district = dict(district_id=a.district, base_revision=digest(base))
    before = digest(game)
    if cmd == "show":
        src = project_code.sources(a.project, game) if not bundle else {}
        extra = dict(sources=project_code.hashes(src)) if src else {}
        return dict(game=game, revision=before, **extra, **district)
    if cmd == "apply" and a.expect != before:
        raise ValueError("stale revision, read show and rebase the patch")
    if not bundle and getattr(a, "patch", None) is not None:
        if a.patch == "-" and getattr(a, "case", None) == "-":
            raise ValueError("only one input can use stdin")
        changes = read(a.patch)
        game = merge(game, changes)
    check_game(game)
    if cmd == "score":
        if "score" not in game:
            raise ValueError("$.score: no arrangement, supply one with --patch")
        return dict(revision=digest(game), score=score.describe(game["score"], a.cue))
    if cmd == "framing":
        return motion.framing(game, a.project / "art", a.min_upright)
    if cmd == "animation":
        return motion.describe(
            game, a.project / "art", a.player, REVIEW, a.details, a.indices
        )
    if cmd == "art":
        if a.model != MODEL:
            raise ValueError(f"art requires {MODEL}")
        if a.slot == "pose":
            if (
                a.section is not None
                or a.prop is not None
                or (a.generate and a.import_png)
            ):
                raise ValueError(
                    "pose takes either --import-png or --generate and no scenery options"
                )
            root = a.project / "art"
            spec = pose_brief(
                game, root, a.player, a.clip, a.index, a.direction, a.model
            )
            if a.import_png or a.generate:
                return stage_pose(spec, root, game, a.import_png)
            return dict(request=spec, sent=False)
        if any(i is not None for i in (a.player, a.clip, a.index, a.import_png)):
            raise ValueError("player, clip, index and import-png require art pose")
        spec = brief(
            game, a.slot, a.direction, a.model, a.project / "art", a.section, a.prop
        )
        return (
            generate(spec, a.project / "art", game)
            if a.generate
            else dict(request=spec, sent=False)
        )
    if bundle:
        entries = budget.districts(bundle)
        result = dict(campaign=bundle.report, districts=entries,
                      revision=bundle.report["plan_sha256"],
                      vram_bytes=max(d["vram_bytes"] for d in entries))
    else:
        blobs = compile_art(game, a.project / "art")
        try:
            result = budget.describe(game, blobs, district)
        except resources_snes.Overlap as conflict:
            if cmd == "validate" and not district:
                patch = changes if a.patch is not None else {}
                agent_cli.suggest(conflict, base, game, blobs, patch, a.project)
            raise
        src = project_code.sources(a.project, game)
        if src:
            result["sources"] = project_code.hashes(src)
    if cmd == "gestures":
        return encounters.gestures(game, blobs, a.report)
    if cmd == "validate":
        if not bundle and contract.kit_of(game):
            result["kit"] = agent_cli.kit_report(game, a.project / "art")
            if not getattr(a, "full", False):
                # The generic scene runtime's entity, world and animation
                # reports describe code a kit ROM does not run.
                hidden = [k for k in ("scene", "world", "animation") if result.pop(k, None) is not None]
                if hidden:
                    result["omitted"] = dict(keys=hidden, why="scene-runtime reports a kit does not use; add --full to print them")
        return result
    if cmd == "apply":
        import fcntl

        lock = os.open(a.project, os.O_RDONLY)
        try:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if district:
                stale = (
                    digest(read(a.project / "game.json")) != district["base_revision"]
                    or digest(read(path)) != digest(overlay)
                )
                updated = district_edit(base, overlay, changes)
                if merge(base, updated) != game:
                    raise ValueError("edit does not round-trip through the district patch")
            else:
                stale = digest(read(path)) != before
                updated = game
            if stale:
                raise ValueError("concurrent edit, retry against latest revision")
            save(path, updated)
        finally:
            os.close(lock)
        return result
    def _sync_desktop(rom_path):
        try:
            desk = Path.home() / "Desktop" / "CETRAS-ROMs"
            if not desk.is_dir() or not rom_path:
                return
            rel = a.project.resolve().relative_to((ROOT / "games").resolve())
            slug = rel.parts[0]
            if slug == "liberation":
                pstem = Path(getattr(a, "patch", "") or "").stem
                fname = {
                    "paris-timing": "Liberation-0.20.sfc",
                    "paris-crew": "Liberation-0.19-Crew.sfc",
                    "paris-tour": "Liberation-0.15.sfc",
                }.get(pstem, "Liberation.sfc")
            else:
                fname = {
                    "sunken-crown": "Sunken-Crown.sfc",
                    "iron-front": "Iron-Front.sfc",
                    "nightmail": "Nightmail.sfc",
                }.get(slug, f"{slug}.sfc")
            shutil.copyfile(rom_path, desk / fname)
        except Exception:
            pass

    debug = getattr(a, "debug", False)

    def compile_rom(use_pv):
        if not bundle:
            output = build(game, blobs, use_pv, src=src, debug=debug)
        else:
            output = build(game, blobs, use_pv, bundle, debug=debug)
            output["campaign"] = dict(bundle.report, linked=True)
        if not use_pv and not debug and output.get("rom"):
            _sync_desktop(output["rom"])
        if not debug and output.get("rom"):
            exported = export_rom(output["rom"], a.project, getattr(a, "patch", None),
                                  bundle is not None, use_pv)
            if exported:
                output["exported"] = str(exported)
        return output

    pv = getattr(a, "sdk", None) == "pv"
    if cmd in ("test", "bench", "release"):
        scenarios = bundle.source["replays"] if bundle else campaign.recordings(suite)
        if not scenarios:
            raise ValueError("no replays/*.json")
        if cmd == "bench":
            open_only = "trafficflash" in blobs or (not bundle and src)
            results = {
                sdk: verify(compile_rom(sdk == "pv"), scenarios, sdk == "pv")
                for sdk in (("open",) if open_only else ("open", "pv"))
            }
            return dict(ok=all(r["ok"] for r in results.values()), backends=results)
        verified = verify(compile_rom(pv), scenarios, pv)
        if cmd == "test" and result.get("warnings"):
            verified["warnings"] = result["warnings"]
        if cmd != "release" or not verified["ok"]:
            return verified
        if not bundle and src != project_code.sources(a.project, game):
            raise ValueError("project sources changed during release")
        second = compile_rom(False)
        if second["rom_assets"] != verified["rom_assets"]:
            raise ValueError("repeated build changed asset layout")
        if second["sha256"] != verified["sha256"]:
            raise ValueError("repeated build produced different bytes")
        dest = a.directory
        if dest.exists():
            raise ValueError("release directory must be new")
        dest.parent.mkdir(parents=True, exist_ok=True)
        filename = game["title"].replace(" ", "-") + ".sfc"
        with tempfile.TemporaryDirectory(dir=dest.parent) as parent:
            out = Path(parent) / "package"
            out.mkdir()
            shutil.copyfile(verified["rom"], out / filename)
            shutil.copyfile(OPEN / "LICENSE", out / "OpenSNES-LICENSE.txt")
            if (a.project / "ART.md").is_file():
                shutil.copyfile(a.project / "ART.md", out / "ART.md")
            report = {
                **result,
                **verified,
                "rom": filename,
                "package_version": 2 if bundle else 1,
                "reproducible": True,
                "emulator": run([LUNA, "--version"]).strip(),
                "physical_console_tested": False,
            }
            save(out / "report.json", report)
            archive = cartridge.manifest(
                out, Path(verified["rom"]), report, game, scenarios, blobs, source, bundle
            )
            save(out / "manifest.json", archive)
            summary, _, _, _ = cartridge.audit(out, expected=verified["sha256"])
            out.rename(dest)
        return dict(
            rom=str(dest / filename),
            sha256=verified["sha256"],
            report=str(dest / "report.json"),
            manifest=str(dest / "manifest.json"),
            manifest_sha256=summary["manifest_sha256"],
        )
    if cmd == "simulate":
        if contract.kit_of(game):
            raise ValueError(f"$.scene: simulate plans routes for the generic scene runtime, not "
                             f"the {contract.kit_of(game)} kit; record a replay instead")
        product = compile_rom(False)
        found = route_search.synthesize(game, Path(product["rom"]))
        if found["ok"] and a.out is not None:
            save(a.out, found["replay"])
            found["written"] = str(a.out)
        return dict(sha256=product["sha256"], **found)
    if cmd != "build":
        case = read(a.case)
        inputs(case)
    targets = arrivals.targets(bundle, a.require_actor) if getattr(a, "require_actor", None) else {}
    sprite_gate = getattr(a, "require_sprite_budget", False)
    if sprite_gate and "native" in game:
        raise ValueError("--require-sprite-budget requires the shared 8/32 sprite layout")
    checks = getattr(a, "check_vram", [])
    if checks and (bundle or "native" not in game):
        raise ValueError("--check-vram requires a native layout")
    probes = resources_snes.probes(checks, result, blobs, case["frames"]) if checks else []
    product = compile_rom(pv)
    if cmd == "build":
        return {**result, **product}
    if cmd in ("preview", "diagnose"):
        return review(
            product,
            case,
            REVIEW,
            result,
            getattr(a, "stills", None),
            game,
            a.project / "art",
        )
    capture = (
        REVIEW / (product["sha256"][:12] + "-" + digest(case)[:12] + ".png")
        if a.capture
        else None
    )
    patrol = bool(bundle and "convoy" in game.get("patrol", {}))
    report = replay(Path(product["rom"]), case, capture, a.trace or patrol,
                    campaign=product.get("campaign"),
                    patrol_capacity=bundle.constants()["guard_capacity"] if targets else 0,
                    sprite_gate=sprite_gate, vram_probes=probes)
    if patrol and not report["failures"]:
        report["foot_patrol"] = encounters.observed_patrol(bundle, report["trace"])
    if targets:
        report["actor_checks"] = arrivals.observations(report["trace"], targets)
        for key, observation in report["actor_checks"].items():
            if not observation["ok"]:
                report["failures"].append(f"{key}: no matching on-screen body in OAM")
    if not a.trace:
        report.pop("trace", None)
    return dict(ok=not report["failures"], **product, **report)


if __name__ == "__main__":
    args = None
    try:
        args = arguments()
        response = {"ok": True, **main(args)}
        if not response["ok"]:
            response["issue"] = agent_cli.failure(args.command, response)
    except (ValueError, OSError, KeyError, IndexError, TypeError, subprocess.TimeoutExpired) as error:
        response = dict(ok=False, error=str(error), issue=agent_cli.problem(error))
    command = args.command if args else (sys.argv[1] if len(sys.argv) > 1 else None)
    print(json.dumps({"api": 1, "command": command, **response}, separators=(",", ":")))
    sys.exit(0 if response["ok"] else 1)

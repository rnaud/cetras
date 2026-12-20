"""Read-only command discovery and failure details for the CETRAS v1 interface."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
import subprocess

import budget
from contract import check_game, digest, kit_of, merge
import project_code


class UsageError(ValueError):
    pass


class Parser(argparse.ArgumentParser):
    def __init__(self, *args, **kwargs):
        # In particular, require the full spelling of paid --generate requests.
        super().__init__(*args, allow_abbrev=False, **kwargs)

    def error(self, message):
        raise UsageError(message)


def describe(parser):
    """Reflect the live argparse grammar, including kit-specific choices."""
    parameters = []
    for action in parser._actions:
        if action.dest == "help":
            continue
        item = dict(name=action.dest, flags=action.option_strings, required=action.required,
                    nargs=action.nargs if action.nargs is not None else 1,
                    repeatable=isinstance(action, argparse._AppendAction),
                    type={int: "integer", Path: "path"}.get(action.type, "string"))
        if action.nargs == 0:
            item["type"] = "boolean"
        if action.choices is not None:
            item["choices"] = list(action.choices)
        if action.default is not None:
            item["default"] = str(action.default) if isinstance(action.default, Path) else action.default
        if action.help:
            item["help"] = action.help
        parameters.append(item)
    groups = [[a.dest for a in g._group_actions] for g in parser._mutually_exclusive_groups]
    return dict(parameters=parameters, mutually_exclusive=groups)


def project_info(project):
    game = json.loads((project / "game.json").read_text())
    if not isinstance(game, dict):
        raise ValueError("$: expected a project object")
    schema = next((k for k in ("native", "scene", "circuit") if k in game), "game")
    native = schema == "native"
    hooks = not native and (project / "src/hooks.h").is_file()
    layout = native and isinstance(game["native"], dict) and "layout" in game["native"]
    # A kit game meets `./cetras schema scene --kit KIT`, the scene schema less
    # the fields that kit does not read.
    return dict(schema=schema, kit=kit_of(game), revision=digest(game), validated=False,
                entry="src/main.c" if native else "src/hooks.h" if hooks else "engine/main.c",
                backends=["open"] if native or hooks else ["open", "pv"],
                replays=sorted(p.name for p in (project / "replays").glob("*.json") if p.is_file()),
                campaign=(project / "campaign.json").is_file(), components=schema == "scene",
                layout=layout, check_vram=layout, sprite_budget=not native,
                redraw=(project / "redraw.json").is_file())


def discover(args, kit):
    commands = args.commands
    choices = commands.choices
    result = dict(version=1, creator_kit=kit, target="ntsc_lorom",
                  commands={c.dest: c.help for c in commands._choices_actions},
                  skill="skills/cetras/SKILL.md",
                  paid_flags={name: "--generate" for name, parser in choices.items()
                              if "--generate" in parser._option_string_actions},
                  patch=dict(format="json_merge_patch", arrays="replace", null="delete",
                             stdin="-", guard="--expect", writes="apply"))
    for command, name, key in (("schema", "kind", "schemas"), ("new", "template", "templates")):
        param = next(a for a in choices[command]._actions if a.dest == name)
        result[key] = list(param.choices)
        result["default_" + name] = param.default
    if args.describe:
        result["description"] = dict(command=args.describe, **describe(choices[args.describe]))
    if args.project:
        result["project"] = project_info(args.project)
    return result


def suggest(error, base, game, blobs, patch, project):
    """Propose one unpinned owner at a time across VRAM, CGRAM, OAM, or channels."""
    import resources_snes
    issue = error.issue
    pool = issue["pool"]
    if pool not in resources_snes.POOLS or not isinstance(patch, dict):
        return
    issue.update(revision=digest(base), proposals=[])
    sizes = {key: len(data) for key, data in blobs.items()}
    for item in resources_snes.repair_overlap(game["native"]["layout"], sizes, error):
        proposed = merge(patch, {"native": {"layout": {pool: item["rows"]}}})
        candidate = merge(base, proposed)
        try:
            check_game(candidate)
            budget.describe(candidate, blobs, {})
            sources = project_code.sources(project, candidate)
        except (ValueError, OSError):
            continue
        row = next(r for r in item["rows"] if r["owner"] == item["owner"])
        proposal = dict(
            pool=pool,
            owner=item["owner"],
            **{item["unit"]: item[item["unit"]]},
            patch=proposed,
            placements=item["placements"],
            macro=item["macro"],
            proposed_revision=digest(candidate),
            sources=project_code.hashes(sources),
            verified="declarations_only",
            next_commands=["validate", "test", "replay"],
        )
        if "bytes" in item:
            proposal["bytes"] = item["bytes"]
        if pool == "vram":
            proposal["check_vram"] = [item["owner"] + "=" + asset for asset in row.get("assets", [])]
        issue["proposals"].append(proposal)
    issue["hint"] = ("Review all addresses, channel reservations and register writes before apply."
                     if issue["proposals"] else "No single conflicting owner could be relocated safely by the planner.")


def problem(error):
    if hasattr(error, "issue"):
        return error.issue
    if isinstance(error, UsageError):
        return dict(code="usage", next_commands=["capabilities"])
    if isinstance(error, json.JSONDecodeError):
        return dict(code="json.invalid", line=error.lineno, column=error.colno)
    if isinstance(error, FileNotFoundError):
        return dict(code="file.missing", file=str(error.filename))
    if isinstance(error, FileExistsError):
        return dict(code="file.exists", file=str(error.filename))
    if isinstance(error, OSError):
        return dict(code="io", errno=error.errno)
    if isinstance(error, subprocess.TimeoutExpired):
        return dict(code="timeout")
    if str(error).startswith(("stale revision,", "concurrent edit,")):
        return dict(code="revision.stale", next_commands=["show", "validate", "test"])
    match = re.match(r"^(\$[\w.\[\]]*):", str(error))
    if match:
        return dict(code="validation", path=match[1])
    return dict(code="request.failed")


def failure(command, response):
    """Give the first actionable mismatch without suppressing the full evidence."""
    if command == "repair-sprites":
        return dict(code="sprites." + response["status"], report=response["report"])
    if command == "replay" and response.get("sprites"):
        over = [k for k, v in response["sprites"].items() if v["possible_overflow"]]
        if over:
            issue = dict(code="sprites.overflow", limits=over)
            assets = response.get("rom_assets", {})
            if response.get("campaign") and "bike" in assets and "trafficflash" not in assets:
                issue["next_commands"] = ["repair-sprites"]
            return issue
    if command == "doctor":
        return dict(code="dependencies.missing")
    for vr in response.get("vram_checks", []):
        if not vr["ok"]:
            return dict(code="vram.mismatch", check=vr)
    for group in ("backends", "scenarios"):
        children = response.get(group)
        if not isinstance(children, dict):
            continue
        for name, child in children.items():
            if not isinstance(child, dict):
                continue
            if child.get("failures") or child.get("ok") is False:
                return {group[:-1]: name, **failure(command, child)}
    for key in ("rerun", "supplemental"):
        if isinstance(response.get(key), dict):
            return failure(command, response[key])
    faults = response.get("failures", [])
    if isinstance(faults, list) and faults and isinstance(faults[0], dict) and {"field", "expected", "observed"} <= faults[0].keys():
        return dict(code="replay.mismatch", check=faults[0], next_commands=["replay", "diagnose"])
    return dict(code="verification.failed")

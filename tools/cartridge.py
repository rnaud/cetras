"""Offline release verification. Archived results and new runs stay separate."""
import hashlib
import json
import re
from pathlib import Path

import budget
import resources_snes
import project_code
from campaign_rom import Bundle
from art import compile_art, VRAM
from contract import check_game, digest, FIELDS
import journey
from native import ROOT, inspect_rom, asset_layout
from play import inputs, symbols
from streampack import asset_items


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, error):
    if not condition:
        raise ValueError(error)


def mapping(value, name):
    require(isinstance(value, dict) and value, f"{name}: expected a nonempty object")
    return value


def local_file(directory, name):
    require(isinstance(name, str) and Path(name).name == name, "invalid package filename")
    path = directory / name
    require(path.is_file() and not path.is_symlink(), f"{name}: missing or linked file")
    return path


def source_id():
    paths = [ROOT / "cetras", ROOT / "requirements.txt", ROOT / "tools/setup",
             ROOT / "tools/dependencies.json"]
    paths += list((ROOT / "tools").glob("*.py"))
    paths.append(ROOT / "engine/sprites.asm")
    paths += [p for p in (ROOT / "engine").iterdir() if p.suffix in (".c", ".h")]
    return digest({str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in paths})


def payload_files(directory, rom):
    names = [rom.name, rom.with_suffix(".sym").name, "report.json", "OpenSNES-LICENSE.txt"]
    if (directory / "ART.md").exists():
        names.append("ART.md")
    return {name: sha(local_file(directory, name).read_bytes()) for name in names}


def manifest(directory, original, report, game, cases, blobs, source, bundle=None):
    """Keep only replay probes and asset addresses from the SDK symbol file."""
    rom = directory / report["rom"]
    raw = original.with_suffix(".sym").read_text()
    keep = re.findall(
        r"^(?:00)?[0-9a-f]{2}:?[0-9a-f]{4} (?:scene_events|scene_level|telemetry|WaitForVBlank|stage_index|patrol_slot|patrol_x|patrol_hp|bike_phase|route_request|component_life|attack_phase|ct_\w+)$",
        raw, re.I | re.M,
    )
    rom.with_suffix(".sym").write_text("\n".join(sorted(keep)) + "\n")
    require(symbols(rom) == symbols(original), "packaged telemetry probes changed")
    require(source == source_id(), "toolkit changed during release")
    archive = dict(
        version=2 if bundle else 1, toolkit_sha256=source, replays=cases,
        files=payload_files(directory, rom),
        assets={name: sha(blob) for name, blob in asset_items(bundle.payload if bundle else blobs)},
    )
    if bundle:
        require(cases == bundle.source["replays"], "campaign inputs changed before packaging")
        archive["campaign"] = campaign_manifest(bundle)
    else:
        archive["game"] = game
    return archive


def campaign_manifest(bundle):
    # The two non-ROM metadata fields reconstruct the original scroll allocation.
    return dict(
        spec=bundle.source["spec"], stages=bundle.source["stages"],
        bindings=[dict(symbols=names, pages=blobs["sources"].hex(),
                       rows=blobs["resident_rows"].hex())
                  for names, (_, blobs) in zip(bundle.sources, bundle.stages)],
    )


def campaign_assets(archive, report, rom, project=None):
    """Recover each district either from the verified cartridge or from archived inputs and art."""
    saved = mapping(archive["campaign"], "campaign")
    source = dict(spec=saved["spec"], stages=saved["stages"], replays=archive["replays"])
    data = rom.read_bytes()
    if project is None:
        stored = {}
        for name, entry in report["rom_assets"].items():
            start = file_offset(entry["bank"], entry["address"])
            stored[name] = data[start:start + entry["bytes"]]
        restored = []
        for binding in saved["bindings"]:
            blobs = {key: stored[symbol] for key, symbol in binding["symbols"].items()}
            blobs["sources"] = bytes.fromhex(binding["pages"])
            blobs["resident_rows"] = bytes.fromhex(binding["rows"])
            restored.append(blobs)
        bundle = Bundle.restore(source, restored=restored)
    else:
        bundle = Bundle.restore(source, art=project / "art")
    require(campaign_manifest(bundle) == saved, "district asset bindings differ from manifest")
    require({k: sha(v) for k, v in bundle.payload.items()} == archive["assets"],
            "compiled campaign assets differ from ROM")
    require(dict(bundle.report, linked=True) == report["campaign"]
            and bundle.report["plan_sha256"] == report["revision"],
            "campaign plan or inputs differ from release")
    require(bundle.stages[0][0]["title"] == report["title"], "wrong campaign title")
    require(budget.districts(bundle) == report["districts"], "district budget differs from release")
    require(asset_layout(data, rom.with_suffix(".sym").read_text(), bundle.payload, False)
            == report["rom_assets"], "campaign symbols differ from linked ranges")
    check_campaign_probes(rom, bundle)
    return bundle


def check_campaign_probes(rom, bundle):
    end = "saved_clear" if "convoy" in bundle.stages[0][0].get("patrol", {}) else "rescued_total"
    if "endcards" in bundle.payload:
        end = "ending_page"
    if any("component" in game.get("finale", {}) for game, _ in bundle.stages):
        end = "part_bonus"
    if any("attack" in game.get("finale", {}) for game, _ in bundle.stages):
        end = "boss_height"
    if "signals" in bundle.payload:
        end = "front_owner"
    if "scorecards" in bundle.payload:
        end = "score_saved"
    if "gpanel" in bundle.payload:
        end = "gallery_dma"
    if "crewpal" in bundle.payload:
        end = "crew_count"
    require(symbols(rom)[-1] == FIELDS.index(end) + 1, "missing campaign telemetry")


def file_offset(bank, address):
    return (bank & 127) * 32768 + address - 0x8000


def inspect_campaign(rom, bundle):
    """Check a development ROM against the current project without claiming a source rebuild."""
    info = inspect_rom(rom)
    require(info["title"] == bundle.stages[0][0]["title"], "wrong campaign title")
    require(info["bytes"] == bundle.banks * 32768, "wrong campaign bank count")
    check_campaign_probes(rom, bundle)
    data = rom.read_bytes()
    layout = asset_layout(data, rom.with_suffix(".sym").read_text(), bundle.payload, False)
    report = dict(rom_assets=layout, campaign=bundle.report)
    hashes = linked_assets(report, data)
    used = sorted(set(entry["bank"] & 127 for entry in layout.values()))
    return dict(**info, matched_assets=len(hashes), asset_bytes=bundle.report["asset_bytes"],
                asset_bank_indices=used, plan_sha256=bundle.report["plan_sha256"],
                rebuilt=False, physical_console_tested=False)


def inspect_review(review, bundle, rom_hash):
    """Cross-check an existing diagnostic capture. This does not start Luna."""
    summary = review["summary"]
    case = review["case"]
    inputs(case)
    require(summary["sha256"] == rom_hash and summary["case_sha256"] == digest(case),
            "capture ROM or controller hash mismatch")
    require(review["campaign"] == dict(bundle.report, linked=True)
            and review["revision"] == bundle.report["plan_sha256"], "capture plan mismatch")
    require(summary["ok"] is True and summary["strict"] is True and review["hardware"]["ok"] is True
            and not summary["failures"] and not summary["skipped"], "capture did not pass")
    trace = mapping(review["trace"], "trace")
    first, last = summary["first_frame"], summary["last_frame"]
    require(0 <= first <= last == case["frames"] - 1 and
            last - first + 1 == summary["updates"] == len(trace) and
            str(first) in trace and summary["last"] == trace[str(last)],
            "capture length or final state differs")
    require(len(case["checks"]) == summary["checks"], "wrong capture checkpoint count")
    for check in case["checks"]:
        n = str(check["frame"])
        for field, expected in check["state"].items():
            require(trace.get(n, {}).get(field) == expected, f"frame {n}: {field} differs")
    progress = journey.measure(trace, bundle.report)
    check_journey(progress, first, last, bundle.report, bundle.source["stages"])
    if "journey" in summary:
        require(summary["journey"] == progress, "recorded campaign trace differs")
    return dict(rerun=False, updates=len(trace), checkpoints=summary["checks"],
                case_sha256=digest(case), **progress)


def linked_assets(report, data):
    """Re-read every declared LoROM range, including mirrored bank aliases."""
    if "rom_assets" not in report:
        return {}
    if "native" in report and report["rom_assets"] == {}:
        require(report["stream"]["rom_data_bytes"] == 0, "missing linked assets")
        return {}
    entries = mapping(report["rom_assets"], "rom_assets")
    spans, hashes = [], {}
    for name, entry in entries.items():
        entry = mapping(entry, name)
        bank, addr, size = entry["bank"], entry["address"], entry["bytes"]
        require(all(type(x) is int for x in (bank, addr, size))
                and 0 <= bank <= 255 and bank not in (126, 127)
                and 0x8000 <= addr < 0x10000 and 0 < size <= 0x10000 - addr
                and entry["bytes_to_boundary"] == 0x10000 - addr - size,
                f"rom_assets.{name}: invalid bank span")
        start = file_offset(bank, addr)
        end = start + size
        require(end <= len(data), f"rom_assets.{name}: past end of ROM")
        spans.append((start, end, name))
        hashes[name] = sha(data[start:end])
    spans.sort()
    for previous, current in zip(spans, spans[1:]):
        require(previous[1] <= current[0], f"assets overlap: {previous[2]}, {current[2]}")
    expected = (report["campaign"]["asset_bytes"] if "campaign" in report
                else report["stream"]["rom_data_bytes"])
    require(sum(b - a for a, b, _ in spans) == expected,
            "wrong total ROM asset bytes")
    return hashes


def check_journey(progress, first, last, plan, stages):
    """Validate event order and totals even if the script ends mid-transition."""
    require(re.fullmatch("[0-9a-f]{64}", progress["trace_sha256"]), "invalid campaign trace hash")
    clears, loads = progress["clears"], progress["transitions"]
    require(isinstance(clears, list) and isinstance(loads, list), "invalid campaign event counts")
    previous, total, album, players = first - 1, 0, 0, 1
    index = pos = 0
    tour = plan.get("tour")
    rush = challenge = False
    duration = plan["load_frames"]
    # A defeat can send the player back to the title between districts.
    # Consume title choices separately from advances earned by a clear.
    for i in range(len(clears) + 1):
        # Selections and clears share one timeline. A terminal return to the
        # title belongs *after* the last clear, even when it is the next load.
        while (pos < len(loads) and "selection" in loads[pos] and
               (i == len(clears) or loads[pos]["start"] < clears[i]["frame"])):
            selection = loads[pos]
            choice = selection["selection"]
            rush = choice == "rush"
            if choice == "gallery":
                require(plan.get("gallery") and not challenge and selection["destination"] == 1
                        and selection["players"] == 1, "invalid gallery return")
            elif choice in ("arcade", "rush", "title"):
                require(tour and selection["destination"] == 1 and
                        (choice == "title") == challenge, "invalid tour selection")
                challenge = choice != "title"
            else:
                require(not challenge and choice in ("practice", "story"), "invalid title selection")
            duration = plan["load_frames"] + (tour["rush_load_frames"] if rush else 0)
            end = selection["start"] + duration - 1
            players = selection["players"]
            require("convoy" in stages[0]["game"].get("patrol", {}) and
                    previous < selection["start"] and
                    selection.get("end") == end <= last and selection["district"] == index + 1 and
                    1 <= selection["destination"] <= len(stages) and players in (1, 2),
                    "invalid title selection")
            if choice == "story":
                require(selection["destination"] == 1 and pos > 0, "invalid story restart")
            index = selection["destination"] - 1
            total = album = 0
            previous = end
            pos += 1
        if i == len(clears):
            break
        result = clears[i]
        if not index:
            total = album = 0
        count = 0 if rush else len(stages[index]["game"]["rescue"])
        total += count
        require(previous < result["frame"] <= last and result["district"] == index + 1
                and players <= result["players"] <= 2 and result["rescued"] == count
                and result["total"] == total and result["album"] in ((0,) if rush else (album, album | (1 << index))),
                "invalid campaign clear")
        players, album = result["players"], result["album"]
        if pos == len(loads):
            require(i == len(clears) - 1, "invalid campaign event counts")
            break
        load = loads[pos]
        if challenge and index + 1 == len(stages):
            require(load.get("selection") == "title", "challenge must return to title")
            previous = result["frame"]
            continue
        pos += 1
        previous = load["start"] + duration - 1
        require("selection" not in load and result["frame"] < load["start"] <= last
                and load["district"] == index + 1 and load["players"] == players,
                "invalid campaign transition")
        index = (index + 1) % len(stages)
        if previous <= last:
            require(load["end"] == previous and load["destination"] == index + 1,
                    "invalid campaign destination or duration")
        else:
            require("end" not in load and "destination" not in load, "premature transition end")
    require(pos == len(loads), "invalid campaign event counts")


def emulator_summary(report, cases=None, stages=None):
    records = mapping(report["scenarios"], "scenarios")
    if cases is not None:
        require(records.keys() == cases.keys(), "replay suite differs from report")
    require(report["ok"] is True and report["reproducible"] is True
            and isinstance(report["emulator"], str) and report["emulator"].strip(),
            "missing successful emulator and repeated build report")
    count = updates = latest = 0
    for name, record in records.items():
        item = mapping(record, f"scenarios.{name}")
        require(item["strict"] is True and item["skipped"] == 0 and item["failures"] == [],
                f"{name}: failed or skipped emulator checks")
        first, last = item["first_frame"], item["last_frame"]
        require(0 <= first <= last and last - first + 1 == item["updates"]
                and type(item["checks"]) is int and item["checks"] >= 0,
                f"{name}: invalid update or checkpoint count")
        state = mapping(item["last"], f"{name}.last")
        silent = report.get("native", {}).get("audio") == "silent"
        require(not state.get("audio_faults") and (silent or state["ticks"] < 16 or item["peak_pcm"] > 0),
                f"{name}: missing or failed emulator audio")
        if report.get("package_version") == 2:
            try:
                check_journey(mapping(item.get("journey"), f"{name}.journey"), first, last,
                              report["campaign"], stages)
            except ValueError as exc:
                raise ValueError(f"{name}: {exc}") from exc
        if "timing" in item:
            regions = mapping(item["timing"], f"{name}.timing").values()
            require(sum(region["updates"] for region in regions) == item["updates"]
                    and all(region["skipped"] == 0 for region in regions)
                    and max(region["max_wait_scanline"] for region in regions)
                    == item["max_wait_scanline"], f"{name}: inconsistent timing totals")
        if cases is not None:
            case = cases[name]
            inputs(case)
            require(item["input_sha256"] == digest(case)
                    and last + 1 == case["frames"] and item["checks"] == len(case["checks"]),
                    f"{name}: inputs differ from verified replay")
        count += item["checks"]
        updates += item["updates"]
        latest = max(latest, item["max_wait_scanline"])
    return dict(emulator=report["emulator"], cases=len(records), checkpoints=count,
                updates=updates, latest_wait=latest, rerun=False)


def vram_peak(report, campaign=False):
    banks = mapping(report["banks"], "banks")
    require(all(type(n) is int and n > 0 for n in banks.values())
            and sum(banks.values()) == report["vram_bytes"], "invalid VRAM total")
    if campaign:
        require(banks.keys() == VRAM.keys(), "invalid district VRAM regions")
        ends = sorted(VRAM.values()) + [0x8000]
        for name, start in VRAM.items():
            require(start * 2 + banks[name] <= 2 * ends[ends.index(start) + 1],
                    f"{name}: VRAM region overflow")
    room = mapping(report["room"], "room") if "room" in report else {}
    peak = report["vram_bytes"]
    if room:
        shared = room["shared_regions"]
        require(len(set(shared)) == len(shared), "duplicate room memory region")
        room_total = peak - sum(banks[key] for key in shared) + room["pattern_bytes"] + room["map_bytes"]
        require(room_total == room["peak_vram_bytes"], "invalid room VRAM total")
        peak = max(peak, room_total)
    require(peak <= 65536, "VRAM budget exceeded")
    return peak


def audit(directory, copy=None, expected=None, expected_manifest=None):
    report = mapping(json.loads(local_file(directory, "report.json").read_text()), "report")
    rom = local_file(directory, report["rom"])
    require(rom.suffix == ".sfc", "expected an .sfc file")
    info = inspect_rom(rom)
    for key, value in info.items():
        require(report[key] == value, f"report.{key}: differs from cartridge")
    if expected is not None:
        require(expected == info["sha256"], "unexpected ROM SHA-256")
    if copy is not None:
        require(copy.is_file() and not copy.samefile(rom), "supply a separate copy of the ROM")
        require(copy.stat().st_size == info["bytes"] and sha(copy.read_bytes()) == info["sha256"],
                "cartridge copy differs from packaged ROM")
    require(local_file(directory, "OpenSNES-LICENSE.txt").stat().st_size, "empty SDK license")
    require(report["physical_console_tested"] is False,
            "store physical tests separately from emulator reports")
    version = report.get("package_version", 0)
    require(type(version) is int and version in (0, 1, 2), "unsupported package version")
    require(("campaign" in report) == (version == 2), "campaign package version mismatch")
    if version == 2:
        plan = mapping(report["campaign"], "campaign")
        districts = report["districts"]
        require(isinstance(districts, list) and 2 <= len(districts) <= 7, "invalid district count")
        require(plan["linked"] is True and plan["rom_banks"] * 32768 == info["bytes"],
                "wrong campaign ROM bank count")
        peak = max(vram_peak(d, True) for d in districts)
        require(peak == plan["peak_vram_bytes"] and
                report["vram_bytes"] == max(d["vram_bytes"] for d in districts),
                "wrong campaign VRAM peak")
    elif "native" in report:
        require(version == 1, "expected native package version 1")
        peak = report["vram_bytes"]
    else:
        peak = vram_peak(report)
    if "stream" in report and "rom_banks" in mapping(report["stream"], "stream"):
        require(report["stream"]["rom_banks"] * 32768 == info["bytes"], "wrong ROM bank count")
    assets = linked_assets(report, rom.read_bytes())
    if assets and version != 2 and "native" not in report:
        for key, size in report["banks"].items():
            require(report["rom_assets"][key]["bytes"] == size, f"{key}: VRAM size differs from ROM")
    archive = cases = manifest_hash = source = stages = None
    if version:
        raw = local_file(directory, "manifest.json").read_bytes()
        manifest_hash = sha(raw)
        archive = mapping(json.loads(raw), "manifest")
        require(archive["version"] == version and archive["files"] == payload_files(directory, rom),
                "manifest file hashes differ from package")
        require((assets or "native" in report) and archive["assets"] == assets, "linked asset hashes differ from manifest")
        source = archive["toolkit_sha256"]
        require(re.fullmatch("[0-9a-f]{64}", source), "invalid toolkit SHA-256")
        cases = mapping(archive["replays"], "replays")
        if version == 2:
            campaign_assets(archive, report, rom)
            stages = archive["campaign"]["stages"]
        else:
            game = archive["game"]
            check_game(game)
            require(digest(game) == report["revision"] and game["title"] == info["title"],
                    "game differs from release configuration")
            require(game.get("native") == report.get("native"), "native configuration differs")
            if "scene" in game:
                require(digest(report.get("scene")) == digest(budget.scene_report(game)),
                        "scene component report differs")
            if "native" in game:
                require(game["native"]["banks"] * 32768 == info["bytes"] and
                        " ct_user" in rom.with_suffix(".sym").read_text(), "native ROM ABI mismatch")
                mapping(report["sources"], "sources")
                if "layout" in game["native"]:
                    sizes = {k: v["bytes"] for k, v in report["rom_assets"].items()}
                    plan = resources_snes.plan(game["native"]["layout"], sizes)
                    require(digest(plan) == digest(report.get("resources")) and
                            type(peak) is int and peak == plan["vram"]["used"] * 2,
                            "native resource report differs from linked assets")
                else:
                    require(peak is None and "resources" not in report, "undeclared native resources")
            symbols(rom)
    else:
        require(not (directory / "manifest.json").exists(), "unexpected manifest on legacy release")
    if expected_manifest is not None:
        require(expected_manifest == manifest_hash, "unexpected manifest SHA-256")
    summary = dict(
        package_version=version, cartridge=info, copy_verified=copy is not None,
        revision=report["revision"], manifest_sha256=manifest_hash, toolkit_sha256=source,
        archived_replays=cases is not None, linked_assets=len(assets), peak_vram_bytes=peak,
        recorded=emulator_summary(report, cases, stages), physical_console_tested=False,
    )
    return summary, rom, archive, report


def match_art(project, game, report, rom):
    """Check the actual retro assets, independent of the SDK and emulator."""
    require(digest(game) == report["revision"], "configuration differs from packaged revision")
    check_game(game)
    expected = linked_assets(report, rom.read_bytes())
    require(expected or "native" in game, "legacy report lacks asset addresses")
    src = project_code.sources(project, game)
    require(project_code.hashes(src) == report.get("sources", {}), "project sources differ from release")
    blobs = compile_art(game, project / "art")
    generated = {key: sha(data) for key, data in asset_items(blobs)}
    changed = sorted(name for name in expected.keys() | generated.keys()
                     if expected.get(name) != generated.get(name))
    require(not changed, "compiled assets differ from ROM: " + ", ".join(changed))
    return blobs


def differences(recorded, observed):
    """Compare reproducible game observations, excluding wall-clock diagnostics."""
    changes = {}
    keys = ("checks", "last", "first_frame", "last_frame", "updates", "skipped",
            "peak_pcm", "pcm", "max_wait_scanline", "strict", "timing", "journey")
    for name in sorted(recorded.keys() | observed.keys()):
        before, after = recorded.get(name), observed.get(name)
        if before is None or after is None:
            changes[name] = ["missing case"]
            continue
        mismatch = [key for key in keys if before.get(key) != after.get(key)]
        if mismatch:
            changes[name] = mismatch
    return changes

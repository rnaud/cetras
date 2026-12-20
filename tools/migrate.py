"""Versioned project migrations for CETRAS game.json configurations."""
from copy import deepcopy
import json
from pathlib import Path

from contract import check_game, digest, drop_kit_unread, kit_of

CURRENT_FORMAT = 1


def migrate_document(game):
    """Apply deterministic, idempotent schema migrations to a game.json document."""
    doc = deepcopy(game)
    steps = []

    # Migration 1: Ensure explicit format: 1
    if "format" not in doc:
        doc["format"] = CURRENT_FORMAT
        steps.append("add_format_v1")

    # Migration 2: Upgrade legacy single 'awning' to versioned 'sections.pages'
    if "awning" in doc and "sections" not in doc and "distance" in doc:
        pages_count = max(1, (doc["distance"] + 255) // 256)
        awning = doc.pop("awning")
        doc["sections"] = {
            "version": 1,
            "pages": [
                {
                    "name": f"ZONE {i + 1}",
                    "shift": 0,
                    "platforms": [awning],
                    "exit": "open",
                    "material": "awning",
                    "scenery": [],
                }
                for i in range(pages_count)
            ],
        }
        steps.append("upgrade_legacy_awning_to_sections")

    # Migration 3: Normalize scene entity single-string after/until/rules defaults only when malformed
    if isinstance(doc.get("scene"), dict):
        sc = doc["scene"]
        if "version" not in sc:
            sc["version"] = 1
            steps.append("add_scene_version_v1")
        if isinstance(sc.get("components"), dict) and "version" not in sc["components"]:
            sc["components"]["version"] = 1
            steps.append("add_scene_components_version_v1")

    # Migration 4: Drop fields the game's genre kit does not read
    kit = kit_of(doc)
    steps += [f"drop_{path}_unread_by_{kit}_kit" for path in drop_kit_unread(doc)]

    check_game(doc)
    return doc, steps


def run_migration(project, apply=False, expect=None):
    project = Path(project)
    path = project / "game.json"
    original = json.loads(path.read_text())
    before_rev = digest(original)
    if apply and expect is not None and expect != before_rev:
        raise ValueError(f"stale revision, expected {before_rev}")
    migrated, steps = migrate_document(original)
    after_rev = digest(migrated)
    changed = before_rev != after_rev
    if apply and changed:
        path.write_text(json.dumps(migrated, indent=2) + "\n")
    return dict(
        ok=True,
        project=str(project),
        changed=changed,
        applied=bool(apply and changed),
        steps=steps,
        revision=before_rev,
        migrated_revision=after_rev,
    )

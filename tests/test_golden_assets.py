"""Golden asset hashes: the art pipeline's output for every in-repo project.

A change to tools/art.py (or a quantizer, packer or palette rule) that alters
any compiled tile, map, palette or sample shows up here as a named diff, not
as a silent ROM hash change. When the change is intended, regenerate:

    python3 tests/test_golden_assets.py --update
"""
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from art import compile_art
from contract import check_game

GOLDEN = ROOT / "tests/golden/assets.json"


def projects():
    for base in ("games",):
        for game_json in sorted((ROOT / base).glob("*/game.json")):
            game = json.loads(game_json.read_text())
            if "native" in game or not (game_json.parent / "art").is_dir():
                continue
            yield game_json.parent.relative_to(ROOT).as_posix(), game, game_json.parent / "art"


def digests():
    out = {}
    for name, game, art in projects():
        check_game(game)
        blobs = compile_art(game, art)
        out[name] = {key: hashlib.sha256(bytes(data)).hexdigest()[:16]
                     for key, data in sorted(blobs.items()) if isinstance(data, (bytes, bytearray))}
    return out


class GoldenAssets(unittest.TestCase):
    def test_compiled_assets_match_golden(self):
        want = json.loads(GOLDEN.read_text())
        got = digests()
        self.assertEqual(sorted(got), sorted(want), "projects added or removed: run --update")
        for name in want:
            changed = sorted(k for k in set(want[name]) | set(got[name]) if want[name].get(k) != got[name].get(k))
            self.assertEqual(changed, [], f"{name}: compiled assets changed; review, then run --update")


if __name__ == "__main__":
    if sys.argv[1:] == ["--update"]:
        GOLDEN.write_text(json.dumps(digests(), indent=1, sort_keys=True) + "\n")
        print(f"wrote {GOLDEN}")
    else:
        unittest.main()

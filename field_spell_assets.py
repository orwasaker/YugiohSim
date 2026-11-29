"""Generate missing Field Spell graphics from the installed card catalog."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

from engine.resources import DEFAULT_INSTALL, TYPE_FIELD, Resources


ROOT = Path(__file__).resolve().parent
GODOT = ROOT / ".runtime/godot-4.5.1/Godot_v4.5.1-stable_win64_console.exe"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", type=Path, default=DEFAULT_INSTALL)
    parser.add_argument("--card", type=int, action="append", help="Limit generation to a card passcode. Repeat for more cards.")
    parser.add_argument("--regenerate", action="store_true", help="Replace generated graphics for the specified cards.")
    parser.add_argument("--title-only", action="store_true", help="Process only the title graphics.")
    args = parser.parse_args()
    if args.regenerate and not args.card:
        parser.error("--regenerate requires at least one --card")
    resources = Resources(args.install)
    codes = sorted(set(args.card)) if args.card else sorted(
        code for code, card in resources.cards.items() if card.type & TYPE_FIELD)
    for code in codes:
        if code not in resources.cards or not resources.cards[code].type & TYPE_FIELD:
            parser.error(f"{code} is not a Field Spell in the installed catalog")
    if not GODOT.is_file():
        parser.error(f"Godot runtime is missing at {GODOT}")
    logs = ROOT / "logs"
    logs.mkdir(exist_ok=True)
    appdata = str(ROOT / ".runtime/appdata")
    env = {**os.environ, "APPDATA": appdata, "LOCALAPPDATA": appdata}
    with tempfile.TemporaryDirectory(dir=logs) as temporary:
        manifest = Path(temporary) / "field_spells.json"
        manifest.write_text(json.dumps([resources.field_asset_card(code) for code in codes],
                                       ensure_ascii=False), encoding="utf-8")
        command = [str(GODOT), "--headless", "--path", str(ROOT / "game"),
                   "--script", "res://field_spell_asset_batch.gd", "--", str(manifest)]
        if args.regenerate:
            command.append("--regenerate")
        if args.title_only:
            command.append("--title-only")
        return subprocess.run(command, env=env, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())

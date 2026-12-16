"""Local JSON-lines bridge between Godot and the 32-bit duel worker."""

import argparse
import json
import logging
from pathlib import Path
import secrets
import socket
import sqlite3

from engine import wc2004
from engine.core import Core
from engine.playable import PlayableDuel, deck_contents, deck_menu, deck_view, construction_card, construction_owned_codes, HOUSE_RULES
from engine.ydke_decks import IMPORTED, load_library, import_deck, overwrite_deck
from engine.resources import ANIME_MANGA_FLAG, DEFAULT_INSTALL, UPDATE_PATH, Resources


MAX_COMMAND = 4096
RUSH_DUEL_FLAG = 0x200


def write(stream, message):
    stream.write(json.dumps(message, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n")
    stream.flush()


def read(stream):
    line = stream.readline(MAX_COMMAND + 1)
    if not line:
        return None
    if len(line) > MAX_COMMAND or not line.endswith(b"\n"):
        raise ConnectionError("Invalid command frame.")
    request = json.loads(line)
    if not isinstance(request, dict):
        raise ValueError("Expected a command object.")
    return request


def menu_message(resources, **fields):
    decks = deck_menu(include_trunk_decks=True)
    def player_cards(key):
        _, main, extra = deck_contents(resources, key)
        return (*main, *extra)
    return {"type": "menu", "decks": decks, **wc2004.catalog(decks, resources, player_cards), **fields}


def serve(stream, core, resources, token, test_seed):
    first = read(stream)
    if not first or first.get("command") != "hello" or first.get("token") != token:
        return
    load_library(resources)
    write(stream, menu_message(resources))
    duel = None
    previous_decks = None
    previous_classic_field_spells = True
    previous_house_rules = {}
    wc2004_duelist = None
    wc2004_challenge = None
    result_recorded = False
    catalog_orders = {}
    owned_codes = None
    trunk_copies = None
    starts = 0
    try:
        while (request := read(stream)) is not None:
            command = request.get("command")
            try:
                if command in ("start", "rematch"):
                    rematch = command == "rematch"
                    decks = previous_decks if rematch else (request.get("deck"), request.get("opponent"))
                    if not decks:
                        raise ValueError("Choose decks before starting the duel.")
                    challenge = wc2004_challenge if rematch else request.get("wc2004_duelist")
                    trunk_deck = IMPORTED.get(decks[0], {})
                    if IMPORTED.get(decks[1], {}).get("kind") == "wc2004" or (
                            trunk_deck.get("kind") == "wc2004" and challenge is None):
                        write(stream, {"type": "wc2004_error", "message": "Trunk decks are only available as your deck in WC 2004."})
                        continue
                    duelist = None
                    if challenge is not None:
                        try:
                            if trunk_deck.get("kind") == "wc2004":
                                wc2004.validate_trunk_deck(
                                    (trunk_deck[key] for key in ("main", "extra", "side")), resources)
                            _, main, extra = deck_contents(resources, decks[0])
                            duelist = wc2004.choose_opponent(challenge, (*main, *extra), resources)
                            decks = (decks[0], wc2004.ROSTER[duelist]["deck"])
                        except ValueError as error:
                            write(stream, {"type": "wc2004_error", "message": str(error)})
                            continue
                    seed = secrets.randbits(64) if test_seed is None else test_seed + starts
                    classic_field_spells = request.get("classic_field_spells", previous_classic_field_spells if command == "rematch" else True)
                    if not isinstance(classic_field_spells, bool):
                        raise ValueError("Field Spell rule must be a boolean.")
                    rules = request.get("house_rules", previous_house_rules if command == "rematch" else {})
                    if (not isinstance(rules, dict) or set(rules) - set(HOUSE_RULES)
                            or any(type(value) is not bool for value in rules.values())):
                        raise ValueError("Invalid house rules.")
                    fresh = PlayableDuel(core, resources, decks, seed, classic_field_spells=classic_field_spells,
                                        house_rules=rules)
                    if duel:
                        duel.close()
                    duel = fresh
                    previous_decks = decks
                    wc2004_challenge = challenge
                    wc2004_duelist = duelist
                    result_recorded = False
                    previous_classic_field_spells = classic_field_spells
                    previous_house_rules = rules
                    starts += 1
                    response = duel.snapshot()
                elif command == "wc2004_open_booster" and duel is None:
                    try:
                        prizes = wc2004.open_booster(request.get("pack"))
                        trunk_copies = None
                        cards = []
                        for card_id in prizes:
                            code = wc2004.trunk_card_code(card_id, resources)
                            if code is None:
                                code = next((code for code in wc2004.ID_MAP[str(card_id)]
                                             if code in resources.cards), None)
                            cards.append(construction_card(resources, code) if code is not None else {
                                "id": 0, "name": f"Card #{card_id}", "image": ""})
                        response = menu_message(resources, wc2004_prizes=cards)
                    except ValueError as error:
                        response = {"type": "wc2004_error", "message": str(error)}
                elif command == "wc2004_random_deck" and duel is None:
                    try:
                        from engine.wc2004_random import generate_deck
                        trunk_only = request.get("wc2004_trunk") is True
                        copies = wc2004.trunk_copies(resources) if trunk_only else None
                        key = generate_deck(resources, copies=copies)
                        load_library(resources)
                        owned_codes = None
                        response = menu_message(resources, imported_id=key)
                        if trunk_only and request.get("stay_editor") is True:
                            response["editor"] = deck_view(resources, key)
                    except (ValueError, OSError) as error:
                        response = {"type": "random_deck_error", "message": str(error)}
                elif command == "save_deck" and duel is None:
                    try:
                        key = overwrite_deck(request.get("id"), request.get("ydke"), resources)
                        owned_codes = None
                        response = menu_message(resources)
                        if request.get("stay_editor") is True:
                            response["editor"] = deck_view(resources, key)
                    except (ValueError, OSError) as error:
                        response = {"type": "save_deck_error", "message": str(error)}
                elif command == "import_ydke" and duel is None:
                    try:
                        key = import_deck(request.get("name"), request.get("ydke"), resources,
                                          wc2004=request.get("wc2004_trunk") is True)
                        owned_codes = None
                        response = menu_message(resources, imported_id=key)
                    except ValueError as error:
                        response = {'type': 'import_error', 'message': str(error)}
                elif command == "construction_page" and duel is None:
                    category = request.get("category", "all")
                    order = request.get("order", "name")
                    masks = {"all": 0, "nor": 0x10, "eff": 0x20, "fus": 0x40,
                             "mag": 2, "tra": 4, "rit": 0x80, "sync": 0x2000,
                             "xyz": 0x800000, "pend": 0x1000000, "link": 0x4000000}
                    if category not in masks or order not in ("name", "attack", "defense", "level", "attribute", "type"):
                        raise ValueError("Invalid catalogue filter.")
                    if (category, order) not in catalog_orders:
                        mask = masks[category]
                        cards = [c for c in resources.cards.values()
                                 if c.type & 7 and not c.type & 0x4000 and not c.ot & RUSH_DUEL_FLAG
                                 and (not mask or c.type & mask)]
                        def sort_key(c):
                            rank = 0 if order == "name" else getattr(c, order)
                            if order == "level":
                                rank &= 255
                            return (-rank, c.name.casefold(), c.code)
                        catalog_orders[category, order] = [c.code for c in sorted(cards, key=sort_key)]
                    show_anime = request.get("show_anime", True)
                    owned_only = request.get("owned_only", False)
                    trunk_only = request.get("wc2004_trunk") is True
                    name_query = " ".join(str(request.get("name_query", "")).casefold().split())
                    text_query = " ".join(str(request.get("text_query", "")).casefold().split())
                    if trunk_only and trunk_copies is None:
                        trunk_copies = wc2004.trunk_copies(resources)
                    if not trunk_only and owned_only and owned_codes is None:
                        owned_codes = construction_owned_codes(resources)
                    codes = [
                        code for code in catalog_orders[category, order]
                        if (code in trunk_copies if trunk_only else not owned_only or code in owned_codes)
                        and (show_anime or not resources.cards[code].ot & ANIME_MANGA_FLAG)
                        and (not name_query or name_query in " ".join(resources.cards[code].name.casefold().split()))
                        and (not text_query or text_query in " ".join(resources.cards[code].description.casefold().split()))
                    ]
                    start = max(0, min(int(request.get("offset", 0)), len(codes) - 10))
                    cards = [construction_card(resources, code) for code in codes[start:start + 10]]
                    if trunk_only:
                        for card in cards:
                            card["owned_copies"] = trunk_copies[card["id"]]
                    response = {"type": "construction_page", "serial": request.get("serial"), "offset": start,
                                "total": len(codes), "cards": cards}
                elif command == "deck_view" and duel is None:
                    try:
                        response = deck_view(resources, request.get("id"))
                    except (ValueError, RuntimeError, OSError, KeyError) as error:
                        response = {"type": "deck_view_error", "message": str(error)}
                elif command == "artwork_catalog" and duel is None:
                    try:
                        response = {"type": "artwork_catalog",
                                    "entries": resources.artwork.catalog(resources.default_card_image)}
                    except (OSError, ValueError) as error:
                        response = {"type": "artwork_error", "message": str(error)}
                elif command == "artwork_select" and duel is None:
                    try:
                        key, variant = request.get("key"), request.get("variant")
                        resources.artwork.select(key, variant)
                        response = {"type": "artwork_saved",
                                    "entry": resources.artwork.entry(key, resources.default_card_image)}
                    except (OSError, ValueError) as error:
                        response = {"type": "artwork_error", "message": str(error)}
                elif command == "menu":
                    if duel:
                        duel.close()
                        duel = None
                    load_library(resources)
                    owned_codes = None
                    trunk_copies = None
                    response = menu_message(resources)
                elif duel and command == "outside_catalog":
                    response = duel.outside_catalog()
                elif duel and command == "add_outside_card":
                    response = duel.add_outside_card(request.get("code"))
                elif duel and command == "act":
                    response = duel.act(request.get("prompt"), request.get("action"), request.get("slots"))
                elif duel and command == "set_house_rules":
                    response = duel.set_house_rules(request.get("rules"))
                    previous_house_rules = duel.house_rules.copy()
                elif duel and command == "set_debug_mode":
                    response = duel.set_debug_mode(request.get("enabled"))
                elif duel and command == "step":
                    response = duel.advance()
                elif duel and command == "surrender":
                    response = duel.surrender()
                else:
                    raise ValueError("No duel is active.")
            except ValueError as error:
                response = {"type": "error", "message": str(error), "fatal": False}
            except Exception:
                logging.exception("Duel worker failed during %s", command)
                if duel:
                    duel.close()
                    duel = None
                response = {"type": "error", "message": "The duel stopped. Return to the deck menu to try again.",
                            "fatal": True}
            if wc2004_duelist and not result_recorded and response.get("result") is not None:
                try:
                    wc2004.record_result(wc2004_duelist, response["result"]["winner"])
                    result_recorded = True
                except (OSError, sqlite3.Error):
                    logging.exception("Could not save WC 2004 duel result")
                    response["wc2004_record_error"] = True
            write(stream, response)
    finally:
        if duel:
            duel.close()


def publish_startup_manifest(path, message):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(message), encoding="utf-8")
    temp.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ready", type=Path, required=True)
    parser.add_argument("--install", type=Path, default=DEFAULT_INSTALL)
    parser.add_argument("--test-seed", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    args.ready.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=args.ready.with_suffix(".log"), encoding="utf-8", level=logging.INFO)
    published = False
    try:
        core = Core(args.install / UPDATE_PATH / "bin/ocgcore.dll")
        resources = Resources(args.install)
        token = secrets.token_urlsafe(32)
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            listener.settimeout(30)
            publish_startup_manifest(args.ready, {"port": listener.getsockname()[1], "token": token})
            published = True
            connection, _ = listener.accept()
            with connection, connection.makefile("rwb") as stream:
                serve(stream, core, resources, token, args.test_seed)
    except (ConnectionError, socket.timeout):
        logging.info("Godot disconnected or did not connect before the deadline.")
    except Exception:
        logging.exception("Unable to run the local duel service")
        if not published:
            publish_startup_manifest(args.ready, {"error": "Could not start the duel engine. See the launcher log."})


if __name__ == "__main__":
    main()

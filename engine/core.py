"""ctypes bindings to the pinned Win32 Project Ignis core API 11.0."""

import ctypes as C
import hashlib
import os
import re
import sys
from struct import iter_unpack, unpack_from

from .resources import TYPE_LINK, is_card_script


# DeltaBagooska aa934179 publishes this binary and links its exact source to
# edo9300/ygopro-core 6a65a12f8419c7e008afb987fc5b009db1db94bc.
CORE_HASH = "210d2b4d521e19548a4cc8ea9f239029c9d81b90a9002430a7e0418171424903"
# November 2026 update: PE32 exports and GetVersion (11, 0) inspected.
# Full Windows protocol smoke test still required.
SUPPORTED_CORE_HASHES = {
    CORE_HASH,
    "deb6f1b2e806663fa9782cbc5e5c3a15af5e349dd58a7749b5b36460b7f4d163",
}
API_VERSION = (11, 0)
END, AWAITING, CONTINUE = range(3)
LOCATION_DECK = 1
LOCATION_HAND = 2
LOCATION_MZONE = 4
LOCATION_SZONE = 8
LOCATION_GRAVE = 0x10
LOCATION_REMOVED = 0x20
LOCATION_EXTRA = 0x40
FACEDOWN_DEFENSE = 8
MR5_FLAGS = 0x2E800
FIRST_TURN_DRAW = 0x200  # DUEL_1ST_TURN_DRAW in the pinned core header.
ONE_FACEUP_FIELD = 0x400  # DUEL_1_FACEUP_FIELD / DUEL_1_FIELD.


def duel_flags(classic_field_spells=True):
    return MR5_FLAGS | FIRST_TURN_DRAW | (ONE_FACEUP_FIELD if classic_field_spells else 0)
QUERY_ATTACK, QUERY_DEFENSE, QUERY_OWNER, QUERY_END = 0x100, 0x200, 0x40000, 0x80000000
QUERY_EQUIP_CARD, QUERY_TARGET_CARD = 0x4000, 0x8000
QUERY_CODE, QUERY_POSITION = 0x1, 0x2


class CardData(C.Structure):
    _fields_ = [
        ("code", C.c_uint32), ("alias", C.c_uint32),
        ("setcodes", C.POINTER(C.c_uint16)), ("type", C.c_uint32),
        ("level", C.c_uint32), ("attribute", C.c_uint32),
        ("race", C.c_uint64), ("attack", C.c_int32), ("defense", C.c_int32),
        ("lscale", C.c_uint32), ("rscale", C.c_uint32), ("link_marker", C.c_uint32),
    ]


class Player(C.Structure):
    _fields_ = [("startingLP", C.c_uint32), ("startingDrawCount", C.c_uint32),
                ("drawCountPerTurn", C.c_uint32)]


CardReader = C.CFUNCTYPE(None, C.c_void_p, C.c_uint32, C.POINTER(CardData))
CardReaderDone = C.CFUNCTYPE(None, C.c_void_p, C.POINTER(CardData))
ScriptReader = C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_void_p, C.c_char_p)
LogHandler = C.CFUNCTYPE(None, C.c_void_p, C.c_char_p, C.c_int)


class DuelOptions(C.Structure):
    _fields_ = [
        ("seed", C.c_uint64 * 4), ("flags", C.c_uint64),
        ("team1", Player), ("team2", Player),
        ("cardReader", CardReader), ("payload1", C.c_void_p),
        ("scriptReader", ScriptReader), ("payload2", C.c_void_p),
        ("logHandler", LogHandler), ("payload3", C.c_void_p),
        ("cardReaderDone", CardReaderDone), ("payload4", C.c_void_p),
        ("enableUnsafeLibraries", C.c_uint8),
    ]


class NewCard(C.Structure):
    _fields_ = [
        ("team", C.c_uint8), ("duelist", C.c_uint8), ("code", C.c_uint32),
        ("con", C.c_uint8), ("loc", C.c_uint32),
        ("seq", C.c_uint32), ("pos", C.c_uint32),
    ]


class QueryInfo(C.Structure):
    _fields_ = [
        ("flags", C.c_uint32), ("con", C.c_uint8), ("loc", C.c_uint32),
        ("seq", C.c_uint32), ("overlay_seq", C.c_uint32),
    ]


class Core:
    def __init__(self, dll_path):
        if sys.platform != "win32" or C.sizeof(C.c_void_p) != 4:
            raise RuntimeError("The pinned ocgcore.dll requires 32-bit Windows Python.")
        dll_path = dll_path.resolve(strict=True)
        digest = hashlib.sha256(dll_path.read_bytes()).hexdigest()
        if digest not in SUPPORTED_CORE_HASHES:
            raise RuntimeError(f"Unknown core binary at {dll_path} (SHA-256 {digest}).")
        layout = (C.sizeof(CardData), CardData.race.offset, C.sizeof(DuelOptions),
                  DuelOptions.enableUnsafeLibraries.offset, C.sizeof(NewCard), C.sizeof(QueryInfo),
                  QueryInfo.loc.offset)
        if layout != (56, 24, 104, 96, 24, 20, 8):
            raise RuntimeError(f"Unexpected Win32 ctypes layout: {layout}")
        # LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32.
        self.dll = C.CDLL(os.fspath(dll_path), winmode=0x0900)
        duel = C.c_void_p
        length = C.POINTER(C.c_uint32)
        self.version_call = self.bind("GetVersion", None, C.POINTER(C.c_int), C.POINTER(C.c_int))
        self.create = self.bind("CreateDuel", C.c_int, C.POINTER(duel), C.POINTER(DuelOptions))
        self.destroy = self.bind("DestroyDuel", None, duel)
        self.new_card = self.bind("DuelNewCard", None, duel, C.POINTER(NewCard))
        self.start = self.bind("StartDuel", None, duel)
        self.process = self.bind("DuelProcess", C.c_int, duel)
        self.message = self.bind("DuelGetMessage", C.c_void_p, duel, length)
        self.respond = self.bind("DuelSetResponse", None, duel, C.c_void_p, C.c_uint32)
        self.load_script = self.bind("LoadScript", C.c_int, duel, C.c_char_p, C.c_uint32, C.c_char_p)
        self.count = self.bind("DuelQueryCount", C.c_uint32, duel, C.c_uint8, C.c_uint32)
        self.query = self.bind("DuelQuery", C.c_void_p, duel, length, C.POINTER(QueryInfo))
        major, minor = C.c_int(), C.c_int()
        self.version_call(C.byref(major), C.byref(minor))
        self.version = (major.value, minor.value)
        if self.version != API_VERSION:
            raise RuntimeError(f"Expected core API {API_VERSION}; found {self.version}.")

    def bind(self, name, result, *arguments):
        function = getattr(self.dll, "OCG_" + name)
        function.restype = result
        function.argtypes = arguments
        return function


def generic_early_equip_script(data):
    """Recognize the simple race-only +300 ATK/DEF Equip Spell template."""
    race = re.search(rb"aux\.AddEquipProcedure\(c,\s*nil,\s*aux\.FilterBoolFunction\(Card\.IsRace,\s*(RACE_[A-Z_]+)\)\s*\)", data)
    if not race or b"EFFECT_UPDATE_ATTACK" not in data or b"EFFECT_UPDATE_DEFENSE" not in data:
        return data
    # Match the complete simple stat effect definitions, including the cloned
    # DEF effect variant. Leave other equip cards and mixed bonuses untouched.
    body = re.sub(rb"--[^\r\n]*", b"", data)
    body = re.sub(rb"\s+", b"", body)
    prefix = b"locals,id=GetID()functions.initial_effect(c)" + re.sub(rb"\s+", b"", race.group())
    if not body.startswith(prefix):
        return data
    tail = body[len(prefix):]
    attack = rb"local(e\d+)=Effect\.CreateEffect\(c\)\1:SetType\(EFFECT_TYPE_EQUIP\)\1:SetCode\(EFFECT_UPDATE_ATTACK\)\1:SetValue\(300\)c:RegisterEffect\(\1\)"
    defense = rb"local(e\d+)=Effect\.CreateEffect\(c\)\2:SetType\(EFFECT_TYPE_EQUIP\)\2:SetCode\(EFFECT_UPDATE_DEFENSE\)\2:SetValue\(300\)c:RegisterEffect\(\2\)"
    clone = rb"local(e\d+)=\1:Clone\(\)\2:SetCode\(EFFECT_UPDATE_DEFENSE\)c:RegisterEffect\(\2\)"
    if not re.fullmatch(attack + b"(?:" + defense + b")end", tail) and not re.fullmatch(attack + clone + b"end", tail):
        return data
    replacement = b"SetValue(function(e,c) if YugiohSimEarlyEquipBonus then return YugiohSimEarlyEquipBonus(e,c," + race.group(1) + b") end return 300 end)"
    target_filter = b"function(c,e,tp) if YugiohSimEarlyEquipFilter then return YugiohSimEarlyEquipFilter(c,e,tp," + race.group(1) + b") end return c:IsRace(" + race.group(1) + b") end"
    data = re.sub(rb"aux\.FilterBoolFunction\(Card\.IsRace,\s*" + race.group(1) + rb"\)", lambda _: target_filter, data, count=1)
    return data.replace(b"SetValue(300)", replacement)


class Duel:
    def __init__(self, core, resources, seed, *, classic_field_spells=True):
        self.core = core
        self.resources = resources
        self.handle = C.c_void_p()
        self.errors = []
        self.logs = []
        self.setcodes = {}
        self.loaded_scripts = set()
        self.missing_scripts = set()
        self.options = DuelOptions(
            (C.c_uint64 * 4)(*seed), duel_flags(classic_field_spells), Player(8000, 5, 1), Player(8000, 5, 1),
            CardReader(self.read_card), None, ScriptReader(self.read_script), None,
            LogHandler(self.log), None, CardReaderDone(), None, 0,
        )

    def __enter__(self):
        result = self.core.create(C.byref(self.handle), C.byref(self.options))
        if result or not self.handle:
            raise RuntimeError(f"OCG_CreateDuel failed with status {result}.")
        try:
            self.check_errors()
            for script in (b"constant.lua", b"utility.lua"):
                if not self.read_script(None, self.handle, script):
                    raise RuntimeError(f"Could not load {script.decode()}: {self.logs}")
            self.check_errors()
        except BaseException:
            self.close()
            raise
        return self

    def __exit__(self, *exception):
        self.close()

    def close(self):
        self.core.destroy(self.handle)
        self.handle = C.c_void_p()

    def log(self, _payload, message, kind):
        message = (message or b"").decode("utf-8", "replace")
        self.logs.append((kind, message))
        if kind == 0:
            self.errors.append(message)

    def read_card(self, _payload, code, output):
        try:
            card = self.resources.cards[code]
            codes = self.setcodes.get(code)
            if codes is None:
                packed = [(card.setcode >> shift) & 0xFFFF for shift in range(0, 64, 16)]
                codes = [value for value in packed if value]
                codes = (C.c_uint16 * (len(codes) + 1))(*codes, 0) if codes else C.POINTER(C.c_uint16)()
                self.setcodes[code] = codes
            is_link = bool(card.type & TYPE_LINK)
            level = card.level & 0xFF
            output[0] = CardData(
                code, card.alias, codes, card.type, -level if card.level < 0 else level,
                card.attribute, card.race, card.attack, 0 if is_link else card.defense,
                (card.level >> 24) & 0xFF, (card.level >> 16) & 0xFF,
                card.defense if is_link else 0,
            )
        except Exception as error:
            self.errors.append(f"Card reader failed for {code}: {error}")

    def read_script(self, _payload, handle, raw_name):
        try:
            name = raw_name.decode("utf-8")
            data = self.resources.script_bytes(name)
            if not data:
                self.missing_scripts.add(name)
                if not is_card_script(name) and name != "c0.lua":
                    self.errors.append(f"Missing Lua helper {name}")
                return 0
            if is_card_script(name):
                data = generic_early_equip_script(data)
            result = self.core.load_script(handle, data, len(data), raw_name)
            if result:
                self.loaded_scripts.add(name)
            else:
                self.errors.append(f"Lua rejected {name}")
            return result
        except Exception as error:
            self.errors.append(f"Script reader failed for {raw_name!r}: {error}")
            return 0

    def check_errors(self):
        if self.errors:
            raise RuntimeError("\n".join(self.errors))

    def add(self, player, code, location=LOCATION_DECK):
        info = NewCard(player, 0, code, player, location, 0, FACEDOWN_DEFENSE)
        self.core.new_card(self.handle, C.byref(info))
        self.check_errors()

    def process(self):
        status = self.core.process(self.handle)
        length = C.c_uint32()
        pointer = self.core.message(self.handle, C.byref(length))
        # The core owns this buffer and can replace it at the next API call.
        data = C.string_at(pointer, length.value) if length.value else b""
        self.check_errors()
        return status, data

    def card_query(self, player, location, slot, flags):
        info = QueryInfo(flags, player, location, slot, 0)
        length = C.c_uint32()
        pointer = self.core.query(self.handle, C.byref(length), C.byref(info))
        self.check_errors()
        return C.string_at(pointer, length.value) if pointer and length.value else b""

    def card_owner(self, player, location, slot):
        result = self.card_query(player, location, slot, QUERY_OWNER)
        if not result:
            return None
        if len(result) >= 7:
            size, flag, owner = unpack_from("<HIB", result)
            if size == 5 and flag == QUERY_OWNER and owner in (0, 1):
                return owner
        raise RuntimeError(f"Unexpected card owner query packet: {result.hex()}")

    def extra_card(self, player, slot):
        result = self.card_query(player, LOCATION_EXTRA, slot, QUERY_CODE | QUERY_POSITION)
        if not result:
            return None
        if len(result) >= 20:
            size, flag, code, pos_size, pos_flag, position = unpack_from("<HIIHII", result)
            if (size, flag, pos_size, pos_flag) == (8, QUERY_CODE, 8, QUERY_POSITION):
                return code, position
        raise RuntimeError(f"Unexpected Extra Deck query packet: {result.hex()}")

    def equip_target(self, player, slot):
        result = self.card_query(player, LOCATION_SZONE, slot, QUERY_EQUIP_CARD)
        if not result:
            return None
        if len(result) >= 16:
            size, flag, controller, location, sequence, _ = unpack_from("<HIBBII", result)
            if size == 14 and flag == QUERY_EQUIP_CARD:
                return (controller, sequence) if location == LOCATION_MZONE else None
        raise RuntimeError(f"Unexpected equip target query packet: {result.hex()}")

    def card_targets(self, player, location, slot):
        result = self.card_query(player, location, slot, QUERY_TARGET_CARD)
        if not result:
            return ()
        if len(result) >= 10:
            size, flag, count = unpack_from("<HII", result)
            if flag == QUERY_TARGET_CARD and size == 8 + 10 * count and len(result) >= 2 + size:
                return tuple((seat, zone, sequence)
                             for seat, zone, sequence, _ in iter_unpack("<BBII", result[10:2 + size]))
        raise RuntimeError(f"Unexpected card target query packet: {result.hex()}")

    def monster_race(self, player, slot):
        # QUERY_RACE is a uint64 on the current native core.
        result = self.card_query(player, LOCATION_MZONE, slot, 0x80)
        if len(result) >= 14:
            size, flag = unpack_from("<HI", result)
            if flag == 0x80 and size == 12:
                return unpack_from("<Q", result, 6)[0]
            if flag == 0x80 and size == 8:
                return unpack_from("<I", result, 6)[0]
        return None

    def card_level(self, player, location, slot):
        query_level=0x10
        result=self.card_query(player,location,slot,query_level)
        offset=0
        while offset+6<=len(result):
            size,flag=unpack_from("<HI",result,offset)
            end=offset+2+size
            if size<4 or end>len(result):
                break
            if flag==query_level and size==8:
                level,=unpack_from("<I",result,offset+6)
                return level if 1<=level<=12 else None
            offset=end
        return None

    def monster_stats(self, player, slot):
        result = self.card_query(player, LOCATION_MZONE, slot, QUERY_ATTACK | QUERY_DEFENSE)
        if not result:
            return None
        stats = {}
        offset = 0
        while offset + 6 <= len(result):
            size, flag = unpack_from("<HI", result, offset)
            end = offset + 2 + size
            if flag == QUERY_END and size == 4 and end == len(result):
                if QUERY_ATTACK in stats and QUERY_DEFENSE in stats:
                    return stats[QUERY_ATTACK], stats[QUERY_DEFENSE]
                break
            if size < 4 or end > len(result):
                break
            if flag in (QUERY_ATTACK, QUERY_DEFENSE):
                if size != 8:
                    break
                stats[flag], = unpack_from("<i", result, offset + 6)
            offset = end
        raise RuntimeError(f"Unexpected monster stat query packet: {result.hex()}")

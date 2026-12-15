"""Player-scoped data passed into the strategy."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Card:
    code: int
    attack: int
    defense: int
    level: int = 4


@dataclass(frozen=True)
class Monster:
    slot: int
    card: Card | None
    face_up: bool
    in_attack: bool
    cannot_attack: bool = False
    cannot_change_position: bool = False
    disabled: bool = False
    cannot_direct_attack: bool = False
    battle_target_restricted: bool = False
    effect_target_restricted: bool = False
    effect_protection: bool = False
    battle_protection: bool = False
    protected_against: tuple[int, ...] = ()
    capabilities_known: bool = False
    # -1: no absorbed monster; 0: a face-down absorbed monster of unknown identity.
    absorbed_card: int = -1


@dataclass(frozen=True)
class Observation:
    own: tuple[Monster, ...]
    opposing: tuple[Monster, ...]
    hand: tuple[Card, ...]
    opposing_hand_count: int
    life: int
    opposing_life: int
    turn: int
    attacking: Monster | None = None
    own_grave: tuple[Card, ...] = ()
    opposing_grave: tuple[Card, ...] = ()
    own_backrow: tuple[int, ...] = ()
    opposing_backrow: tuple[int | None, ...] = ()
    effect_code: int = 0
    normal_available: bool = False
    battle_available: bool = False
    deck_count: int = 40
    races: tuple[tuple[int, int], ...] = ()
    stolen_slots: tuple[int, ...] = ()
    opposing_deck_count: int = 40
    extra_cards: tuple[Card, ...] = ()
    card_types: tuple[tuple[int, int], ...] = ()
    own_face_up_backrow: tuple[int, ...] = ()
    opponent_turn: bool = False
    battle_active: bool = False
    selected_materials: tuple[int, ...] = ()
    chain_code: int = 0
    chain_is_own: bool = False
    position_locks: tuple[int, ...] = ()
    extra_tribute_slots: tuple[int, ...] = ()
    original_attacks: tuple[tuple[int, int], ...] = ()
    attack_lock_sources: tuple[tuple[bool, int, int], ...] = ()
    battle_ready_slots: tuple[int, ...] | None = None
    equipped_control_slots: tuple[int, ...] = ()
    # (source is opposing, target is opposing, target slot, equip card code).
    equip_links: tuple[tuple[bool, bool, int, int], ...] = ()
    # Public location of the current attack, if one has been declared.
    incoming_attacker_slot: int | None = None
    incoming_target_slot: int | None = None
    own_attacker_slot: int | None = None
    own_attack_target_slot: int | None = None
    # Successful turn-limited effects, not cards currently in the backrow.
    attack_declarations_blocked: bool = False
    opposing_battle_protected: bool = False
    own_battle_protected: bool = False
    opposing_attack_declarations_blocked: bool = False
    # A specific known battle-phase-only way to remove a global restriction.
    battle_removal_available: bool = False
    # Actual public source card codes, not hidden card identities.
    swords_locked_slots: tuple[int, ...] = ()
    main_phase_2: bool = False
    # Previously confirmed identities only; no native hidden hand queries.
    known_opposing_hand: tuple[Card, ...] = ()
    original_defenses: tuple[tuple[int, int], ...] = ()
    relinquished_used_slots: tuple[int, ...] = ()
    # Public continuous-effect sources, excluding unresolved activations.
    active_own_backrow: tuple[int, ...] | None = None
    active_opposing_backrow: tuple[int, ...] | None = None
    disabled_floodgates: tuple[int, ...] = ()
    set_spell_codes: tuple[int, ...] = ()
    ready_set_spells: tuple[Card, ...] = ()
    newly_set_backrow_slots: tuple[int, ...] = ()
    chain_origin_zone: int = 0
    # (opposing controller, slot, public code or None, face-up).
    # Our own set card identities are known; opposing sets remain anonymous.
    backrow_slots: tuple[tuple[bool, int, int | None, bool], ...] = ()
    # Actual public chain source locations; duplicates are distinct cards.
    chain_sources: tuple[tuple[bool, int, int, int], ...] = ()
    opposing_normal_summon_slot: int | None = None
    # Publicly selected/committed Two-Pronged targets from earlier chain links.
    pronged_reserved_own: tuple[int, ...] = ()
    pronged_reserved_enemy: tuple[int, ...] = ()
    pronged_unconfirmed: bool = False
    # Saved at activation, not recalculated against a changed chain.
    pronged_plan_own: tuple[int, ...] = ()
    pronged_plan_enemy: int | None = None
    pronged_selected_own: tuple[int, ...] = ()
    pronged_selected_enemy: tuple[int, ...] = ()
    # Only own information/publicly selected targets, never hidden identity.
    exodia_possible: bool = False
    reserved_removal_slots: tuple[int, ...] = ()
    pending_battle_damage: int | None = None
    opposing_attacked_slots: tuple[int, ...] = ()
    ready_trap_codes: tuple[int, ...] = ()
    selection_hint: int | None = None
    damage_step: bool = False
    battle_damage_resolved: bool = False
    classic_field_spells: bool = True
    crush_card_codes: tuple[int, ...] = (57728570,)
    card_attributes: tuple[tuple[int,int], ...] = ()
    # Known composition of our own remaining Main Deck, never its order.
    own_deck_counts: tuple[tuple[int,int], ...] = ()
    wave_motion_turns: tuple[tuple[bool,int,int], ...] = ()
    # Public placement age, no hidden opposing card identities.
    opposing_newly_set_backrow_slots: tuple[int, ...] = ()
    # Public chain commitments, relative to the observing player.
    end_phase: bool = False
    reserved_backrow_targets: tuple[tuple[bool,int], ...] = ()
    threatened_own_backrow_slots: tuple[int, ...] = ()
    # Confirmed opposing monster slots targeted by our pending lock traps.
    pending_attack_lock_slots: tuple[int, ...] = ()
    # Unresolved own defensive links not challenged by a later enemy link.
    # Each entry is (card code, ((target is opposing, monster slot), ...)).
    # None denotes old/synthetic observations without this telemetry.
    pending_defensive_links: tuple[tuple[int, tuple[tuple[bool,int], ...]], ...] | None = None


@dataclass(frozen=True)
class Choice:
    index: int
    action: str
    card: Card | None = None
    slot: int | None = None
    direct: bool = False
    slots: tuple[int, ...] = ()
    opposing_target: bool = False
    source_code: int = 0
    target_zone: int = 0
    origin_zone: int = 0
    origin_slot: int | None = None
    origin_face_up: bool = False

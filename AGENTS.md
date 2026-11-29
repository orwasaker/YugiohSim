# Yu-Gi-Oh! Simulator — Project Instructions

## Mission
Build a local, single-player Yu-Gi-Oh! simulator focused on competent AI opponents, with a polished 2D interface inspired closely by the PC Power of Chaos trilogy (Yugi the Destiny, Kaiba the Revenge, Joey the Passion). This is a personal-use Windows project. The user wants to test builds and provide feedback, not manually create graphics or maintain complicated build systems. Work incrementally and deliver runnable milestones.

## Agreed requirements
- Support the full available modern card pool from the beginning, not just historical cards. Import existing card databases and Lua effects rather than reimplementing individual cards. Distinguish the intended full card pool from actual verified script/engine compatibility; report missing or unsupported cards.
- Restrict only the initial AI decks to very early booster-pack cards (roughly 2002–2003, with Power of Chaos as a reference). Begin with simple Normal Monster/Beatdown strategies, then add early spells, traps and effects. Establish the exact allowed set list with the user before treating it as a permanent constraint. This is a deck-building restriction for AI, not an engine restriction or a restriction on human decks.
- Use modern rules by default provisionally; confirm format, banlist, first-turn draw, and any desired historical rules before finalizing duel settings. Do not silently mix historical and modern rulings.
- Use our own Python AI; do not integrate WindBot. No personality sliders, character-specific behavior, intentional mistakes, character dialogue or reactions. Goal is maximum deck-piloting competence.
- No multiplayer, accounts, matchmaking, external AI subscription or required internet connection during ordinary play. Online asset/database updates may be optional.
- Support custom cards, especially the user's existing Omega Lua scripts and databases where compatible. The user has experience authoring Omega cards and prefers its scripting conventions, but agreed to use EDOPro as the initial foundation. Do not promise drop-in Omega compatibility until tested.

## Environment and immediate task
The user uses Windows and already has both EDOPro and Yu-Gi-Oh! Omega installed. Codex is now available. EDOPro's exact version, installation path, DLL architecture, exported API and resource layout have NOT yet been inspected. Python/Git/Godot versions are not confirmed. No engine integration or game code has been built or tested yet.

First, inspect the existing EDOPro installation (ask for its path only if it cannot be located safely within authorized directories). Treat that installation and Omega as read-only. Create/use a separate simulator workspace chosen by the user (e.g. C:\\YugiohSim). Do not overwrite original installations, custom cards, scripts, decks or settings. Do not search unrelated personal directories. Request permission before accessing paths outside the workspace or installing software.

1. Inventory EDOPro: locate executable, native duel engine (often ocgcore.dll), dependent DLLs, databases (*.cdb), Lua scripts and helper libraries, repositories, deck files (*.ydk), and optional asset directories. Layout varies by release; do not assume filenames or paths. Identify build/version and architecture, exported symbols, and the exact upstream API/header matching the binary. If no usable standalone DLL exists, investigate building a pinned open-source core from matching source. Inspect Python version/bitness and existing tools.
2. Write a short inventory/compatibility report with actual paths, versions, evidence, unresolved issues and recommended next step. Copy only required redistributable runtime resources into the separate workspace as appropriate; preserve licensing notices and provenance. Prefer matching database/script/core versions, including shared Lua utilities. Do not blindly combine incompatible releases.
3. Create a minimal Python smoke test (`engine_test.py` or equivalent). Safely load the library, verify API version if exposed, and establish correct native bindings. Use the exact header for ctypes/cffi types, calling conventions, structures, callback ownership/lifetimes, message buffers and return values. Never guess ABI signatures or call unknown exports. Keep a native shim as a fallback if needed. Verify database queries and script loading. Test in a separate process when native crashes are possible.
4. Initialize a deterministic duel with two small legal test decks, process engine messages, identify a real legal action and submit its response. Then complete at least one headless automated duel. Start with simple cards but load the full available compatible database/script pool. Capture errors, seed, inputs and outputs; distinguish tested results from proposals. Do not start the Godot UI until this core integration is demonstrated.

## Architecture (provisional implementation plan)
- C/C++ ocgcore: authoritative rules engine; use existing open-source engine and Lua scripts. Recommended initial ecosystem: EDOPro/Project Ignis. Relevant upstream starting points: https://github.com/edo9300/edopro , https://github.com/ProjectIgnis/CardScripts , https://github.com/ProjectIgnis/BabelCDB . Verify current upstream links, actual core dependency and matching revisions before use.
- SQLite .cdb: card metadata and descriptions. Support official and separate custom databases, sensible collision handling and standard .ydk decks. Do not assume metadata alone implements an effect.
- Python: engine adapter, game controller, state/message decoding, AI, testing, diagnostics and future training. Prefer Python-friendly interfaces and simple dependencies.
- Godot 4: proposed 2D frontend, scenes, shaders, animation, audio and menus. Godot communicates with Python over a local protocol (e.g. loopback TCP with framed messages). Exact protocol is not yet selected. Keep graphics independent of the engine so headless tests need no UI.
- Core owns legality, timing, chains, selection, prompts, costs, targets and effect resolution. Python must not independently invent legal actions or duplicate the entire game engine. Translate engine prompts/responses into typed, convenient state/action objects; account for multi-stage prompts, simultaneous effects, selections and mandatory actions. Use a shared interface for human and AI controllers.
- Separate authoritative full state from each player's observation. AI must not see opponent's hidden hand, face-down identities or unknown deck order unless revealed by game rules. Track legitimately known information; UI must respect visibility too. Debug tools may reveal full state only explicitly, not to decision logic.

Suggested layout (adapt if justified; no files exist yet):
```
YugiohSim/
  AGENTS.md
  README.md
  launch.py
  requirements.txt
  engine/         # native integration, bindings, protocol adapter
  database/       # .cdb resources
  scripts/        # Lua effects and shared libraries
  ai/
    general.py    # universal strategic rules
    evaluation.py # position and threat evaluation
    battle.py     # battle planning/target ordering
    prediction.py # later, not required for first release
    decks/
      beatdown.py # first deck-specific strategy
  decks/          # .ydk lists
  game/           # Godot project
  assets/         # cards, textures, sound, music
  tests/          # deterministic scenarios and headless duels
  logs/           # optional diagnostics (gitignored)
```

## AI design
Use general reusable decision rules plus a separate Python strategy module for each AI deck. Deck-specific rules can override general rules. Keep strategy independent of the core's low-level binary API. Prefer a hybrid of explicit strategic rules, hard constraints, and weighted action scoring rather than one enormous if/else chain. The weights and thresholds are tunable, not established facts. Reevaluate after each resolved action and after relevant state changes, while accounting for follow-up actions and combo dependencies.

User-provided examples of desired general rules (illustrative, not immutable):
- Prefer setting high-DEF/low-ATK monsters in defense when appropriate.
- Avoid exposing defensive monsters in attack position unnecessarily; consider changing them to attack when the AI has a strong attacker (e.g. more than 2000 ATK) and a winning board position. Still check battle damage, lethal, card effects and potential threats. Do not turn this example into an absolute rule.
- Centralize the definition of a winning position, rather than repeating it in every deck script.

Provide `evaluate_position()` (numeric score) and `is_winning()` (context-aware classification). Consider board control, usable hand/resources, card advantage, opponent threats, removal, near-term damage/lethal, defensive capacity, unknown backrow, LP and deck-specific win conditions. LP alone is not a measure of winning. Give immediate legal lethal opportunities high priority, subject to relevant risk. Exodia, burn and control decks may value resources differently from Beatdown. Later deck examples are possibilities, not required initial decks.

Early milestones: choose normal summon vs set, tribute decisions, position changes, attacks and target order, phase transitions, basic removal, traps, activation timing, chaining, targeting, and conserving resources. Avoid wasting powerful cards. Handle forced prompts safely. If unsupported actions exist, log them clearly rather than silently claiming competence. Ensure progress/termination safeguards and reproducible seeds.

### Diagnostics and evaluation
Make optional developer diagnostics a core feature: record observed state, legal choices, score contributions, selected action, explanation and result. Don't reveal hidden information to AI. Support adjustable log verbosity and machine-readable traces.
Build a scenario editor/reproducer eventually: recreate interesting board states, rerun AI decisions after changes and preserve them as regression tests. Full live snapshot restoration is not guaranteed by ocgcore; investigate replay from seed and recorded responses or engine-supported scenario initialization. Clearly state limitations.
Run headless AI-vs-AI matches without graphics. Record wins, losses, draws, invalid responses, hangs, time and seeds. Validate against varied decks/held-out scenarios, alternate starting player, avoid overfitting and do not equate win rate against a weak baseline with strong general play.

### Future intelligence (not prerequisites)
Target at least competent deck-specific AI. Situational adaptation is welcome, predictive search is desirable, and adaptive/self-learning AI is a stretch goal. First explore automated optimization of rule weights through headless self-play. Later investigate hypothetical move sequences, state reconstruction/cloning and hidden-information sampling; do not assume the engine supports efficient cloning. Reinforcement learning is experimental and may require substantial compute; do not promise universal competence. Keep interfaces extensible. Existing research agents can be studied later but WindBot is not our implementation.

## Graphical interface
Add small in-duel instructional hints only when the user explicitly asks for them.

Create the actual Godot files, UI assets and code for the user; do not require them to manually design scenes, textures or animations. User will run builds and provide feedback/screenshots. Aim closely at the look and feel of Power of Chaos: attractive, readable 2D duel board, clear zones, card inspection, phase controls, hand, LP, deck/graveyard/banished piles, targeting and selection prompts; modern extra deck/pendulum/link zones as required by rules. Do not sacrifice modern functionality for historical appearance. Keep scalable layout and readable text. Exact layout, theme and placement are subject to user feedback.

Desired presentation: smooth card movement/flips, glowing selectable cards, animated LP counters, destruction particles, attack beams/effects, sound effects, background music, high-resolution card inspection, static arena options, adjustable animation speed. These are phased in after a functioning duel. Use local assets where available/authorized and placeholders when necessary; separate code and assets. Do not make asset downloads mandatory to start the engine.

Explicitly excluded for now: animated summoning cinematics, character dialogue/reactions, animated environmental backgrounds, camera movement/screen shaking (potential later enhancement), full 3D monster battles, AI personality simulation. No need to recreate Konami's campaign or progression system initially. Eventual deck builder, opponent selection and duel settings are desirable; further progression/tournaments only if user requests.

## Development roadmap and acceptance criteria
1. Inventory and pin a working engine/API; Python loads it safely and reports actual version/compatibility.
2. Import full available card metadata and scripts; test representative modern card scripts and the user's Omega custom cards when supplied. Report missing scripts and incompatibilities; do not hold up initial early test duel unnecessarily.
3. Headless deterministic duel: real engine receives valid responses and reaches a duel result. Add basic AI and tests, then expand simple effect coverage.
4. Playable human-vs-AI Godot prototype; accurate game state, prompts, controls, and no hidden-state leaks.
5. Refine universal and deck-specific AI with diagnostics and scenario tests. Build up early-card strategies in consultation with user.
6. Polish PoC-inspired interface, animations and audio; add deck builder and multiple opponents.
7. Optimize self-play, explore predictive AI and research learning methods only after a stable baseline.

## Working conventions
- Make small, reversible changes. Initialize local Git if authorized; no public remote or publishing required. Do not commit large third-party binaries/assets or personal files unnecessarily. Keep a .gitignore, pinned dependency versions, source provenance, README with exact Windows setup/run/test commands, and a concise progress/decision record.
- Inspect actual files before editing. Preserve working features and user changes. Test after modifications; report commands, outcomes, failures, untested areas and assumptions. Never say a build was tested on Windows if it was not.
- Codex owns implementation, sourcing code and resources, setup, builds, command-line tools, automated and headless tests, log inspection, and troubleshooting. Run these checks before handing a build to the user.
- The user tests how well everything works from inside the simulator, including dueling, AI behavior, menus, features, cards, decks, and database behavior exposed in the UI. Provide a clickable Windows launch path for any build handed over for playtesting. Keep terminal commands, manual build steps, and technical diagnostics in Codex's workflow.
- Prefer practical implementation over excessive theory. Ask only for essential missing information or permission, and do not overwhelm the user with unrelated steps. Explain important tradeoffs clearly. Do not independently expand scope or replace agreed architecture without explaining why.
- Personal/local use is the intended scope, not public distribution. Preserve third-party license notices and keep copyrighted game assets separate; personal/nonprofit use is not a blanket redistribution license.

## First session handoff
Start with the EDOPro inventory and compatibility investigation above. Do not build an imitation duel engine or a mock graphical demo as a substitute for real engine integration. Ask the user for the EDOPro folder path if needed, then inspect it read-only and proceed with the smallest real Python engine test supported by the verified files. Record findings and next actions in the workspace so subsequent Codex sessions can resume without re-explaining the project.

## Vanguard regression deck
- For every new animation or gameplay feature, inspect the Vanguard (`balanced`) test deck and ensure it contains the cards and supporting materials needed to exercise the feature. Add missing fixtures in the same update, preserve existing test cases and adjust deck-size validation and tests accordingly. Prefer easy-to-reproduce scenarios and use Debug Mode for setup. Report whether the feature was actually tested in a live duel.

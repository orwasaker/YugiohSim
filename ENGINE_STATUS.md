# Engine inventory and compatibility

Inspected and tested on Windows on 25 November 2026. The installation is `C:\Games\ProjectIgnis`. The simulator workspace is `C:\YugiohSim`.

## Installation

Paths in the table are relative to the EDOPro installation.

| Path | Finding |
| --- | --- |
| `EDOPro.exe` | PE x86, file and product version 41.0.2. |
| `ocgcore.dll` | Bundled x86 core, SHA-256 `a117cd55f489a01bb4def22513ee2fa2d9585fab6fe08df8200e58dbbd4bfa9f`. Matches the DLL in `updates\41.0.2`. Its import table lists `KERNEL32.dll`. |
| `repositories\delta-bagooska\bin\ocgcore.dll` | Configured update core and the binary tested here. PE x86. Its import table lists `kernel32.dll` and `msvcrt.dll`. No adjacent runtime DLL was required. |
| `repositories\delta-puppet\bin\ocgcore.dll` | Older repository core, also x86. Its import table lists `KERNEL32.dll`. |
| `expansions\*.cdb` | 15 databases, including seven standard databases and eight other expansion/test databases. |
| `repositories\delta-bagooska\*.cdb` | Configured updates with delta, prerelease, and release databases. |
| `script\`, `repositories\delta-bagooska\script\` | Bundled card Lua and shared helpers, plus their update overlay. Measured 21,018 and 4,974 Lua files respectively during the initial inventory. |
| `expansions\script\` | Separate user expansion library, with 9,157 top-level Lua files. |
| `repositories\lflists\`, `lflists\` | Update and bundled forbidden/limited card lists. |
| `deck\` | 383 installed `.ydk` files across subdirectories. The smoke duel uses its own fixture lists. |
| `pics\`, `textures\`, `skin\`, `sound\`, `fonts\` | Optional presentation resources. |

The existing pyenv Python is 3.10.0 x64. The `python` shim had no selected version, and `py -0p` found no registered runtime. The workspace now has portable CPython 3.13.17 x86 with SQLite 3.50.4. Its downloaded package SHA-256 was `0160a96db8fd328eb1fd6fde9354736aeb6be2425bb1f66b059bea6ebf228a5f`. Git is 2.47.1.windows.2. Godot, CMake, and the MSVC command-line tools were absent from the shell PATH.

## API and provenance

- The EDOPro 41.0.2 release points to bundled core source revision `158aebe758be3c46249c75d602e3f16d63d2ef31`. The separately updated core file matches DeltaBagooska Git blob `66d679f0cf9157b1ae2fd96771afe3888d950f05` at its update commit `aa9341796e1f2bbf569e35e96a1b3b481fca136f`. The update commit links core source revision `6a65a12f8419c7e008afb987fc5b009db1db94bc`. The test pins that DLL by SHA-256 `210d2b4d521e19548a4cc8ea9f239029c9d81b90a9002430a7e0418171424903`. [Client release](https://github.com/edo9300/edopro/releases/tag/41.0.2) · [Bundled core revision](https://github.com/edo9300/ygopro-core/tree/158aebe758be3c46249c75d602e3f16d63d2ef31) · [Core update commit](https://github.com/ProjectIgnis/DeltaBagooska/commit/aa9341796e1f2bbf569e35e96a1b3b481fca136f)
- All three DLLs export `OCG_GetVersion`, `OCG_CreateDuel`, `OCG_DestroyDuel`, `OCG_DuelNewCard`, `OCG_StartDuel`, `OCG_DuelProcess`, `OCG_DuelGetMessage`, `OCG_DuelSetResponse`, `OCG_LoadScript`, `OCG_DuelQueryCount`, `OCG_DuelQuery`, `OCG_DuelQueryLocation`, and `OCG_DuelQueryField`. The update binary reported API 11.0. The exercised functions use the published C declarations, Win32 structure layout, and cdecl callbacks. Python keeps the callbacks and setcode storage alive for the duel, copies the core-owned message buffer, and destroys the duel handle. [API header](https://github.com/edo9300/ygopro-core/blob/6a65a12f8419c7e008afb987fc5b009db1db94bc/ocgapi.h) · [API types](https://github.com/edo9300/ygopro-core/blob/6a65a12f8419c7e008afb987fc5b009db1db94bc/ocgapi_types.h)
- The published core source writes a four-byte reposition sequence in `MSG_SELECT_IDLECMD`. The installed update binary emitted a one-byte sequence, which agrees with the EDOPro 41.0.2 client reader. The smoke decoder follows the observed binary layout. The published source attribution is documented, and the mismatch leaves exact source-to-binary reproduction unresolved. [Core prompt implementation](https://github.com/edo9300/ygopro-core/blob/6a65a12f8419c7e008afb987fc5b009db1db94bc/playerop.cpp) · [Client prompt reader](https://github.com/edo9300/edopro/blob/41.0.2/gframe/duelclient.cpp)
- The DLL, CDB files, and Lua scripts are used in place, with EDOPro's existing license notices at `COPYING.txt`, `notices\COPYING.ocgcore.txt`, and `script\COPYING.txt`. The nearby DeltaBagooska repository began at `d47d375271d8693e3cbc03d5fc581561f66789c7` and advanced during the session. The reproduced duel used repository HEAD `30f2fc4e067c6ba36463941962b4bc699a4dc3f9`, with CardScripts version marker `f44023f53a64b54345652d55d78e1873815ecff2`. The core hash stayed the same. [CardScripts](https://github.com/ProjectIgnis/CardScripts) · [BabelCDB](https://github.com/ProjectIgnis/BabelCDB)

## Verified on Windows

- Loaded 25,112 distinct metadata records from 23 CDBs, with 2,027 overlapping IDs resolved by later rows. Repository scripts take precedence over bundled scripts. The indexed lookup references 23,094 distinct Lua paths.
- The filename audit found 51 records without an expected script. Six records carry a TCG/OCG flag, and all six are token entries. The full list is in the trace. Filename presence alone does not establish effect compatibility.
- The core loaded 26 shared Lua files with unsafe Lua libraries disabled. It loaded and initialized the scripts for **Ash Blossom & Joyous Spring**, **Kashtira Fenrir**, and **S:P Little Knight**. These probes exercised card initialization only.
- Two runs of the README command produced byte-identical traces. The fixture uses two 40-card early Normal Monster decks, 8,000 LP, modern MR5 flags, core seed `[1, 2, 3, 4]`, and Python deck shuffle seed `20261125`. The first Main Phase offered five cards in hand and no Battle Phase. The first Normal Summon was Mechanicalchaser, selected from a core-generated prompt. The core accepted 145 responses covering summons, placement, chain passes, phase changes, attacks, and selection. It awarded Player 0 the win by LP depletion on turn 5. There were zero retries.
- Running the entry point with the existing x64 Python returned an architecture error before the DLL load.

## Open work

The fixture controllers cover scripted actions. They use a provisional rules preset without applying a specific forbidden/limited list. The exact early AI booster list and the default format and banlist still need agreement before they become defaults.

## Early spell and trap fixture

- The `--scenario effects` check uses two 40-card decks with fixed opening hands and plays through the first three turns. Player 1 sets Waboku and Trap Hole on turn 2. Player 0 activates Mystical Space Typhoon on turn 3. The core offers both set slots as targets, and the fixture selects the first slot using its field coordinates.
- Chaining Waboku produced chain links 1 and 2 and resolution order 2 then 1. Passing produced a single link. In both cases, Typhoon destroyed Waboku and Trap Hole stayed in the backrow. The core recorded a direct attack by Mechanicalchaser in both cases. It dealt zero damage with Waboku and 1,850 damage when Player 1 passed.
- The JSON trace records both cases, their installed Lua script names, legal responses, chain order, resulting zones, and damage. The fixture ends at the start of turn 4, after checking the board with the core. It does not cover generic multi-card selections, optional effect prompts, or activation strategy.

## Next engine work

### Beatdown self-play

- The first Beatdown policy scores engine-offered summons, sets, position changes, attacks, targets, phase transitions, and single tributes. It uses a shared numeric position evaluation and winning-position classification. The match adapter supplies only the acting player's hand, both players' LP, visible monsters, masked face-down slots, and the opponent's hand count. An automated regression check swaps hidden opponent card identities and confirms the observation, offered choices, and scores stay identical.
- The default suite uses three 40-card early Normal Monster decks and includes Summoned Skull as a single-tribute option against defensive walls. It runs five matches, including mirrored starting seats for non-mirror pairings. Three shuffle seeds completed 15 matches with zero rejected responses, hangs, or unsupported prompts. The default seed produced three LP-depletion wins and two deck-outs, and two independent default runs produced byte-identical traces.
- The default suite exercised setting, targeted attacks, single-tribute summons, tribute selection, and discards. These are same-policy matches. They establish engine and policy coverage but provide no independent measure of strategy strength. The self-play policy covers Normal Monsters through level 6. Spell and trap effects remain in the scripted fixture, where activation and chaining are explicitly asserted.

### Playable Windows prototype

- `Launch Simulator.vbs` starts the workspace-local Godot 4.7.2 runtime and Godot starts the x86 Python engine worker. The verified Win64 Godot ZIP SHA-512 is `83decd58fdf67b9d657958a1ae6bf1929c20785315a81effe245874cdc57acb709bf868e00778a96984338c1b29dafdb453c6847747694621c6ecf5da2259993`. Godot and the worker communicate only over a per-run authenticated loopback connection. The renderer receives player-scoped state and engine-provided choices. Shuffled deck order and opposing private identities stay in the worker. [Godot 4.7.2 release](https://github.com/godotengine/godot-builds/releases/tag/4.7.2-stable)
- The prototype offers three preset 40-card Normal Monster decks, a human seat that goes first, the Beatdown opponent, a card inspector with installed art, a visible phase and LP display, Graveyard browsing, a duel result, and rematches. The rendered Windows check was driven through the same controls used by the player. EDOPro card data and art are read from the installation.

The next AI work is to add effect-aware choices and scenarios that exercise position changes and attack sequencing. The prototype uses the three preset Normal Monster decks. The headless catalog covers standard, Rush, unofficial, and prerelease metadata present in the bundled and configured update databases. User expansions, ID remapping on deck import, and Omega-specific scripts remain unverified. The live card data remains subject to EDOPro updates.

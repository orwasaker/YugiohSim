# Yu-Gi-Oh! Simulator

## Play the prototype

Open the `C:\YugiohSim` folder and double-click **Launch Simulator.vbs**. Pick a deck for each side and click **Start Duel**. Use the phase sidebar for **Battle**, **Main 2**, or **End** when the button is available. Hover over a card to see its available action. Right-click to cycle through its actions, then left-click to confirm. In battle, click a monster with a sword to attack. Its sword turns toward your cursor while you choose a highlighted target, then strikes across the board. After a hit, the damage digits bounce into view, pause, and tick down in sync with the LP meter. Destroyed cards disappear in a burst. For a Tribute Summon, click the required highlighted monsters. Each tribute flashes into the Graveyard before the new monster lands. Click a Graveyard pile to browse its cards. The result screen offers **Rematch** and **Deck Menu**.

Monster placement starts on **Automatic**, filling your first available zone from the left and the opponent's from the right. Use **Options → Monster placement → Manual** to choose your own zones.

**Debug Mode** sits next to **Options** and starts off in each new duel. When you can act on your turn, click your Deck or Graveyard and choose a card to move it to your hand. Your coin tosses ask for a forced result before they animate. Debug Mode lifts soft and shared once-per-turn activation limits declared through the engine and allows extra Normal Summons or Sets. Costs, targets, available zones, and restrictions coded separately in card scripts still apply.

Hover over a monster in your hand to lift it and see its available **Summon!** or **Set!!** action near the cursor. Right-click the card to switch when both actions are legal, then left-click to confirm. The badges use transparent cutouts of the supplied screenshots.

Cards slide from the deck into the hand and from the hand onto the field when summoned or set. Use **Options → Sword animation speed** to adjust the lunge from 0.50× to 1.50×. The midpoint uses the original timing.

Use **Options → Game speed** to adjust overall duel pacing from 100% to 500%. The setting is saved and combines with the individual sword, hand, and phase speed settings.

The local art in `.reference\k\duel` supplies the sword and its shortened impact frame, summon and tribute rings, Life Point meters, phase icons and banners, and the metallic playing field. The full bitmap fills the duel area, with the hands on its upper and lower edges. In a duel, **Deck Menu** and **Options** sit in the left sidebar. The simulator reads these bitmaps in place and falls back to its own visuals if they are absent.

The duel reads sound effects from `.reference\internal`. Between turns the End Phase animation gives way to a one-second turn banner with the turn-change sound. Card movement and flips, tributes, battle hits and destruction, and LP changes have their own cues.

The prototype plays a complete offline duel against the Beatdown AI using three included 40-card decks. Each includes Dark Magician for two-tribute summons and the Flip Effect Monsters Hane-Hane and Man-Eater Bug. When a Flip effect activates, click one of the highlighted legal targets. The simulator uses the card descriptions and scripts installed with EDOPro. Card images in `.reference/tcg_cards`, named by passcode, take priority over installed EDOPro images. Summoned Skull uses the supplied original TCG illustration. The menus and duel require no downloads or terminal commands to play.

The local TCG overrides for Barrel Dragon and Monster Reborn come from the verified alternate scans `81480461.jpg` and `83764719.jpg` in the EDOPro installation. Premature Burial uses the SD1-EN013 print sourced from Total Cards. [Barrel Dragon](https://www.db.yugioh-card.com/yugiohdb/card_search.action?cid=4749&ope=2&request_locale=en) · [Monster Reborn](https://www.db.yugioh-card.com/yugiohdb/card_search.action?cid=4842&ope=2&request_locale=en) · [Premature Burial print](https://totalcards.net/products/yu-gi-oh-structure-deck-dragon-s-roar-premature-burial-common-sd1-en013)

Both players open with five cards. The starting player draws during the first Draw Phase, then plays their turn without a Battle Phase.

Each of the three Beatdown decks includes three copies of Pot of Greed. Hover over it to activate it and draw two cards, or right-click to switch to Set.

**Yugi • Set #1** is the original 40-card `cpu01.ydc` list, including one Pot of Greed. It is available in **Your Deck**. Choose one of the Beatdown lists for the opponent.

Hover over an eligible monster to see **Attack**, **Attack Position**, **Defense Position**, or **Flip Summon**. With Debug Mode off, click your Deck once to show **Surrender**, then click it again to open the confirmation. Moving away from the Deck clears the offer.

Vanguard includes three copies of **The Fiend Megacyber**. When the opponent controls at least two more monsters than you and you have an open Monster Zone, hover over Megacyber to see its Special Summon badge. Right-click to switch positions, then left-click to confirm. Hands overlap from the sixth card onward.

## Developer checks

The simulator uses Godot 4.7.2 and a workspace-local x86 Python worker that loads the installed Project Ignis engine. Python reads EDOPro's SQLite card data and Lua scripts in place. Godot sends commands through a loopback-only connection. The launcher keeps temporary data and logs in the workspace.

### Windows launcher and UI check

```powershell
cscript.exe //NoLogo ".\Launch Simulator.vbs" /check
```

This opens the real Godot window with its output muted, drives the in-game controls through a full duel and rematch, captures screenshots, and exits. The renderer log is in `logs\godot.log`. The screenshot names start with `prototype-`.

Use `/specialcheck` in place of `/check` to run the shorter muted Vanguard fixture. It checks Megacyber’s four-option right-click cycle, the Special Summon sound cue, and the animation into face-up Defense Position.

### Field Spell rules

In **Options → Field Spell rules (next duel)**, Classic (default) permits only one active Field Spell across both players. Activating a replacement uses the native engine's historical single-field flag. Modern permits one Field Spell per player. This setting is saved and takes effect at the next duel or rematch; the AI observes the same rule as the core. Other duel flags are unchanged. New AI simulation batches also default to Classic; use `--modern-field-spells` for the previous two-field behavior. Archived pre-option batches retain their historical rules when replayed.

### Field Spell graphics

Vanguard includes one Geartown and one A Legendary Ocean. Existing artwork pairs such as Yami load from `.reference/k/duel/field`. The simulator prepares missing pairs in the background at duel setup. Each missing background or title is resolved separately in this order: original, custom, saved generated asset. The game continues on its normal board if a background is unavailable.

The optional utility uses the same renderer as the game. Run it without `--card` for a catalog scan. The commands below show how to select individual cards or regenerate one.

```powershell
& .\.runtime\python-x86\tools\python.exe -B .\field_spell_assets.py --card 37694547 --card 295517
& .\.runtime\python-x86\tools\python.exe -B .\field_spell_assets.py --card 37694547 --regenerate --title-only
```

Under `game/assets/field_spells`, use `custom/fie_ID.bmp` for a hand-made background and `custom/fie_ID_fe.bmp` for a title with BMP alpha or pure-green transparency. Generated titles use BMP alpha for smooth edges. The corresponding `generated` files are reusable and can be manually replaced. Explicit regeneration only replaces generated files, and skips slots with valid original or custom assets.

To supply standalone art, place `ID.png`, `ID.jpg`, `ID.webp`, or `ID.bmp` in `artwork`. Otherwise, the renderer crops the installed card image. Optional `custom/ID.json` supports `artwork_rect` as normalized `[x, y, width, height]`, `scale`, `offset_x`, `offset_y`, `brightness`, `saturation`, `contrast`, `scanline_intensity`, `scanline_spacing`, and `opacity`. Title settings include `font`, `font_weight`, `primary`, `secondary`, `shadow`, `highlight`, and `outline`. Custom Field Spells use the same lookup once their metadata is available to the simulator.

### Engine smoke test

1. Open PowerShell and switch to the simulator workspace.

   ```powershell
   Set-Location C:\YugiohSim
   ```

2. Run the smoke test with the workspace-local 32-bit Python.

   ```powershell
   & .\.runtime\python-x86\tools\python.exe -B .\engine_test.py --trace .\logs\engine-smoke.json
   ```

   The default installation is `C:\Games\ProjectIgnis`. To point to another copy of the same resources, pass `--install 'D:\Path\To\ProjectIgnis'`. The test checks the DLL hash before loading it. An EDOPro update that replaces the DLL requires revalidating the new binary.

3. A passing run reports API 11.0, three modern scripts initialized, and a Player 0 win in five turns. The JSON trace records the deck order, seeds, engine prompts and responses, damage, result, and missing script filenames. The worker has a 60-second process timeout.

The test uses Python's standard library. The workspace-local Python came from the official 32-bit CPython 3.13.17 NuGet package. If recreating the workspace, unpack that package under `.runtime\python-x86` so that its interpreter is at `.runtime\python-x86\tools\python.exe`. [CPython package](https://www.nuget.org/packages/pythonx86/3.13.17)

### Spell and trap fixture

From the same PowerShell session, run:

```powershell
& .\.runtime\python-x86\tools\python.exe -B .\engine_test.py --scenario effects --trace .\logs\engine-effects.json
```

The fixture runs two cases from the same deck orders. Mystical Space Typhoon targets one of two face-down cards. The chained Waboku resolves first and prevents 1,850 battle damage even after Typhoon destroys it. Passing on the chain allows the full damage. Both cases assert that the other set card stays on the field and stop at the start of turn 4.

### Beatdown self-play

```powershell
& .\.runtime\python-x86\tools\python.exe -B .\engine_test.py --scenario beatdown --trace .\logs\beatdown.json
```

This plays five AI-vs-AI matches with early Normal Monster decks. Use `--seed 20261129` to vary the deck orders. Each paired matchup keeps the same shuffled deck order when the starting player switches. The optional trace includes the acting player's observation, offered choices, score contributions, response bytes, and result. Routine chain passes are counted without an individual decision entry.

Run the policy and visibility regression tests with:

```powershell
& .\.runtime\python-x86\tools\python.exe -B -m unittest discover -s tests -v
```

[Engine inventory and compatibility report](ENGINE_STATUS.md)


### Headless AI simulation (current playable AI)

Double-click **Launch AI Simulation.bat**. Choose each deck, duel count and worker count. Alternating starters and detailed predictions are always enabled; new interactive batches use a random seed. It uses the same workspace x86 Python and Project Ignis installation as the normal game, without opening Godot. Default: 100 duels, Kaiba Original vs random built-in decks, up to four workers. Start with 10 to validate your local installation and measure speed. Each native duel runs in its own child process; crashes, timeouts and turn limits are reported separately and never counted as losses.

The completed batch writes a ZIP under `logs/ai-simulation`, including both AI decision logs, exact deck orders, results, errors, review candidates, and the reproducible `jobs.json` manifest. New batches assign a unique 64-bit seed to every duel and alternate starting players independently of the seed. A 100-duel mirror batch therefore has 100 independently randomized starting scenarios, rather than 50 repeated pairs. The batch seed reproducibly generates the job list, including any randomly selected decks. Replaying a saved ZIP or jobs.json retains the exact original jobs and seeds, including older paired-seed batches. A source fingerprint identifies the code version. The review flags are heuristics, not confirmed blunders. The temporary unpacked folder is removed only after the ZIP is successfully written and verified. Replay accepts the ZIP directly.

PowerShell examples (from the workspace):

```powershell
& .\.runtime\python-x86\tools\python.exe -B .\ai_simulation.py --duels 10 --player1 kaiba_gensaku --player2 kaiba_fusion --seed 123 --workers 4
& .\.runtime\python-x86\tools\python.exe -B .\ai_simulation.py --jobs .\logs\ai-simulation\batch_NAME.zip --workers 4
& .\.runtime\python-x86\tools\python.exe -B .\ai_simulation.py --duels 20 --player1 kaiba_gensaku --player2 kaiba_gensaku --policy2 beatdown
```

If Windows temporarily locks a result or summary file, the runner retries atomic replacement. Intermediate summary failures no longer stop the batch. To package a stopped batch without rerunning it, first ensure its simulation has exited, then use (from the workspace):

```powershell
& '.\Launch AI Simulation.bat' --recover '.\logs\ai-simulation\batch_NAME'
```

Recovery reads the original manifest and each persisted duel result, preserves the original fingerprint, and explicitly marks missing results as incomplete. A verified ZIP remains valid even if Windows temporarily prevents removal of its working directory.

The optional `beatdown` policy is the existing simple scorer, not an archived revision of the predictive AI. For before/after revision testing, retain the first batch and rerun its jobs manifest after pulling the update; direct cross-revision head-to-head would require archiving/loading both policy versions separately. Imported decks are embedded in the manifest for replay. Use `--install` for a non-default EDOPro path, `--timeout` for the per-duel process limit, and `--max-turns` for a turn cutoff. The detailed logs use the normal decision logger, so routine forced passes, placements and existing special-case automatic responses are omitted as in the playable game.


### Card Artwork

Anime and manga cards use [Yugipedia](https://yugipedia.com/wiki/Yugipedia:Image_policy) for automatic artwork. The simulator looks for the matching variant and prefers its English card face, with Japanese as a fallback. The editor continues to display the installed English effect text. If no matching face or local artwork is available, the artwork area is blank. Right-click a card in the editor and select **Reject Artwork** to blank an unwanted import or **Restore Artwork** to show it again.

When a card is viewed, the simulator checks for a locally cached full-size image. If the current image is missing or smaller than 600 × 850, it can fetch a larger image by passcode from [YGOPRODeck](https://ygoprodeck.com/api-guide/). Downloads run in the background and are stored in the simulator's user data. The local image stays visible while waiting, and custom artwork selections take precedence. Duel play works offline.

To import full card scans, choose **Card Artwork → Open HD Image Folder** and copy your scans into `card_images` using the card passcode as the filename, for example `71398055.png`. Use lowercase `.jpg`, `.png`, `.webp`, or `.bmp`. The simulator uses these scans automatically for the matching passcode in the deck editor and duels. An explicit artwork choice takes precedence. Restart the simulator after replacing an already loaded image with a file of the same name.

From the main deck-selection menu, open **Card Artwork**, search for a card, preview its locally available images with Previous/Next or the dropdown, then select **Use this artwork**. The choice is saved for that card across all built-in and imported decks, regardless of alternate passcode. Select **Automatic (prefer HD import)** to remove an explicit override. The gallery discovers scans in `card_images`, `.reference/tcg_cards`, and the installed EDOPro `pics` directory. It groups alternate printings by card and skips byte-identical images.

### Deck folders

The main menu reads the recursive `decks/` library. Shipped Kaiba, Yugi and diagnostic decks are ordinary JSON files in `decks/Kaiba/`, `decks/Yugi/` and `decks/Test/`. Move a file to any nested folder, then click Refresh Decks, return to the deck menu, or restart to see the new location. The three generated training fixtures remain under Training. Each file has a stable ID, display name, description, kind, and Main/Extra/Side passcode lists. The deck ID is not derived from its path. New YDKE imports are individual JSON files at the root of `decks/` and may be moved manually. Old imported_decks.json libraries are migrated once without deleting the original backup. The eight Yugi YDC files were converted using the chaos-rift Konami ID/passcode mapping; Dian Keto uses its printed passcode 84257639. No cards were substituted. The headless simulator lists folder paths alongside flat deck IDs and supports all these decks.

**WC 2004** keeps opponent records, win streaks and a separate Trunk in `wc2004.sqlite3` in the simulator's local profile. Each mode win earns one booster choice, including wins already in your record. Locked opponents show their requirements on hover. The mode includes the seven packs needed for duelist progression. Pack lists use the WC 2004 card IDs, and the simulator samples the starter Trunk and pack rewards with its own random draw. [Opponent requirements](https://yugipedia.com/wiki/Yu-Gi-Oh%21_World_Championship_Tournament_2004_Opponents) · [Booster pack lists](https://yugipedia.com/wiki/Portal:Yu-Gi-Oh!_World_Championship_Tournament_2004_sets) · [Permanent unlocks](https://gamefaqs.gamespot.com/gba/919562-yu-gi-oh-world-championship-tournament-2004/cheats/)


### Yugi rule-driven pilots

Yugi Sets #1–#4, J and JJ share the opt-in rule-driven early-era pilot instead of
the generic multi-action planner. Set #4 normally plays for battle victory
while retaining its Exodia pieces. In single-player with the current AI,
the Set #4 CPU has a seeded, intentionally biased initial deck shuffle:
75% of seeds place one randomly selected piece in each of the top-first
draw ranges 1–5, 6–8, 9–11, 12–14 and 15–18. The other 25% use the normal
shuffle. No cards are added and mid-duel draws/shuffles are unchanged.
Human decks and headless self-play benchmarks use the ordinary shuffle.

Set J adds shared damage prevention, simple LP spells, attack locks and
own Field Spell replacement. Weak ordinary attackers (600 ATK or less)
are still developed normally above 2500 LP; at or below 2500 LP the
pilot avoids exposing them in attack position except for immediate wins.

Set JJ reuses Set J. All playable and headless simulation AI profiles
share final preferences for equivalent unspent removal targets, defensive
Normal Monster sets and redundant Two-Pronged Attack placements.

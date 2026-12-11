# Medieval II bridge — Stage 1 prototype

This branch implements the simulator end of the local offline connection. It does NOT patch Medieval II or automate its console yet; the current modded executable and battle-screen adapter are not available. The first test deliberately uses the native console manually.

1. Leave Medieval II on the battle deployment screen (not the siege equipment screen). Double-click `Launch Medieval Bridge.bat` and enter A for attacker or D for defender. No hotkey is required.
2. Open or switch to the simulator manually. Open the deck menu, choose either deck freely, and start a duel. The pending-battle notice appears when the menu renders after the request exists. A draw produces no final result and keeps the battle pending; press Rematch. Surrender is a loss.
3. The bridge prints the appropriate `auto_win attacker` or `auto_win defender` command for the final outcome.
4. Return to the same pending battle in Medieval II, enter that command using its console, and click Auto-resolve. Mark the link consumed in the bridge only after resolving the battle.

Optional arguments: `--side attacker` or `--side defender` bypass the prompt. `--hotkey` enables the experimental Alt+Y and window-switching mode; it is not needed for this test. A resumed request does not automatically focus a game or assume that a new battle is the old one.

The files are local to `<simulator workspace>/.runtime/appdata/YugiohSimBridge`. Each battle has a unique ID and the final result is published via atomic rename. Restarting the bridge retains the request. To explicitly cancel, run `Launch Medieval Bridge.bat --cancel`. Never reuse a pending request for a different battle. Ordinary duels without a request do not write battle results.

Python checks: `python -m unittest discover -s tests -p test_medieval_bridge.py`. Godot/Windows and native Medieval II integration still need local testing. No odds, siege bonuses, casualty overrides or native UI modifications in this stage.

## Engine-side diagnostics (revision 2)
Close and restart the simulator after pulling this revision so the Python worker loads the new code. The bridge now receives STARTED only after the actual duel engine creates a duel, DRAW on a draw, ABANDONED on exit to menu or engine failure, and WIN/LOSS directly from the engine snapshot (not the result UI). The launcher prints the common folder and battle ID. Choose N if offered to replace a stale test request. If no STARTED appears, check the most recent logs/duel-*.log for the bridge folder or "Duel started without a pending Medieval bridge request". A rematch after a draw remains linked. No changes to native Medieval II yet.

## Shared-directory fix (revision 3)
The VBS launcher replaces LOCALAPPDATA and APPDATA in the simulator process tree. The old BAT used the real Windows LOCALAPPDATA, which prevented the two processes from seeing the same request. Both now import the same workspace-relative path function. Restart both programs after updating. Old requests under the Windows profile are not migrated; create a fresh request in the new shared directory. The optional window-switching mode now also uses the actual VBS launcher filename.

## Stage 1B — visual Windows controller (experimental)
Default launcher now opens a controller menu. This does not patch medieval2.exe. It recognizes the real deployment UI from locally calibrated pixels, determines role if exactly one profile matches, opens/focuses the simulator, and uses normal keyboard/mouse input to submit the native auto_win command and click the native auto-resolve button. No network or process memory modifications.

One-time setup: run the BAT, choose option 2 (attacker) or 3 (defender). Open the actual battle deployment panel in Medieval II. Follow the seven F8 cursor marks described in the console: role-specific static marker (two corners), full battle panel (two corners), Auto-resolve center, OPEN console marker (two corners). Open the console yourself between the button and console marker. The first F8 is the first corner, not a separate start action. Beeps acknowledge marks. Close console afterward. Repeat for the other role, preferably using role markers that differ even when faction/general changes. If the screen has no role-specific label, this approach may need a different recognition method. Keep the same game resolution/layout and use windowed mode if capture is blank. Default console key is physical scan 0x29 (German ^ position). Option 7 changes it.

Option 6 is recognition-only; press F8 to check role without sending input or launching a duel. Option 1 starts the controller. Press F8 on a uniquely recognized deployment screen to link a battle. The bridge attempts to launch/focus the simulator. A new automatic request opens the menu if the simulator is idle or at a completed duel; it will not silently discard an unrelated active duel. Draws remain pending for rematch. On final outcome it attempts to restore the same game window, checks the original captured panel, opens and verifies the console, types the native command, rechecks the battle panel, then clicks the calibrated auto-resolve button. Confirm the result in the console before another battle. Failed checks stop with the outcome retained. F10 cancels waiting; never automatically retry a potentially submitted command.

This is untested on the actual Windows/Medieval II setup. It requires calibration because no verified deployment screen template or native UI hook is available. If Windows blocks focus, switch manually; if the console or battle panel verification fails, the printed command is available for manual use. Native fourth button, uncalibrated role detection and automatic result-screen confirmation are not implemented.

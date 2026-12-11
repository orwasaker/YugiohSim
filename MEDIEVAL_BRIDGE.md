# Medieval II bridge — Stage 1 prototype

This branch implements the simulator end of the local offline connection. It does NOT patch Medieval II or automate its console yet; the current modded executable and battle-screen adapter are not available. The first test deliberately uses the native console manually.

1. Leave Medieval II on the battle deployment screen (not the siege equipment screen). Double-click `Launch Medieval Bridge.bat` and enter A for attacker or D for defender. No hotkey is required.
2. Open or switch to the simulator manually. Open the deck menu, choose either deck freely, and start a duel. The pending-battle notice appears when the menu renders after the request exists. A draw produces no final result and keeps the battle pending; press Rematch. Surrender is a loss.
3. The bridge prints the appropriate `auto_win attacker` or `auto_win defender` command for the final outcome.
4. Return to the same pending battle in Medieval II, enter that command using its console, and click Auto-resolve. Mark the link consumed in the bridge only after resolving the battle.

Optional arguments: `--side attacker` or `--side defender` bypass the prompt. `--hotkey` enables the experimental Alt+Y and window-switching mode; it is not needed for this test. A resumed request does not automatically focus a game or assume that a new battle is the old one.

The files are local to `%LOCALAPPDATA%/YugiohSimBridge`. Each battle has a unique ID and the final result is published via atomic rename. Restarting the bridge retains the request. To explicitly cancel, run `Launch Medieval Bridge.bat --cancel`. Never reuse a pending request for a different battle. Ordinary duels without a request do not write battle results.

Python checks: `python -m unittest discover -s tests -p test_medieval_bridge.py`. Godot/Windows and native Medieval II integration still need local testing. No odds, siege bonuses, casualty overrides or native UI modifications in this stage.

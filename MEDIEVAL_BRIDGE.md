# Medieval II bridge — Stage 1 prototype

This branch implements the simulator end of the local offline connection. It does NOT patch Medieval II or automate its console yet; the current modded executable and battle-screen adapter are not available. The first test deliberately uses the native console manually.

1. Double-click `Launch Medieval Bridge.bat` (once per battle in this prototype). Switch to Medieval II and press **Alt+Y** on the pre-battle screen. Select Yes for attacker, No for defender. Cancel leaves the battle unchanged.
2. The bridge attempts to focus the simulator or launch it using the existing local VBS launcher. If Windows blocks focus, switch manually. Open the deck menu, choose either deck freely, and start a duel. The pending-battle notice appears when the menu renders after the request exists. A draw produces no final result and keeps the battle pending; press Rematch. Surrender is a loss.
3. The bridge prints the appropriate `auto_win attacker` or `auto_win defender` command for the final outcome.
4. The bridge attempts to restore the original Medieval II window and displays the command. Return to the same pending battle in Medieval II, enter that command using its console, and click Auto-resolve. Mark the link consumed in the bridge only after resolving the battle.

Manual fallback: `Launch Medieval Bridge.bat --side attacker` or `--side defender`. A resumed request does not automatically focus a game or assume that a new battle is the old one.

The files are local to `%LOCALAPPDATA%/YugiohSimBridge`. Each battle has a unique ID and the final result is published via atomic rename. Restarting the bridge retains the request. To explicitly cancel, run `Launch Medieval Bridge.bat --cancel`. Never reuse a pending request for a different battle. Ordinary duels without a request do not write battle results.

Python checks: `python -m unittest discover -s tests -p test_medieval_bridge.py`. Godot/Windows and native Medieval II integration still need local testing. No odds, siege bonuses, casualty overrides or native UI modifications in this stage.

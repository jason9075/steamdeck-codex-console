# Steam Deck Codex Console

Run the Codex CLI in fullscreen Konsole on SteamOS and control it from Decky's Quick Access panel. The **Codex Controls** panel includes voice and session actions. **Status** runs Codex's `/status` and leaves the output in the terminal.

## Set up

Install [Codex CLI](https://developers.openai.com/codex/cli), Konsole, Python 3, Node.js with npm, and [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader). Sign into Codex locally.

From the checkout, create the Python environment and build the plugin.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cd decky/codex-voice
npm ci
npm run package
```

In Decky Developer Mode, install `decky/codex-voice/out/codex-controls.zip`. In SteamOS Desktop Mode, add `steam-codex.sh` from the checkout as a Non-Steam Game. Use it as a native Linux shortcut and start it in Gaming Mode. Optional Steam launch options can set the working directory with `STEAMDECK_CU_CODEX_DIR="/path/to/project" %command%`.

## Show status

Open **Quick Access → Decky → Codex Controls → Session → Status** and close Quick Access to see the output. Session buttons require one bridged Codex terminal, voice off, and an empty prompt. Voice controls depend on voice support in your Codex CLI. The terminal bridge and Decky backend use a local Unix socket; session status stays in Codex's terminal.

Choose **Session → Resume** to open the `/resume` picker. Close Quick Access and select a saved conversation in Codex.

After updating the plugin or bridge, reopen the Codex shortcut once the current session is ready to close.

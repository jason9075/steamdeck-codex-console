# Steam Deck Codex Console

Run the Codex CLI in fullscreen Konsole on SteamOS and control it from Decky's Quick Access panel. The **Codex Controls** panel includes voice and session actions. **Status** runs Codex's `/status` and leaves the output in the terminal.

## Set up

Codex Controls is not in the Decky Plugin Store. It is distributed as a GitHub release.

Install [Codex CLI](https://developers.openai.com/codex/cli), Konsole, Python 3, and [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader). Sign into Codex locally.

### 1. Install the Decky plugin

In Decky, open **Settings → General** and turn on **Developer mode**. Then open **Settings → Developer → Install Plugin from URL** and enter:

```
https://github.com/jason9075/steamdeck-codex-console/releases/latest/download/codex-controls.zip
```

### 2. Install the Codex launcher

In SteamOS Desktop Mode, clone this repository and create the Python environment:

```sh
git clone https://github.com/jason9075/steamdeck-codex-console.git
cd steamdeck-codex-console
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Add `steam-codex.sh` from the checkout to Steam as a Non-Steam Game. Use it as a native Linux shortcut and start it in Gaming Mode. Optional Steam launch options can set the working directory with `STEAMDECK_CU_CODEX_DIR="/path/to/project" %command%`.

### Build the plugin from source

With Node.js and npm installed:

```sh
cd decky/codex-voice
npm ci
npm run package
```

Install `decky/codex-voice/out/codex-controls.zip` with **Settings → Developer → Install Plugin from ZIP File**.

## Show status

Open **Quick Access → Decky → Codex Controls → Session → Status** and close Quick Access to see the output. Session buttons require one bridged Codex terminal, voice off, and an empty prompt. Voice controls depend on voice support in your Codex CLI. The terminal bridge and Decky backend use a local Unix socket; session status stays in Codex's terminal.

Choose **Session → Resume** to open the `/resume` picker. Close Quick Access and select a saved conversation in Codex.

After updating the plugin or bridge, reopen the Codex shortcut once the current session is ready to close.

## Release

GitHub Actions builds the plugin on every pull request and push to `main`. To publish a release, bump `version` in `decky/codex-voice/package.json`, merge it, then push a matching tag:

```sh
git tag v0.4.0
git push origin v0.4.0
```

The workflow checks that the tag matches the version, builds `codex-controls.zip` and publishes the GitHub release.

## Compatibility

The bridge reads Codex's terminal screen and uses its voice shortcut (F8). A Codex CLI update that changes the prompt text or the voice status line can break the controls until the bridge is updated.

## License

[MIT](LICENSE)

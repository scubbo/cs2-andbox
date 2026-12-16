# Quick Start

Use this guide to run a Counter-Strike 2 (CS2) dedicated server in a Vercel Sandbox. Players connect over Steam Datagram Relay (SDR), Valve's relay network for multiplayer games.

## Prerequisites

Make sure that you have the following before you start:

- A paid Vercel Pro or Enterprise team and project. Hobby plans and Pro trials do not support a 100 GiB persistent Drive.
- The Vercel CLI (version `68.6.0` or newer), signed in with `vercel login`. Run `npm i -g vercel@latest` if `vercel drives --help` returns an error.
- Bash and Python 3 on your local computer.
- A Steam account that can create a Game Server Login Token (not banned or limited, with a linked phone number).
- Counter-Strike 2 installed in Steam on the computer that will join the server.

## 1. Create a Steam server token

A Game Server Login Token (GSLT) authenticates your dedicated server with Steam so players can connect over the internet instead of LAN only.

1. Open Valve's [Steam Game Server Account Management](https://steamcommunity.com/dev/managegameservers) page and sign in to Steam.
2. In the "App ID of the base game" field, enter `730`.
3. In the "Memo" field, enter a label such as `vercel-sandbox-cs2`.
4. Select `Create`. Steam generates a 32-character hexadecimal login token.
5. Save the token on line 1 of a private file outside this repository, with owner-only permissions:

```bash
install -m 600 /dev/null ~/.cs2-steam-token
cat > ~/.cs2-steam-token
```

Paste the 32-character token, press Enter, and press `Ctrl+D`.

Do not commit the token file or share the token with players. Players need only the separate join password printed in step 6.

## 2. Set your team and project

Set your Vercel team slug and project name once in your terminal so you can copy and paste the commands below. All four scripts also read `VERCEL_TEAM` and `VERCEL_PROJECT` directly if you omit `--team` and `--project`.

```bash
export VERCEL_TEAM="your-team-slug"
export VERCEL_PROJECT="your-project-name"
```

Run all commands below from the root of this repository.

## 3. Create the Sandbox

Run `setup-sandbox.sh` to create a 100 GiB persistent Drive (`cs2-steam`) and a 2-vCPU Sandbox (`cs2-relay-test`) in `iad1`:

```bash
./scripts/setup-sandbox.sh --team "$VERCEL_TEAM" --project "$VERCEL_PROJECT"
```

To use a different region, Sandbox name, or timeout, pass `--region`, `--sandbox`, or `--timeout`. See [`scripts/README.md`](scripts/README.md#setup-sandboxsh) for all flags.

## 4. Install CS2 and configure the relay

Run `install-cs2.sh` to install the 32-bit Steam runtime libraries, download SteamCMD and CS2 onto the persistent Drive, and enable Steam Datagram Relay:

```bash
./scripts/install-cs2.sh --team "$VERCEL_TEAM" --project "$VERCEL_PROJECT"
```

The first installation downloads about 71 GB. Wait for `CS2 installation and relay configuration complete.`

If your terminal disconnects during the download, do not run `install-cs2.sh` again. Run the `vercel sandbox commands logs` command from the output to reattach.

## 5. Start the CS2 server

Start the server with your private Steam token file:

```bash
./scripts/start-server.sh \
  --team "$VERCEL_TEAM" \
  --project "$VERCEL_PROJECT" \
  --token-file ~/.cs2-steam-token
```

The script generates a random join password once in `/mnt/cs2/server/game/csgo/cfg/relay_test.cfg` and streams the startup logs. Wait until you see these three milestones in the output:

- `AuthStatus ... OK` (Steam accepted your server token)
- `SDR RelayNetworkStatus: avail=OK config=OK anyrelay=OK` (Steam Datagram Relay is ready)
- `ss_active` (Dust II loaded and the server accepts players)

Press `Ctrl+C` to leave the log stream. The CS2 server keeps running in the Sandbox.

## 6. Print the connection commands

In a terminal on your admin computer, run `connection-info.sh`:

```bash
./scripts/connection-info.sh --team "$VERCEL_TEAM" --project "$VERCEL_PROJECT"
```

The script prints the active map, server version, and the exact console commands to run in CS2:

```text
Map: de_dust2
Version: 1.42.0.1

In the CS2 developer console, run:
password "YOUR_JOIN_PASSWORD"
connect "[YOUR_SERVER_STEAM_ID64]:0"
```

If you are sharing your screen or running a demo, pass `--no-password` to omit the `password` line.

## 7. Join from Counter-Strike 2

1. Open CS2 in Steam.
2. Open Settings -> Game and set "Enable Developer Console" to "Yes".
3. Press the backtick key (`` ` ``) to open the developer console.
4. Run the `password` command from step 6.
5. Run the `connect` command from step 6. Keep the square brackets and `:0`.

Enter the password even if Steam does not show a lock icon. Always use the full numeric Steam ID from `connection-info.sh`, not the Sandbox URL or the short `[G:...]` format.

## 8. Manage or stop the Sandbox

The default Sandbox session lasts four hours from when the Sandbox starts. To add an hour before it expires, run:

```bash
vercel sandbox extend --scope "$VERCEL_TEAM" --project "$VERCEL_PROJECT" cs2-relay-test 1h
```

When you finish playing, stop the Sandbox:

```bash
vercel sandbox stop --scope "$VERCEL_TEAM" --project "$VERCEL_PROJECT" cs2-relay-test
```

Stopping the Sandbox ends the active match, but the persistent Drive keeps the CS2 files and join password. Drive storage charges continue while the Drive exists.

To play again later, run step 5 (`./scripts/start-server.sh`) directly. You do not need to re-run `setup-sandbox.sh` or `install-cs2.sh`. If Valve releases a CS2 update, run `./scripts/install-cs2.sh` again before starting the server. SteamCMD updates the files and the script reapplies the Steam Datagram Relay configuration.

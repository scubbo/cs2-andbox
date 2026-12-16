# Join the CS2 relay test from another machine

This test uses stock Vercel Sandbox in Northern Virginia. The `cs2-relay-test` Sandbox uses the `cs2-steam` Drive for game files and has no published ports. Only the player machine needs Steam and CS2. No VPN is needed for this test. The server starts with an anonymous Steam game-server account; whether that account accepts a remote relay join is part of the test.

## Before joining

The test is on the `vercel-sandbox-default-project` Vercel project in the `jacks-projects-886b90d6` scope. Use the Vercel CLI with an account that can access that project to check whether the session is still running:

```sh
vercel sandbox list --scope jacks-projects-886b90d6 --project vercel-sandbox-default-project --name-prefix cs2-relay-test
```

The detached launcher waits for SteamCMD to finish installing the game, then applies the relay settings and starts CS2. The first install is about 71 GB on disk. Wait until the server logs print `ServerSteamID` and show the `de_dust2` map is active. If they print an error instead, don't try to join yet. The log command follows the live output; press Ctrl+C to leave the log stream without stopping the server.

```sh
vercel sandbox commands logs --scope jacks-projects-886b90d6 --project vercel-sandbox-default-project cs2-relay-test cmd_83e6b2a397334b569b2e9b0c8b37
```

To check the installer separately, use `vercel sandbox commands logs --scope jacks-projects-886b90d6 --project vercel-sandbox-default-project cs2-relay-test cmd_c32fb8ec949b42b594c6db69aeae`. It should finish with `Success! App '730' fully installed.`

Retrieve the temporary join password through the authenticated Vercel CLI. Do not share the output in an issue, commit, or screenshot:

```sh
vercel sandbox read --scope jacks-projects-886b90d6 --project vercel-sandbox-default-project cs2-relay-test /mnt/cs2/server/game/csgo/cfg/relay_test.cfg
```

## Join and report the result

1. On another machine, sign in to Steam, update Counter-Strike 2, and open it.
2. In **Settings → Game**, enable **Enable Developer Console**, then open the console with the backtick key.
3. Enter `password "YOUR_JOIN_PASSWORD"`, using the value of the server's `sv_password` setting in the config above.
4. Use the server's Steam ID and gameplay relay port `:0` in the join command: `connect "SERVER_STEAM_ID:0"`. Keep the square brackets if the server prints a bracketed ID. Do not use the Sandbox name or URL as the address.
5. Report whether the map loaded and you could move or play a round. If it failed, send the exact connection error and the approximate time, without the password. If it worked, note the in-game ping and any stalls; a successful join does not by itself establish playability.

When testing is done, stop the Sandbox with `vercel sandbox stop --scope jacks-projects-886b90d6 --project vercel-sandbox-default-project cs2-relay-test`. The Drive persists separately and may still incur storage charges. See [the feasibility notes](feasibility.md) for why the test uses Steam Datagram Relay.

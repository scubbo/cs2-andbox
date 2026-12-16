# Counter-Strike 2 on stock Vercel Sandbox

Investigation dates: December 15–16, 2026. This is a feasibility record, not a deployment or an end-to-end test.

## Recommended approach

Run the Linux Counter-Strike 2 (CS2) dedicated server in a stock Vercel Sandbox on `amd64` (64-bit x86). Use Steam Datagram Relay (SDR), Valve's network for relaying game traffic, so players can join by Steam ID in the unmodified CS2 client. This design needs no public Sandbox port, separate relay VM, or player VPN. It is the leading hypothesis, not a verified deployment.

Vercel's [Daytona migration guide](https://vercel.com/kb/guide/migrate-from-daytona-to-vercel-sandbox) explicitly lists no Sandbox equivalent for raw TCP or UDP port forwarding. [Sandbox port URLs](https://vercel.com/docs/sandbox/examples/expose-a-port) serve HTTP and WebSocket traffic. Publishing the default CS2 gameplay port (`27015/udp`) as a Sandbox route would not let players join by IP and port. [Vercel Daemons](https://vercel.com/docs/daemons/migrate) accept no inbound traffic either and are out of scope. [Steam Support](https://help.steampowered.com/en/faqs/view/2EA8-4D75-DA21-31EB) distinguishes the UDP gameplay port from the TCP port for remote administration (RCON).

## What we verified

The probes used disposable, non-persistent stock Sandboxes in `iad1` (Northern Virginia), with the default outbound policy and no published ports.

| Check | Result | What it establishes |
| --- | --- | --- |
| Outbound UDP | A Python UDP socket sent a STUN binding request to [Cloudflare's public STUN endpoint](https://developers.cloudflare.com/realtime/turn/) at `stun.cloudflare.com:3478`. A matching 32-byte success reply came back in 2.1 ms. Exit code: 0. | A Sandbox can initiate UDP traffic and receive replies on this path. The measurement is not player latency or evidence that Valve's endpoints are reachable. |
| Steam connectivity | Installed the 32-bit libraries `lib32gcc-s1` and `lib32stdc++6`, bootstrapped [Valve's SteamCMD installer](https://developer.valvesoftware.com/wiki/SteamCMD), and ran `./steamcmd.sh +login anonymous +quit`. It printed `Connecting anonymously to Steam Public...OK`. Exit code: 0. | SteamCMD runs and can log into Steam anonymously. CS2 game-server registration and relay authentication remain untested. |
| Valve relay configuration | An HTTPS request to [Valve's relay configuration endpoint for app 730](https://api.steampowered.com/ISteamApps/GetSDRConfig/v1/?appid=730) returned revision `1797368902`, with 220 relays globally and four in Sterling, Virginia. Exit code: 0. | Stock Sandbox can fetch the live CS2 relay configuration, and Valve advertises relays near `iad1`. This does not test UDP to those relays or identify the route a match would use. |
| CPU and disk | The UDP probe reported `x86_64`, the `sse4_2` and `popcnt` CPU features, and 60.5 GiB free on the stock filesystem. | The test host has the expected architecture and CPU features, but the built-in disk is too small for a standard CS2 install. |

The [December 2026 Steam depot listing](https://steamdb.info/app/730/depots/) puts the Linux install at roughly 66 GiB, before update headroom. Plan to mount a 100 GiB [Vercel Drive](https://vercel.com/docs/sandbox/concepts/drives) in the same region as the Sandbox. [Drive limits](https://vercel.com/docs/drives/pricing) allow this on paid Pro and Enterprise, not Hobby or a Pro trial. The initial probes did not install the game. The follow-up uses a dedicated 100 GiB Drive and starts the server after SteamCMD finishes. See [the join test](join-test.md) for the live test instructions.

## Why the relay is plausible

[Valve's documentation](https://partner.steamgames.com/doc/features/multiplayer/steamdatagramrelay) describes a peer-to-peer relay path that uses a Steam identity, distinct from Valve's hosted dedicated-server mode that expects public UDP ingress. [5Stack's CS2 guide](https://docs.5stack.gg/servers/steam-relay) documents the peer-to-peer settings for the shipped server. In `game/csgo/gameinfo_branchspecific.gi`, the game-specific configuration file, preserve the existing contents and set:

- `"net_p2p_listen_dedicated" "1"` in `ConVars` to turn on the peer-to-peer listener.
- `"CreateListenSocketP2P" "2"` in `NetworkSystem` to enable the relay listener.

A [Steam community report](https://steamcommunity.com/discussions/forum/14/4333106230734291832/?ctp=2) describes joining with inbound ports closed. The client uses the `connect` console command with the server's Steam ID and `:0` for the gameplay virtual port, for example `connect "[A:1:123456789:12345]:0"`. This is evidence for console joins, not for community server browser discovery. SteamCMD updates may replace the game config; check both settings after an update.

## First end-to-end test

1. Create a 100 GiB Drive and mount it read-write in a stock `amd64` Sandbox in the same region. Start with 2 vCPUs and 4 GB RAM for a small test, not as a capacity claim.
2. Install Valve's CS2 app (`730`) with SteamCMD on the mounted Drive. Enable the relay settings and start the dedicated server with a private join password. Use an app `730` Game Server Login Token for remote joins; keep it out of source control and logs. The anonymous launch loaded Dust II and reached Valve's relays, but the server reported that connections were restricted to LAN. See the [Quick Start](quick-start.md) for authenticated startup.
3. Check that the server logs into Steam, initializes the relay, and reports its Steam ID. From a separate network, join from an unmodified CS2 client with no VPN and no published Sandbox port. Play a few rounds and record the route, latency, packet loss, and any disconnects. A Steam login alone is not a pass.
4. Restart the Sandbox session and confirm the install persists on the Drive. Check whether the Steam ID and join command change. [Sandbox session limits](https://vercel.com/docs/sandbox/pricing) are 45 minutes on Hobby and 24 hours on Pro or Enterprise; persisted files do not preserve a live match across a stop and resume.

If Steam relay joins fail, capture the server and client logs before changing the setup. If a normal `IP:port` join becomes a requirement, candidates are a [managed public UDP tunnel](https://playit.gg/docs) or a public host running a [reverse UDP tunnel over WebSocket](https://wstunnel.erebe.dev/docs.html). Both add an external relay; the WebSocket option can stall delivery while TCP retransmits lost data. Neither fallback was tested. A private VPN would require players to join that network, so it is not the preferred path.

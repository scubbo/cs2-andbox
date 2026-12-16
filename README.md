# CS2 on Vercel Sandbox

This repository runs a Counter-Strike 2 (CS2) dedicated server in a stock Vercel Sandbox. Game traffic travels over [Steam Datagram Relay (SDR)](https://partner.steamgames.com/doc/features/multiplayer/steamdatagramrelay), Valve's relay network for multiplayer games. Players join from an unmodified CS2 client with the server's numeric Steam ID. The setup needs no public Sandbox ports, separate relay server, or VPN.

A 100 GiB persistent Vercel Drive stores the 71 GB CS2 installation and join configuration across sessions. You need a Vercel Pro or Enterprise team and the Vercel CLI (version `68.6.0` or newer). You also need a Steam account that can create a Game Server Login Token (GSLT), which identifies your dedicated server to Steam.

## Repository guide

- [Quick Start](QUICK_START.md): Create a Steam token, deploy the server with the scripts, and join from CS2.
- [Scripts reference](scripts/README.md): Purpose, flags, and environment variables for each script in `scripts/`.
- [Feasibility notes](docs/feasibility.md): Technical background and test results for running CS2 over Steam Datagram Relay on Vercel Sandbox.

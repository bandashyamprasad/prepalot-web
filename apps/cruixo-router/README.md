# Cruixo's own route server

One free Oracle Arm machine in Hyderabad (2 cores, 12 GB) works out routes in India for Cruixo with [Valhalla](https://github.com/valhalla/valhalla) and OpenStreetMap data. Outside India, and whenever this machine does not answer, Cruixo asks the public servers.

- `cloud-init.yaml` is pasted once, when the machine is created. It installs Docker and a timer that fetches this folder every hour and runs `setup.sh`. So a change here reaches the machine within an hour, and nobody has to sign in to it.
- `setup.sh` keeps the firewall, the web front (Caddy) and the route server running.
- `build.sh` runs every Monday morning. It downloads the India map, builds it beside the old one, asks it for test routes, and only then swaps. If anything fails, the old map stays.
- `https://<address>/health` shows the map's date and how the last build went.

Requests are not logged anywhere on the machine, because a route shows where somebody is going. Only Cloudflare can reach it. There are no keys or passwords here.

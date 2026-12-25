# Cruixo's own route server

A small free machine at Oracle in Hyderabad works out routes in India for Cruixo with [Valhalla](https://github.com/valhalla/valhalla) and OpenStreetMap data. Outside India, and whenever this machine does not answer, Cruixo asks the public servers.

The heavy part, building the map, happens on GitHub every Monday morning, because the free machine has only 1 GB of memory. Building needs about 3 GB, answering about 200 MB.

- `.github/workflows/apps-cruixo-map.yml` downloads the India map, adds road surfaces (`surface.py`), builds the road network, asks it for test routes on a machine as small as the real one (`trial.sh`) and publishes it as a release. If any test route looks wrong, nothing is published and the old map stays.
- `.github/workflows/apps-cruixo-road-surface.yml` makes the list of paved and unpaved roads. Run it by hand about once a year.
- `india.lua` holds India's road rules, such as no motorcycles on expressways and no public cars on army roads. `india_test.py` checks the rules one by one and `places.py` checks them on real roads after every build. `TAGS.md` lists every road tag we use and what the map data can't tell us.
- `.github/workflows/apps-cruixo-router-check.yml` asks the machine for a route once a day. When it is down or its map is old, the run fails and GitHub sends a mail.
- `cloud-init.yaml` is given once, when the machine is created. It installs Docker and a timer that fetches this folder every 15 minutes and runs `setup.sh`. So a change here reaches the machine soon, and nobody has to sign in to it.
- `setup.sh` keeps the firewall, the web front (Caddy) and the route server running, and swaps in a new map when there is one. If the new map does not answer, it goes back to the old one.
- `https://<address>/health` shows which map is in use.

Requests are not logged anywhere on the machine, because a route shows where somebody is going. Only Cloudflare can reach it. There are no keys or passwords here.

Data: OpenStreetMap contributors (ODbL), through [Geofabrik](https://download.geofabrik.de/asia/india.html). Road surface: [HeiGIT, India: Road Surface Data](https://data.humdata.org/dataset/india-road-surface-data) (ODbL), worked out from Mapillary street photos. The finished map is under the ODbL too.

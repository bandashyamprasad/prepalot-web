# Cruixo's own route server

A small free machine at Oracle in Hyderabad works out routes in India for Cruixo with [Valhalla](https://github.com/valhalla/valhalla) and OpenStreetMap data. Outside India, and whenever this machine does not answer, Cruixo asks the public servers.

The heavy part, building the map, happens on GitHub every evening, because the free machine has only 1 GB of memory. Building needs about 3 GB, answering about 200 MB.

- `get-roads.sh` brings the roads up to date. OpenStreetMap data for India comes from Geofabrik, who renew it once a day. We keep our own copy and add only the day's changes, 1 to 6 MB, and fetch the whole 1.6 GB file once a month. When neither the roads nor our rules have changed, nothing is built.
- `.github/workflows/apps-cruixo-map.yml` takes those roads, adds road surfaces (`surface.py`), builds the road network, asks it for test routes on a machine as small as the real one (`trial.sh`) and publishes it as a release. If any test route looks wrong, or the network is more than 3% smaller than the last one, nothing is published and the old map stays. The last two maps are kept, older ones are deleted.
- `.github/workflows/apps-cruixo-road-surface.yml` makes the list of paved and unpaved roads. Run it by hand about once a year.
- `india.lua` holds India's road rules, such as no motorcycles on expressways and no public cars on army roads. `india_test.py` checks the rules one by one and `places.py` checks them on real roads after every build. `TAGS.md` lists every road tag we use and what the map data can't tell us.
- `.github/workflows/apps-cruixo-router-check.yml` asks the machine for a route once a day. When it is down or its map is old, the run fails and GitHub sends a mail.
- `cloud-init.yaml` is given once, when the machine is created. It installs Docker and a timer that fetches this folder every 15 minutes and runs `setup.sh`. So a change here reaches the machine soon, and nobody has to sign in to it.
- `setup.sh` keeps the firewall, the web front (Caddy) and the route server running, and swaps in a new map when there is one. It loads maps only between 1 and 4 AM in India, because answers are slow for about 10 minutes meanwhile. To load one at once, start the map workflow by hand with "now" ticked. If the new map does not answer, it goes back to the old one.
- `https://<address>/health` shows which map is in use and, as `roads`, the moment its road data is from. That is usually one to two days ago.

Requests are not logged anywhere on the machine, because a route shows where somebody is going. Only Cloudflare can reach it. There are no keys or passwords here.

Data: OpenStreetMap contributors (ODbL), through [Geofabrik](https://download.geofabrik.de/asia/india.html). Road surface: [HeiGIT, India: Road Surface Data](https://data.humdata.org/dataset/india-road-surface-data) (ODbL), worked out from Mapillary street photos. The finished map is under the ODbL too.

## The search for a bigger machine

Oracle often has no room for its free Arm machine (2 cores, 12 GB). The `a1` folder makes `cruixo-routes` ask for one about every five minutes (every 90 seconds was too often for Oracle), using `a1/seek.py`, each time in a different fault domain. When Oracle says too many requests it pauses for an hour or more and from then on asks half as often (never more often again, and at the slowest every half hour). It asks only for that size with a 47 GB disk, only while the free disk allowance has room, and after Oracle accepts one request it never asks again. When the machine is running it sends a mail and switches itself off. `https://<address>/a1` shows how it is going.

The machine signs in as itself, so there are no keys. In the Oracle console this needs:

- a Notifications topic named `a1-found` with an email subscription that has been confirmed
- a dynamic group `a1-seeker` whose only member is `cruixo-routes`
- a policy `a1-seeker` for that group, with these statements:

```
Allow dynamic-group a1-seeker to manage instance-family in tenancy where any {request.operation='LaunchInstance', request.operation='ListInstances', request.operation='ListImages', request.operation='ListVnicAttachments'}
Allow dynamic-group a1-seeker to use virtual-network-family in tenancy
Allow dynamic-group a1-seeker to use volume-family in tenancy
Allow dynamic-group a1-seeker to manage volume-family in tenancy where request.permission='VOLUME_CREATE'
Allow dynamic-group a1-seeker to read instance-images in tenancy
Allow dynamic-group a1-seeker to read app-catalog-listing in tenancy
Allow dynamic-group a1-seeker to inspect tenancies in tenancy
Allow dynamic-group a1-seeker to use ons-topics in tenancy
Allow dynamic-group a1-seeker to inspect ons-subscriptions in tenancy
```

The machine runs whatever is on the main branch here, so whoever can push to this repo can use that permission.

To switch it off: add an empty file `apps/cruixo-router/a1/OFF` (the machine stops within 15 minutes), or delete the policy `a1-seeker` in Oracle, which takes the permission away at once. Remove the `OFF` file to start again.

Checks: `python3 apps/cruixo-router/a1/test_seek.py`.

# What each road tag does in Cruixo's India map

Valhalla 3.9.3 reads the tags with its own `lua/graph.lua`. `india.lua` runs before it and changes what is wrong or missing for India. `india_test.py` checks the rules one by one, and `places.py` checks real places on every map before the server gets it. The counts are from 25 December 2026.

| Tag | What Valhalla does alone | What Cruixo does | When the tag is missing |
|---|---|---|---|
| `highway` (kind of road) | Used, with speeds for each kind | Same | A road without it is not a road |
| `motorway` | Open to motorcycles. 16,427 of 20,171 pieces in India say nothing about bikes | Closed to two-wheelers, bicycles and walkers, always. 25 pieces that say bikes may, most of them on the Hyderabad ORR, are not believed | Same |
| `motorroad` | Ignored in India | Closed to bikes when the name says expressway, outer ring or freeway. On other roads it is ignored, because mappers put it on NH44 and the Mumbai Delhi Highway where bikes are allowed | Open |
| `motorcycle`, `motorcar`, `bicycle`, `foot`, `motor_vehicle`, `vehicle`, `access` | Used, the more exact one wins | Same. `two_wheeler` and `motorbike` are read as `motorcycle`. A main road closed to motorcycles is closed to bicycles too, and a flyover also to walkers, unless the map says they may (J. J. Flyover and Sahar Elevated Road in Mumbai) | Depends on the kind of road |
| `access=military` | Taken as open: 7,440 roads | Closed, and so are "restricted", "forbidden" and "closed" | An army road without the tag can't be told apart |
| `highway=track` with a name such as trekking route | Taken as open for motors | For walkers only, unless the map says motors may use it (Pullumedu to Sabarimala) | A track without such a name stays open and shows as unpaved |
| `access=permissive` on the service roads to Sabarimala | Taken as open | Walkers only. Goods tractors have fixed hours there, visitors' vehicles may not go up | Other service roads marked permissive stay open |
| `access=private` | Only to start or end there | Same | Open |
| `name`, `name:en`, `int_name` and the names on signs | Hands over the local name and every language beside it, Urdu and Telugu too | Latin letters when the map has them: the name itself, its Latin part, or the English one. The rules above still see the untouched name | The local name stays |
| `oneway`, roundabouts | Used, with exceptions for bikes and bicycles | A motorway without a direction counts as one-way | Both ways |
| Turn restrictions | Used, also for one kind of vehicle or with hours | Same | Turn allowed |
| `...:conditional` (hours) | Used when the app sends the time | The app sends it. `vehicle:conditional` is read too | Always open |
| `surface` | Used. Missing means smooth | Missing or not understood counts as rough on every road smaller than a primary road, and the app shows it. HeiGIT's list fills in about 41,000 roads. Words like murram and kutcha are read | Rough and unknown |
| `smoothness`, `tracktype` | Ignored when there is a `surface` | The worst of the three counts | Not used |
| `highway=track` | Dirt | Same | Dirt |
| `width` | Ignored | Under 1.8 m: no cars | Wide enough |
| `maxwidth`, `maxheight`, `maxweight` on a road | Used for cars and trucks | Same | No limit |
| Gates | Passed, at a cost | Same | No gate |
| Bollards and blocks | Closed to motor vehicles | Barricades, logs, stiles and turnstiles too | Nothing there |
| `ford=yes` on a road | Ignored | Counts as dirt | Dry |
| Ferries | Used | Used only when they save a lot, and the app says so | |
| Roads being built, abandoned, disused | Building sites closed, the rest open | All closed | Open |
| `seasonal=dry_season` | Ignored | Closed from June to October | Open all year |
| Steps and paths | Walkers; bicycles on steps at a high cost | Bicycles off steps without a ramp | |
| Hard mountain paths (`sac_scale`) | Only the easiest for walkers | Same | Taken as easy |

## What the data can't tell

- Most small roads have no surface: 6.5 million pieces of residential street and 1.1 million of village road. The app shows "surface not known" for them.
- Potholes, floods, landslides, road works, processions and today's closures.
- Bans that nobody has mapped. A new flyover without a sign in the map looks open.
- Bridges and streams marked as a single point (21,437 fords) and height bars (2,022): Valhalla does not read them.
- Traffic. Ola's usual times help a little.
- Whether a road feels safe at night. Cruixo never says that a route is safe.

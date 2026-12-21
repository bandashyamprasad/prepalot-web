# Credits: Cruixo stretch figures

The pictures in `out/` are renders made by `render.py` (Blender, as the `bpy` Python module) on a GitHub Actions
runner. Every 3D asset used is CC0 (public domain). The poses, props, colours and camera are our own work.

| What | Used for | Author | Licence | Source |
|---|---|---|---|---|
| MakeHuman base mesh (hm08), shape targets, default skeleton and weights, as shipped in MPFB2 `src/mpfb/data` | the human body | MakeHuman community | CC0 1.0 (`LICENSE.ASSETS.md` of the repo) | https://github.com/makehumancommunity/mpfb2 |
| `male_casualsuit06` (t-shirt and trousers) | male outfit | MakeHuman community (system assets) | CC0 | pack `hm08-mh_system_CC0.zip`, https://github.com/Makehuman-2/MH2_Asset_Repository_CCO/releases/tag/CC0 |
| `female_casualsuit02` (t-shirt and shorts) | female outfit | MakeHuman community (system assets) | CC0 | same pack |
| `shoes02` (male) and `shoes06` (female), sports shoes | shoes | MakeHuman community (system assets) | CC0 | same pack |

The licence of each clothing item is listed as CC0 on https://static.makehumancommunity.org/assets/assetpacks/makehuman_system_assets.html
(columns "Source: makehuman_system asset repo", "License: CC0"). The clothing files carry no author names; the page lists none either.
Only the meshes were used. Colours were set in our own script; the packs' textures were not used.

Tools (not shipped in the pictures): MPFB2 (code GPL-3.0-or-later, used only to build and fit the human), Blender / `bpy` (GPL), Pillow, NumPy.
The skin tones, shirt, trousers, shoes, wall, chair and mat colours are our own flat colours.

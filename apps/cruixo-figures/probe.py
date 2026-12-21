import sys, os, bpy, importlib, traceback
sys.path.insert(0, os.path.abspath("work/mpfb2/src"))
try:
    import mpfb
    print("imported mpfb", mpfb.__file__)
except Exception:
    traceback.print_exc()
try:
    mpfb.register()
    print("registered")
except Exception:
    traceback.print_exc()
from mpfb.services.locationservice import LocationService
from mpfb.services.assetservice import AssetService
for k in ("", "packs"):
    try: print("user data", k, LocationService.get_user_data(k))
    except Exception: traceback.print_exc()
try: print("roots", AssetService.get_asset_roots("clothes"))
except Exception: traceback.print_exc()

"""Cruixo stretch figures: build a clothed, neutral 3D human with MPFB2 (CC0 assets), pose it, render side-view pictures.

Run inside the 'bpy' pip module (Python 3.11):  python render.py test|full
Everything is posed from sagittal-plane (side view) target positions with two-bone IK, so the poses are explicit and
reviewable. Angles: 'a' = degrees from straight up, positive towards the front of the body (the face direction).
World: the figure faces -Y, up is +Z, the figure's left side is +X. Side camera is on -X (we see the figure's right side).
"""
import sys, os, math, glob, re, traceback, json
import numpy as np
import bpy
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "work")
HOME = os.path.join(WORK, "mpfbhome")
OUT = os.path.join(HERE, "out")
MODE = sys.argv[1] if len(sys.argv) > 1 else "test"

bpy.utils.extension_path_user = lambda package, *a, **k: HOME
sys.path.insert(0, os.path.join(WORK, "mpfb2", "src"))
import mpfb  # noqa
mpfb.MPFB_CONTEXTUAL_INFORMATION = {"__package__": "mpfb", "__package_short__": "mpfb", "__file__": mpfb.__file__}
try:
    from mpfb._preferences import MpfbPreferences
    bpy.utils.register_class(MpfbPreferences)
    _a = bpy.context.preferences.addons.new()
    _a.module = "mpfb"
    print("addon pref entry:", "mpfb" in bpy.context.preferences.addons, flush=True)
except Exception:
    traceback.print_exc()
try:
    mpfb.register()
except Exception:
    traceback.print_exc()
from mpfb.services.humanservice import HumanService  # noqa
from mpfb.entities.objectproperties import HumanObjectProperties  # noqa
from mpfb.services.targetservice import TargetService  # noqa

CLOTHES_DIR = os.path.join(HOME, "data", "clothes")
D2R = math.pi / 180.0
G = {}   # global state


def P(*a):
    print(*a, flush=True)


# ----------------------------------------------------------------------------- geometry helpers
def dirv(a):
    """Direction in the side plane: a degrees from up, positive towards the front (-Y)."""
    r = a * D2R
    return Vector((0.0, -math.sin(r), math.cos(r)))


def V(f, z, x=0.0):
    return Vector((x, -f, z))


def angle_of(d):
    return math.degrees(math.atan2(-d.y, d.z))


FWD = Vector((0, -1, 0))
BACK = Vector((0, 1, 0))
UP = Vector((0, 0, 1))
DOWN = Vector((0, 0, -1))


# ----------------------------------------------------------------------------- scene / human
def clear_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.armatures, bpy.data.materials):
        for b in list(coll):
            if b.users == 0:
                coll.remove(b)


def srgb2lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def flat_mat(name, rgb, rough=0.55):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (srgb2lin(rgb[0]), srgb2lin(rgb[1]), srgb2lin(rgb[2]), 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    return m


def mhclo_header(path):
    keep = []
    with open(path, encoding="utf-8", errors="ignore") as fh:
        for line in fh:
            if line.startswith("verts"):
                break
            if re.match(r"^\s*#?\s*(name|author|license|homepage|description|tag|obj_file|material)\b", line, re.I):
                keep.append(line.strip())
    return keep


SUITS = {"male": ("male_casualsuit06", "shoes02"), "female": ("female_casualsuit02", "shoes06")}
WEIGHT = {"male": 0.42, "female": 0.35}
SHIRT = (0.91, 0.40, 0.17)
PANTS = (0.16, 0.21, 0.30)
SHOES = (0.94, 0.94, 0.94)
TONES = ["light", "medium", "tan", "dark"]


def suit_labels(o):
    """Per polygon: 0 = shirt, 1 = trousers. Uses the separate islands of the suit mesh (else a z split)."""
    me = o.data
    n = len(me.vertices)
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for p in me.polygons:
        vs = p.vertices
        for v in vs[1:]:
            ra, rb = find(vs[0]), find(v)
            if ra != rb:
                parent[ra] = rb
    zs = {}
    for v in me.vertices:
        zs.setdefault(find(v.index), []).append(v.co.z)
    P("ISLANDS", o.name, len(zs), sorted(((round(sum(z) / len(z), 2), len(z)) for z in zs.values()), reverse=True)[:6])
    if len(zs) >= 2:
        top = max(zs, key=lambda r: sum(zs[r]) / len(zs[r]))
        return [0 if find(p.vertices[0]) == top else 1 for p in me.polygons]
    split = G['hip_rest_z'] - 0.03
    out = []
    for p in me.polygons:
        zc = sum(me.vertices[v].co.z for v in p.vertices) / len(p.vertices)
        out.append(0 if zc > split else 1)
    return out


def style_outfit():
    suit, shoes = G['clothes'][0], G['clothes'][1]
    labels = suit_labels(suit)
    suit.data.materials.clear()
    suit.data.materials.append(flat_mat("shirt", SHIRT, 0.75))
    suit.data.materials.append(flat_mat("pants", PANTS, 0.7))
    for p, l in zip(suit.data.polygons, labels):
        p.material_index = l
    shoes.data.materials.clear()
    shoes.data.materials.append(flat_mat("shoes", SHOES, 0.6))


def build_human(gender, cloth_names):
    clear_scene()
    base = HumanService.create_human()
    HumanObjectProperties.set_value("gender", 1.0 if gender == "male" else 0.0, entity_reference=base)
    HumanObjectProperties.set_value("weight", WEIGHT[gender], entity_reference=base)
    TargetService.reapply_macro_details(base)
    if gender == "female":
        try:  # keep the tummy flat, so the t-shirt does not read as a belly bulge
            TargetService.load_target(base, TargetService.target_full_path("stomach-pregnant-decr"), weight=0.9)
        except Exception:
            traceback.print_exc()
    rig = HumanService.add_builtin_rig(base, "default")
    clothes = []
    for n in cloth_names:
        path = os.path.join(CLOTHES_DIR, n, n + ".mhclo")
        clothes.append(HumanService.add_mhclo_asset(path, base, asset_type="Clothes"))
    G.update(base=base, rig=rig, clothes=clothes, gender=gender)
    G['hip_rest_z'] = float(rig.data.bones['upperleg01.R'].head_local.z)
    # smooth shading on the body, subdivision for a cleaner silhouette
    for p in base.data.polygons:
        p.use_smooth = True
    sub = base.modifiers.new("Subdivision", 'SUBSURF')
    sub.levels = 0
    sub.render_levels = 1
    return base, rig, clothes


SKIN = {
    "light": (0.95, 0.78, 0.65),
    "medium": (0.83, 0.62, 0.45),
    "tan": (0.64, 0.43, 0.28),
    "dark": (0.38, 0.24, 0.16),
}
PALETTE = [(0.91, 0.40, 0.17), (0.17, 0.22, 0.30), (0.95, 0.95, 0.95), (0.80, 0.15, 0.20), (0.20, 0.60, 0.35), (0.3, 0.3, 0.8)]


def set_skin(tone):
    base = G["base"]
    m = flat_mat("skin_" + tone, SKIN[tone], 0.5)
    base.data.materials.clear()
    base.data.materials.append(m)


def style_clothes(colour_lists):
    for o, cols in zip(G["clothes"], colour_lists):
        n = max(1, len(o.material_slots))
        o.data.materials.clear()
        for i in range(n):
            o.data.materials.append(flat_mat("cl%d" % i, cols[i % len(cols)], 0.7))


# ----------------------------------------------------------------------------- pose machinery
def arm_obj():
    return G["rig"]


def ev_bone(name):
    dg = bpy.context.evaluated_depsgraph_get()
    ae = arm_obj().evaluated_get(dg)
    pb = ae.pose.bones[name]
    return pb.head.copy(), pb.tail.copy(), pb.matrix.copy()


def head(name):
    return ev_bone(name)[0]


def tail(name):
    return ev_bone(name)[1]


def has(name):
    return name in arm_obj().data.bones


def rest_head(name):
    return arm_obj().data.bones[name].head_local.copy()


def reset_pose():
    for pb in arm_obj().pose.bones:
        pb.location = (0, 0, 0)
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.rotation_euler = (0, 0, 0)
        pb.scale = (1, 1, 1)
    bpy.context.view_layer.update()


def set_dir(name, target, iters=4):
    """Rotate the posed bone (about its head) so that head->tail points along target."""
    if not has(name):
        return
    target = target.normalized()
    for _ in range(iters):
        bpy.context.view_layer.update()
        h, t, m = ev_bone(name)
        cur = (t - h).normalized()
        q = cur.rotation_difference(target)
        if q.angle < 0.3 * D2R:
            break
        R = q.to_matrix().to_4x4()
        T = Matrix.Translation(h)
        arm_obj().pose.bones[name].matrix = T @ R @ T.inverted() @ m
    bpy.context.view_layer.update()


def rotate_about(name, axis, deg):
    if not has(name):
        return
    bpy.context.view_layer.update()
    h, t, m = ev_bone(name)
    R = Matrix.Rotation(deg * D2R, 4, axis)
    T = Matrix.Translation(h)
    arm_obj().pose.bones[name].matrix = T @ R @ T.inverted() @ m
    bpy.context.view_layer.update()


def seg_len(a, b):
    return (rest_head(a) - rest_head(b)).length


def ik3(A, T, L1, L2, pole):
    d = T - A
    dist = min(d.length, (L1 + L2) * 0.9995)
    dist = max(dist, abs(L1 - L2) + 1e-4)
    u = d.normalized()
    ca = max(-1.0, min(1.0, (L1 * L1 + dist * dist - L2 * L2) / (2 * L1 * dist)))
    al = math.acos(ca)
    v = pole - u * pole.dot(u)
    if v.length < 1e-6:
        v = Vector((0, -1, 0)) - u * Vector((0, -1, 0)).dot(u)
    v.normalize()
    B = A + (u * math.cos(al) + v * math.sin(al)) * L1
    C = A + u * dist
    return B, C


def trunk(spine, neck, headang):
    names = ['spine05', 'spine04', 'spine03', 'spine02', 'spine01']
    for n, a in zip(names, spine):
        set_dir(n, dirv(a))
    for n, a in zip(['neck01', 'neck02', 'neck03'], neck):
        set_dir(n, dirv(a))
    set_dir('head', dirv(headang))


def hip(side):
    return head('upperleg01.' + side)


def shoulder(side):
    return head('upperarm01.' + side)


def foot_set(side, mode, val=0.0):
    fname = 'foot.' + side
    if mode == 'flat':
        d = G['foot_rest_dir'][side]
    elif mode == 'abs':
        d = dirv(val)
    else:  # 'rel': neutral ankle relative to the shin, plus val degrees of plantar flexion
        lo = [n for n in ('lowerleg02.' + side, 'lowerleg01.' + side) if has(n)][0]
        h, t, _ = ev_bone(lo)
        a = angle_of(t - h) + (G['foot_a0'] - 180.0) + val
        d = dirv(a)
    set_dir(fname, d)


def leg(side, target, pole, foot='flat', fval=0.0):
    A = hip(side)
    L1, L2 = G['L1'], G['L2']
    B, C = ik3(A, target, L1, L2, pole)
    for b in ('upperleg01.', 'upperleg02.'):
        set_dir(b + side, B - A)
    Bn = head('lowerleg01.' + side)
    for b in ('lowerleg01.', 'lowerleg02.'):
        set_dir(b + side, C - Bn)
    foot_set(side, foot, fval)
    return head('lowerleg01.' + side), head('foot.' + side)


def leg_dirs(side, a1, a2, foot='flat', fval=0.0):
    for b in ('upperleg01.', 'upperleg02.'):
        set_dir(b + side, dirv(a1))
    for b in ('lowerleg01.', 'lowerleg02.'):
        set_dir(b + side, dirv(a2))
    foot_set(side, foot, fval)
    return head('lowerleg01.' + side), head('foot.' + side)


def arm(side, target, pole, hand=None):
    A = shoulder(side)
    B, C = ik3(A, target, G['AL1'], G['AL2'], pole)
    for b in ('upperarm01.', 'upperarm02.'):
        set_dir(b + side, B - A)
    Bn = head('lowerarm01.' + side)
    for b in ('lowerarm01.', 'lowerarm02.'):
        set_dir(b + side, C - Bn)
    if hand is not None:
        set_dir('wrist.' + side, dirv(hand))
    return head('lowerarm01.' + side), head('wrist.' + side)


# ----------------------------------------------------------------------------- the poses
def p_stand():
    trunk([0] * 5, [0] * 3, 0)
    for s in 'RL':
        leg(s, hip(s) + Vector((0, 0, -G['LL'] * 0.998)), FWD)
        arm(s, shoulder(s) + Vector((0, 0.03, -G['AL'] * 0.985)), BACK)
    return {}


def p_calf_wall():
    b = 26.0
    trunk([b] * 5, [b] * 3, b - 14)
    LL = G['LL']
    ankle_z = hip('R').z - LL * math.cos(b * D2R) * 0.998
    hR = hip('R')
    leg('R', hR + dirv(180 + b) * LL * 0.998, FWD)
    hL = hip('L')
    leg('L', Vector((hL.x, hL.y - 0.20 * LL, ankle_z)), FWD)
    wx = []
    for s in 'RL':
        S = shoulder(s)
        e, w = arm(s, S + Vector((0, -0.97 * G['AL'], 0.0)), DOWN, hand=0)
        wx.append(w.y)
    return {"wall_y": min(wx) - 0.05}


def p_quad():
    trunk([0] * 5, [0] * 3, 0)
    LL = G['LL']
    A = hip('R')
    # heel pulled up to the buttock: thigh stays under the hip, knee folded
    knee, ankle = leg('R', Vector((A.x, A.y + 0.13, A.z - 0.04)), FWD, 'rel', 15)
    leg('L', hip('L') + Vector((0, 0, -LL * 0.998)), FWD)
    S = shoulder('R')
    arm('R', Vector((S.x, ankle.y, ankle.z)), Vector((0, 1, -0.6)))
    S = shoulder('L')
    arm('L', S + dirv(100) * G['AL'] * 0.97, DOWN)
    return {}


def p_ham_seated():
    t = 58.0
    trunk([t] * 5, [t] * 3, 48)
    LL = G['LL']
    A = hip('R')
    leg('R', A + Vector((0, -LL * 0.998, 0)), UP, 'rel', 0)
    hL = hip('L')
    leg('L', Vector((-0.01, hL.y - 0.35 * LL, hL.z)), Vector((1, -0.3, 0.2)), 'flat')
    for s in 'RL':
        S = shoulder(s)
        tgt = Vector((S.x, A.y - 0.70 * LL, A.z + 0.075))
        arm(s, tgt, DOWN)
    return {"seated_floor": True}


def p_hip_lunge():
    trunk([0] * 5, [0] * 3, -2)
    L1, L2 = G['L1'], G['L2']
    hH = L1 * math.cos(12 * D2R) + 0.055
    A = hip('R')
    knee, ank = leg_dirs('R', 192, 270, 'abs', 258)
    hL = hip('L')
    tz = hL.z - hH + G['ankleH']
    kneeL, ankL = leg('L', Vector((hL.x, hL.y - 1.2 * L1, tz)), FWD)
    for s in 'RL':
        S = shoulder(s)
        arm(s, S + Vector((0.0, -0.05, -0.34)), BACK)
    return {}


def p_fold():
    trunk([105, 120, 135, 145, 150], [160, 170, 175], 178)
    LL = G['LL']
    for s in 'RL':
        h = hip(s)
        leg(s, Vector((h.x, h.y - 0.07, h.z - LL * 0.962)), FWD)
        S = shoulder(s)
        arm(s, S + Vector((0, 0, -G['AL'] * 0.99)), BACK)
    return {}


def quadruped(spine, neck, headang):
    trunk(spine, neck, headang)
    L1 = G['L1']
    gz = None
    for s in 'RL':
        S = shoulder(s)
        tgt = S + Vector((0, 0, -G['AL'] * 0.995))
        arm(s, tgt, BACK, hand=90)
        gz = tgt.z - 0.045
    for s in 'RL':
        A = hip(s)
        ratio = max(-1.0, min(1.0, (A.z - (gz + 0.055)) / L1))
        a1 = 180.0 - math.degrees(math.acos(ratio))
        leg_dirs(s, a1, 270, 'abs', 262)
    return {"floor": True}


def p_cat():
    return quadruped([40, 60, 85, 110, 130], [135, 145, 155], 165)


def p_cow():
    return quadruped([125, 108, 90, 70, 52], [42, 30, 20], 12)


def p_child():
    trunk([70, 82, 92, 100, 108], [100, 110, 120], 135)
    for s in 'RL':
        leg_dirs(s, 100, 270, 'abs', 262)
    hz = hip('R').z
    zt = hz - 0.125 + 0.045
    for s in 'RL':
        S = shoulder(s)
        dz = max(S.z - zt, 0.0)
        df = math.sqrt(max((G['AL'] * 0.995) ** 2 - dz * dz, 0.0))
        arm(s, Vector((S.x, S.y - df, zt)), BACK, hand=90)
    return {"floor": True}


def p_knee_chest():
    trunk([-90] * 5, [-90] * 3, -94)
    LL = G['LL']
    A = hip('R')
    a1, a2 = -35.0, 75.0
    knee, _ = leg_dirs('R', a1, a2, 'rel', 0)
    leg('L', hip('L') + Vector((0, -LL * 0.998, 0)), UP, 'rel', 0)
    hold = knee + dirv(a2) * 0.14
    for s, pole in (('R', Vector((-1, 0, -0.3))), ('L', Vector((1, 0, -0.3)))):
        S = shoulder(s)
        arm(s, Vector((S.x, hold.y, hold.z)), pole)
    return {"floor": True}


def p_twist_seated():
    trunk([0] * 5, [0] * 3, 0)
    L1, L2 = G['L1'], G['L2']
    seatH = L2 * 1.05
    for s in 'RL':
        h = hip(s)
        leg(s, Vector((h.x, h.y - 0.95 * L1, h.z - 0.09 - seatH + G['ankleH'])), FWD)
    hz = hip('R').z
    twist = [-9, -9, -9, -9, -9, -10, -10, -10]
    for n, d in zip(['spine05', 'spine04', 'spine03', 'spine02', 'spine01', 'neck01', 'neck02', 'neck03'], twist):
        rotate_about(n, UP, d)
    rotate_about('head', UP, -10)
    hy = hip('R').y
    back_y = hy + 0.20
    seat_top = hz - 0.09
    for s, pole, x in (('R', Vector((-1, 0.2, -0.4)), -0.17), ('L', Vector((0.4, -1, -0.4)), 0.17)):
        arm(s, Vector((x, back_y - 0.02, seat_top + 0.32)), pole)
    return {"chair": dict(back_y=back_y, seat_top=seat_top, hip_y=hy, L1=L1), "cam_deg": 15}


def p_neck_tilt():
    p_stand()
    for n, d in (('neck01', 8), ('neck02', 10), ('neck03', 10), ('head', 8)):
        rotate_about(n, Vector((0, 1, 0)), d)
    return {"front": True, "crop_upper": True}


POSES = {
    "stand": p_stand, "calf_wall": p_calf_wall, "quad": p_quad, "ham_seated": p_ham_seated,
    "hip_lunge": p_hip_lunge, "fold": p_fold, "cat": p_cat, "cow": p_cow, "child": p_child,
    "knee_chest": p_knee_chest, "twist_seated": p_twist_seated, "neck_tilt": p_neck_tilt,
}


# ----------------------------------------------------------------------------- rendering
def verts_of(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for o in objs:
        eo = o.evaluated_get(dg)
        me = eo.to_mesh()
        n = len(me.vertices)
        a = np.empty(n * 3, dtype=np.float32)
        me.vertices.foreach_get('co', a)
        a = a.reshape(n, 3)
        M = np.array(eo.matrix_world)
        out.append((M[:3, :3] @ a.T).T + M[:3, 3])
        eo.to_mesh_clear()
    return np.vstack(out)


def box(name, cx, cy, cz, sx, sy, sz, rgb):
    me = bpy.data.meshes.new(name)
    hx, hy, hz = sx / 2, sy / 2, sz / 2
    vs = [(cx + dx * hx, cy + dy * hy, cz + dz * hz) for dx in (-1, 1) for dy in (-1, 1) for dz in (-1, 1)]
    fs = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me.from_pydata(vs, [], fs)
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    me.materials.append(flat_mat(name, rgb, 0.8))
    for p in me.polygons:
        p.use_smooth = False
    return o


def setup_scene(res):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 24
    sc.cycles.use_denoising = True
    try:
        sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    except Exception:
        pass
    sc.cycles.max_bounces = 4
    sc.render.film_transparent = True
    sc.render.resolution_x = res
    sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    try:
        sc.view_settings.view_transform = 'Standard'
    except Exception:
        pass
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (1, 1, 1, 1)
    bg.inputs[1].default_value = 0.55
    sc.world = w


def render_view(path, cam_dir, parts, crop_z=None):
    sc = bpy.context.scene
    d = cam_dir.normalized()
    look = -d
    right = look.cross(UP).normalized()
    up2 = right.cross(look).normalized()
    vs = verts_of(parts)
    if crop_z is not None:
        vs = vs[vs[:, 2] > crop_z]
    u = vs @ np.array(right)
    v = vs @ np.array(up2)
    cu, cv = (u.min() + u.max()) / 2, (v.min() + v.max()) / 2
    size = max(u.max() - u.min(), v.max() - v.min()) * 1.10
    c3 = right * float(cu) + up2 * float(cv)
    cd = bpy.data.cameras.new("cam")
    cd.type = 'ORTHO'
    cd.ortho_scale = float(size)
    cd.clip_start = 0.1
    cd.clip_end = 100
    co = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(co)
    co.location = c3 + d * 10
    co.rotation_euler = look.to_track_quat('-Z', 'Y').to_euler()
    sc.camera = co
    ld = bpy.data.lights.new("sun", 'SUN')
    ld.energy = 3.0
    ld.angle = 0.35
    lo = bpy.data.objects.new("sun", ld)
    sc.collection.objects.link(lo)
    base_rot = co.rotation_euler.to_matrix()
    lo.rotation_euler = (base_rot @ Matrix.Rotation(-0.75, 3, 'X') @ Matrix.Rotation(0.55, 3, 'Y')).to_euler()
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    for o in (co, lo):
        bpy.data.objects.remove(o, do_unlink=True)


def make_props(info, body_verts):
    props = []
    minz = float(body_verts[:, 2].min())
    cy = float((body_verts[:, 1].min() + body_verts[:, 1].max()) / 2)
    if info.get("wall_y") is not None:
        wy = info["wall_y"]
        props.append(box("wall", 0, wy - 0.04, minz + 0.9, 1.1, 0.08, 1.9, (0.60, 0.66, 0.72)))
    if info.get("floor") or info.get("seated_floor"):
        ln = float(body_verts[:, 1].max() - body_verts[:, 1].min()) + 0.5
        props.append(box("mat", 0, cy, minz - 0.012, 0.8, ln, 0.024, (0.23, 0.56, 0.55)))
    if info.get("chair"):
        c = info["chair"]
        top = c["seat_top"]
        y0, y1 = c["back_y"] - 0.02, c["hip_y"] - c["L1"] * 1.05 - 0.0
        # seat spans from the backrest forward under the thighs
        props.append(box("seat", 0, (y0 + y1) / 2, top - 0.02, 0.44, abs(y1 - y0), 0.04, (0.45, 0.50, 0.58)))
        props.append(box("back", 0, c["back_y"] + 0.0, top + 0.22, 0.44, 0.035, 0.46, (0.45, 0.50, 0.58)))
        for lx in (-0.19, 0.19):
            for ly in (y0 + 0.03, y1 - 0.03):
                h = top - 0.04 - minz
                props.append(box("leg", lx, ly, minz + h / 2, 0.035, 0.035, h, (0.36, 0.40, 0.47)))
    return props, minz


def render_pose(pose, tones, outdir, gender, res=720, final=360, webp=True):
    reset_pose()
    info = POSES[pose]()
    bpy.context.view_layer.update()
    body_parts = [G['base']] + G['clothes']
    vs = verts_of(body_parts)
    props, minz = make_props(info, vs)
    if info.get("front"):
        cam = Vector((0, -1, 0))
    elif info.get("cam_deg"):
        a = info["cam_deg"] * D2R
        cam = Vector((-math.cos(a), -math.sin(a), 0))
    else:
        cam = Vector((-1, 0, 0))
    crop = float(hip('R').z) if info.get("crop_upper") else None
    from PIL import Image
    paths = {}
    for tone in tones:
        set_skin(tone)
        tmp = os.path.join(outdir, "_tmp.png")
        render_view(tmp, cam, body_parts + props, crop_z=crop)
        im = Image.open(tmp).convert("RGBA").resize((final, final), Image.LANCZOS)
        name = "%s-%s-%s" % (gender, tone, pose)
        if webp:
            p = os.path.join(outdir, name + ".webp")
            im.save(p, "WEBP", quality=80, method=6)
        else:
            p = os.path.join(outdir, name + ".png")
            im.save(p)
        paths[tone] = p
        os.remove(tmp)
    for o in props:
        bpy.data.objects.remove(o, do_unlink=True)
    return paths


def measure():
    """Segment lengths and rest-pose facts used by the poses."""
    r = arm_obj()
    G['L1'] = seg_len('upperleg01.R', 'lowerleg01.R')
    G['L2'] = seg_len('lowerleg01.R', 'foot.R')
    G['LL'] = G['L1'] + G['L2']
    G['AL1'] = seg_len('upperarm01.R', 'lowerarm01.R')
    G['AL2'] = seg_len('lowerarm01.R', 'wrist.R')
    G['AL'] = G['AL1'] + G['AL2']
    reset_pose()
    vs = verts_of([G['base']] + G['clothes'])
    G['ankleH'] = float(head('foot.R').z - vs[:, 2].min())
    G['foot_rest_dir'] = {}
    for s in 'RL':
        h, t, _ = ev_bone('foot.' + s)
        G['foot_rest_dir'][s] = (t - h).normalized()
    G['foot_a0'] = angle_of(G['foot_rest_dir']['R'])
    P("MEASURE L1=%.3f L2=%.3f AL1=%.3f AL2=%.3f ankleH=%.3f foot_a0=%.1f height=%.3f" % (
        G['L1'], G['L2'], G['AL1'], G['AL2'], G['ankleH'], G['foot_a0'], vs[:, 2].max() - vs[:, 2].min()))


def dump_rig():
    r = arm_obj()
    P("RIG", r.name, "world", [list(map(lambda x: round(x, 3), row)) for row in r.matrix_world])
    for b in r.data.bones:
        P("  bone %-18s parent=%-14s head=(%.3f,%.3f,%.3f) tail=(%.3f,%.3f,%.3f)" % (
            b.name, b.parent.name if b.parent else "-", *b.head_local, *b.tail_local))


# ----------------------------------------------------------------------------- drivers
def contact_sheet(paths, out, cols=5, cell=300, labels=None):
    from PIL import Image, ImageDraw
    rows = (len(paths) + cols - 1) // cols
    sheet = Image.new("RGBA", (cols * cell, rows * cell), (235, 235, 240, 255))
    dr = ImageDraw.Draw(sheet)
    for i, p in enumerate(paths):
        im = Image.open(p).convert("RGBA").resize((cell, cell), Image.LANCZOS)
        x, y = (i % cols) * cell, (i // cols) * cell
        sheet.alpha_composite(im, (x, y))
        dr.text((x + 4, y + 4), (labels[i] if labels else os.path.basename(p)), fill=(0, 0, 0, 255))
    sheet.convert("RGB").save(out)


def credits_text():
    return """# Credits: Cruixo stretch figures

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
"""


def mode_full():
    os.makedirs(OUT, exist_ok=True)
    setup_scene(720)
    for gender in ("male", "female"):
        build_human(gender, list(SUITS[gender]))
        measure()
        style_outfit()
        for pose in POSES:
            try:
                render_pose(pose, TONES, OUT, gender, res=720, final=360, webp=True)
                P("DONE", gender, pose)
            except Exception:
                P("FAILED pose", gender, pose)
                traceback.print_exc()
    total = 0
    n = 0
    for f in sorted(glob.glob(os.path.join(OUT, "*.webp"))):
        total += os.path.getsize(f)
        n += 1
    P("TOTAL files", n, "bytes", total)
    with open(os.path.join(HERE, "CREDITS.md"), "w", encoding="utf-8") as fh:
        fh.write(credits_text())


def mode_test():
    td = os.path.join(OUT, "test")
    os.makedirs(td, exist_ok=True)
    setup_scene(480)
    for gender in ("male", "female"):
        build_human(gender, list(SUITS[gender]))
        measure()
        style_outfit()
        outs, labels = [], []
        for pose in POSES:
            try:
                pp = render_pose(pose, ["medium"], td, gender, res=480, final=360, webp=False)
                outs.append(pp["medium"])
                labels.append(os.path.basename(pp["medium"]))
            except Exception:
                P("FAILED pose", gender, pose)
                traceback.print_exc()
        if gender == "male":
            # extra: other skin tones on the stand pose, and alternative shoes
            pass
        contact_sheet(outs, os.path.join(td, "poses-%s.png" % gender), cols=4, cell=360, labels=labels)
        tone_imgs = []
        for pose in ("stand", "neck_tilt"):
            pp = render_pose(pose, TONES, td, gender, res=480, final=360, webp=False)
            tone_imgs += [pp[t] for t in TONES]
        contact_sheet(tone_imgs, os.path.join(td, "tones-%s.png" % gender), cols=4, cell=360)
    # alternative shoes, male
    alt = []
    for sh in ("shoes02", "shoes03"):
        build_human("male", [SUITS["male"][0], sh])
        measure()
        style_outfit()
        pp = render_pose("stand", ["medium"], td, "male_" + sh, res=480, final=360, webp=False)
        alt.append(pp["medium"])
    contact_sheet(alt, os.path.join(td, "shoes-alt.png"), cols=2, cell=360)
    P("FILES", sorted(os.listdir(CLOTHES_DIR)))
    for n in list(SUITS["male"]) + list(SUITS["female"]):
        d = os.path.join(CLOTHES_DIR, n)
        P("ASSET FILES", n, sorted(os.listdir(d)))
        for f in os.listdir(d):
            if f.endswith((".mhmat", ".txt", ".md", ".json")):
                with open(os.path.join(d, f), encoding="utf-8", errors="ignore") as fh:
                    P("  ", f, [l.strip() for l in fh.read().splitlines()[:12]])


def mode_test2():
    td = os.path.join(OUT, "test")
    os.makedirs(td, exist_ok=True)
    setup_scene(480)
    imgs, labels = [], []
    for tag, suit, shoes, w in (("A_cs01_sh05_w30", "female_casualsuit01", "shoes05", 0.30),
                                ("B_cs02_sh06_w30", "female_casualsuit02", "shoes06", 0.30),
                                ("C_cs01_sh06_w15", "female_casualsuit01", "shoes06", 0.15),
                                ("D_cs01_sh05_w50", "female_casualsuit01", "shoes05", 0.50)):
        WEIGHT["female"] = w
        build_human("female", [suit, shoes])
        measure()
        style_outfit()
        for pose in ("stand", "quad"):
            pp = render_pose(pose, ["medium"], td, "f" + tag, res=480, final=360, webp=False)
            imgs.append(pp["medium"]); labels.append(tag + " " + pose)
    contact_sheet(imgs, os.path.join(td, "female-variants.png"), cols=4, cell=360, labels=labels)
    build_human("male", list(SUITS["male"]))
    measure()
    style_outfit()
    outs, labs = [], []
    for pose in POSES:
        pp = render_pose(pose, ["medium"], td, "male", res=480, final=360, webp=False)
        outs.append(pp["medium"]); labs.append(pose)
    contact_sheet(outs, os.path.join(td, "poses-male.png"), cols=4, cell=360, labels=labs)


def mode_test3():
    import inspect
    from mpfb.services.modifierservice import ModifierService
    td = os.path.join(OUT, "test")
    os.makedirs(td, exist_ok=True)
    setup_scene(480)
    tdir = os.path.join(mpfb.__path__[0], "data", "targets", "stomach")
    P("STOMACH TARGETS", sorted(os.listdir(tdir)))
    for cls in (TargetService, ModifierService):
        for n, f in inspect.getmembers(cls, inspect.isfunction):
            if not n.startswith("_"):
                try:
                    P("SIG", cls.__name__, n, str(inspect.signature(f)))
                except Exception:
                    pass
    build_human("female", list(SUITS["female"]))
    measure()
    style_outfit()
    outs, labs = [], []
    for pose in POSES:
        pp = render_pose(pose, ["medium"], td, "female", res=480, final=360, webp=False)
        outs.append(pp["medium"]); labs.append(pose)
    contact_sheet(outs, os.path.join(td, "poses-female.png"), cols=4, cell=360, labels=labs)


if __name__ == "__main__":
    if MODE == "test3":
        mode_test3()
    elif MODE == "test2":
        mode_test2()
    elif MODE == "test":
        mode_test()
    else:
        mode_full()

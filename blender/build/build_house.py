"""Build the Blender model of 35 Coppice Avenue.

Run:  .venv-blender/bin/python blender/build/build_house.py [--render] [--stage N]
"""
import sys, os, math, importlib, argparse
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(ROOT, 'data'))
import bpy, bmesh
from shapely.geometry import Polygon, Point, box as sbox
from shapely.ops import unary_union
import plan_data as P
from lib import geom as G, materials as MAT, structure as ST, openings as OP

ap = argparse.ArgumentParser()
ap.add_argument('--render', action='store_true')
ap.add_argument('--views', default='aerial')
ap.add_argument('--samples', type=int, default=32)
ap.add_argument('--res', type=int, default=960)
ap.add_argument('--out', default=os.path.join(ROOT, 'out'))
args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:])

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
M = MAT.all_core()
plan = ST.Plan(P)
FRONT_BLOCK_X1 = (259 - P.X0) * P.S        # rear face of front block (world x)

def coll(name, parent=None): return G.collection(name, parent)
C_HOUSE = coll('House'); C_GARAGE = coll('Garage_Studio'); C_SITE = coll('Site')

# ---------------------------------------------------------------- exterior finish rules
def ext_ground(x, y, z, nx, ny):
    if x > 19.6 and 4.3 < y < 10.9: return 'paint'     # inside the garden room: boxed white piers (pano 08)
    if x > 20.4: return 'alu'                          # garden-room corner posts are grey powder-coat (image-17)
    if x > FRONT_BLOCK_X1 + 0.05: return 'brick'
    return 'render'
def ext_first(x, y, z, nx, ny):
    if nx > 0.5 and x > 19.5: return 'brick'          # principal-wing garden gable is brick (image-17/24)
    return 'render'
def ext_garage(x, y, z, nx, ny):
    return 'brick' if z < 2.2 else 'render'

def build_floor(name, walls, openings, z0, z1, rule, parent, split_z=(), zf=None):
    c = coll(name, parent)
    ob, info, U, fp = ST.build_walls(plan, name.split('_')[0].lower(), walls, openings, z0, z1, M, c, rule, split_z=split_z, zf=zf)
    for inf in info:
        OP.build_opening(inf, fp, M, c)
    return ob, info, U, fp

# ---------------------------------------------------------------- house
L = P.LEVELS
g_ob, g_info, g_U, g_fp = build_floor('Ground_floor', P.GROUND_WALLS, P.GROUND_OPENINGS, -0.47, L['first']['z'], ext_ground, C_HOUSE, zf=0.0)
f_ob, f_info, f_U, f_fp = build_floor('First_floor', P.FIRST_WALLS, P.FIRST_OPENINGS, L['first']['z'], 5.85, ext_first, C_HOUSE)

# ---------------------------------------------------------------- garage / studio
k_ob, k_info, k_U, k_fp = build_floor('Garage_ground', P.GARAGE_WALLS, P.GARAGE_OPENINGS, -0.10, P.GARAGE['eaves'], ext_garage, C_GARAGE, split_z=(2.2,), zf=0.0)
ST.build_floor_slab('Slab_garage', k_fp, 0.0, 0.10, M['slab'], C_GARAGE)
ST.build_floor_slab('Slab_studio', k_fp.buffer(-0.01), P.GARAGE['studio_floor'], 0.25, M['slab'], C_GARAGE)

# ---------------------------------------------------------------- roofs
from lib import roof as RF
C_ROOF = coll('Roofs')
W = lambda f, x, y: P.px_to_world(f, x, y)
def wrect(f, x0, y0, x1, y1):
    a = W(f, x0, y1); b = W(f, x1, y0); return a[0], a[1], b[0], b[1]
ROOFS = [
    RF.RoofSpec('main', *wrect('ground', 49, 52, 259, 431), eave=5.85, pitch=47, cap=8.45),
    RF.RoofSpec('wing_core', *wrect('first', 930, 121, 1210, 284), eave=5.85, pitch=47, cap=8.35),
    RF.RoofSpec('wing_north', *wrect('first', 1016, 91, 1202, 218), eave=5.85, pitch=47),
    RF.RoofSpec('wing_south', *wrect('first', 1007, 248, 1202, 373), eave=5.85, pitch=47),
    RF.RoofSpec('principal', *wrect('first', 1167, 154, 1284, 315), eave=5.85, pitch=45,
                ends={'xhi': ('halfhip', 7.75)}, gable_mat='brick'),
    RF.RoofSpec('garage', *wrect('garage', 49, 502, 343, 672), eave=P.GARAGE['eaves'], pitch=P.GARAGE['pitch'],
                ends={'xlo': ('halfhip', 5.95)}, gable_mat='render'),
]
RO = {}; RS = {}
for spec in ROOFS:
    RO[spec.name] = RF.build_roof(spec, M, C_ROOF); RS[spec.name] = spec
# the principal bedroom is vaulted to the roof (pano 25/30): the wing roofs die into its slopes, so
# everything of theirs inside the principal roof volume goes.
for n in ('wing_core', 'wing_north', 'wing_south'):
    for ob_ in (RO[n], bpy.data.objects.get('RoofTrim_' + n)):
        if ob_ is None: continue
        G.boolean_diff(ob_, [RF.solid_mesh(RS['principal'], 3.5, 'clip_pr', bpy.context.scene.collection)])
_wx0, _wy0, _wx1, _wy1 = RS['wing_core'].r
_mx1 = RS['main'].r[2]
for ob_ in (RO['main'], bpy.data.objects.get('RoofTrim_main')):
    G.boolean_diff(ob_, [G.cutter_box('clip_me', _mx1 - 0.001, _wy0, 4.0, _mx1 + 0.6, _wy1, 6.3)])
# ...and the principal's west eave (soffit, fascia, gutter) would hang inside the wing: trim it back to the wall line
_px0, _py0, _px1, _py1 = RS['principal'].r
for ob_ in (RO['principal'], bpy.data.objects.get('RoofTrim_principal')):
    G.boolean_diff(ob_, [G.cutter_box('clip_pw', _px0 - 0.6, _py0 - 0.6, 4.0, _px0 + 0.001, _py1 + 0.6, 6.3)])

# dormers + rooflights, main block (2nd floor)
C_DORM = coll('Dormers', C_ROOF)
yw = lambda py: P.px_to_world('second', 0, py)[1]
for i, (side, p0, p1) in enumerate(P.DORMERS):
    s_ = 'xlo' if side == 'front' else 'xhi'
    RF.build_dormer(f'main_{side}_{i}', RS['main'], s_, yw(p1), yw(p0), 6.62, 1.05, M, C_DORM, RO['main'],
                    alcove=(L['second']['z'], 1.47))   # pano 19: sill ~0.87 m, alcove to the floor
for i, (side, x0p, y0p, x1p, y1p) in enumerate(P.ROOFLIGHTS_SECOND):
    s_ = 'xlo' if side == 'front' else 'xhi'
    wx0 = P.px_to_world('second', x0p, 0)[0]; wx1 = P.px_to_world('second', x1p, 0)[0]
    n0, n1 = (wx0, wx1) if s_ == 'xlo' else (RS['main'].r[2] - wx1, RS['main'].r[2] - wx0)
    RF.build_rooflight(f'main_{i}', RS['main'], s_, yw(y1p), yw(y0p), n0, n1, M, C_DORM, RO['main'])
# garage / studio dormers on the courtyard slope
xw = lambda px: P.px_to_world('studio', px, 0)[0]
for i, (p0, p1) in enumerate(P.STUDIO_DORMERS):
  for _side in ('ylo', 'yhi'):                                   # symmetrical on both slopes (owner, 2026-12)
    RF.build_dormer(f'studio_{_side}_{i}', RS['garage'], _side, xw(p0), xw(p1), P.GARAGE['studio_floor'] + 0.85, 1.05, M, C_DORM, RO['garage'],
                    alcove=(P.GARAGE['studio_floor'], 0.70))      # 2018 listing photo: alcoves to the floor, radiator under
RF.build_rooflight('studio', RS['garage'], 'ylo', -4.35, -3.75, 1.0, 1.9, M, C_DORM, RO['garage'])
# ---------------------------------------------------------------- studio fit-out (2018 listing photo of the games room)
# ~1 m knee walls, plastered slopes, a flat ceiling strip at 2.4 m, pale oak laminate and two pendants
from lib import interior as IN
from shapely.geometry import box as sbox
ZS = P.GARAGE['studio_floor']; GS = RS['garage']; gx0, gy0, gx1, gy1 = GS.r; KN = 0.60
_dr = [(xw(p0) + 0.10, xw(p1) - 0.10) for (p0, p1) in P.STUDIO_DORMERS]
bm = bmesh.new()
_xs = [gx0] + [v for d in sorted(_dr) for v in d] + [gx1]
for k in range(0, len(_xs), 2):                                       # both knee walls, broken at each dormer
    if _xs[k + 1] - _xs[k] > 0.02:
        G.add_box(bm, _xs[k], gy0 + KN, ZS, _xs[k + 1], gy0 + KN + 0.10, ZS + 1.8, 0)
        G.add_box(bm, _xs[k], gy1 - KN - 0.10, ZS, _xs[k + 1], gy1 - KN, ZS + 1.8, 0)
G.add_box(bm, gx1 - KN - 0.10, gy0, ZS, gx1 - KN, gy1, ZS + 1.8, 0)   # hipped end knee wall
G.add_box(bm, gx0, gy0, ZS + 2.40, gx1, gy1, ZS + 2.45, 1)            # flat ceiling strip
_st = G.obj_from_bm(bm, 'Studio_linings', C_GARAGE, [M['paint'], M['ceiling']])
G.boolean_diff(_st, [RF.solid_mesh(RF.inner_spec(GS), ZS - 0.5, 'clip_studio', bpy.context.scene.collection)], op='INTERSECT')
M['oak_pale'] = MAT.oak_floor('Floor_Oak_Pale', along='x')            # washed light laminate, not oiled oak
_t = [n for n in M['oak_pale'].node_tree.nodes if n.type == 'TEX_BRICK'][0]
_t.inputs['Color1'].default_value = (0.50, 0.39, 0.285, 1); _t.inputs['Color2'].default_value = (0.60, 0.47, 0.345, 1)
_t.inputs['Mortar'].default_value = (0.36, 0.28, 0.20, 1)
bm = bmesh.new(); G.add_prism(bm, sbox(gx0 + 0.15, gy0 + KN + 0.10, gx1 - KN - 0.10, gy1 - KN - 0.10), ZS - 0.003, ZS + 0.012, 0)
G.obj_from_bm(bm, 'Studio_floor', C_GARAGE, [M['oak_pale']])
for _px in (-9.6, -6.4):
    IN.pendant(_px, (gy0 + gy1) / 2, ZS + 2.40, M, C_GARAGE, f'Pendant_studio_{_px}', drop=0.45, r=0.07)

# solar PV (image-23 aerial): a run along the rear edge of the main roof's flat crown, and an array on the
# principal bedroom roof's field-side slope
from lib import site as SI
C_PV = coll('Solar', C_ROOF)
bm = bmesh.new()
for j in range(8):
    y0_ = 3.0 + j * 1.07
    G.add_box(bm, 4.15, y0_, 8.47, 5.35, y0_ + 1.05, 8.505, 1)
    G.add_box(bm, 4.17, y0_ + 0.02, 8.505, 5.33, y0_ + 1.03, 8.51, 0)
G.obj_from_bm(bm, 'Solar_main_crown', C_PV, [M['solar'], M['alu']])
SI.build_panels('principal', RS['principal'], 'ylo', 16.1, 18.9, 0.55, 2.45, M, C_PV)
SI.build_panels('wing_south', RS['wing_south'], 'ylo', 11.6, 13.6, 0.85, 2.3, M, C_PV, pw=1.75, ph=1.05)   # image-24: two landscape, stacked

# oculus in the road-end gable of the garage
from mathutils import Matrix as Mx
from shapely.geometry import Point
gx0, gy0, gx1, gy1 = RS['garage'].r
yc = (gy0 + gy1) / 2; zc = P.GARAGE['oculus']['z']; R_o = P.GARAGE['oculus']['diam'] / 2
MO = Mx(((0, 0, -1, gx0), (1, 0, 0, yc), (0, 1, 0, zc), (0, 0, 0, 1)))
def prism_obj(name, poly, d0, d1, Mat, mats, c):
    bm = bmesh.new(); G.add_prism(bm, poly, d0, d1, 0)
    bmesh.ops.transform(bm, matrix=Mat, verts=bm.verts); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return G.obj_from_bm(bm, name, c, mats)
prism_obj('Oculus_ring', Point(0, 0).buffer(R_o + 0.23, 48).difference(Point(0, 0).buffer(R_o, 48)), -0.03, 0.06, MO, [M['brick']], C_GARAGE)
prism_obj('Oculus_frame', Point(0, 0).buffer(R_o, 48).difference(Point(0, 0).buffer(R_o - 0.07, 48)), 0.0, 0.12, MO, [M['joinery']], C_GARAGE)
prism_obj('Oculus_glass', Point(0, 0).buffer(R_o - 0.06, 48), 0.07, 0.08, MO, [M['glass']], C_GARAGE)
prism_obj('Oculus_bars', unary_union([sbox(-R_o, -0.02, R_o, 0.02), sbox(-0.02, -R_o, 0.02, R_o)]).intersection(Point(0, 0).buffer(R_o - 0.05, 48)), 0.03, 0.10, MO, [M['joinery']], C_GARAGE)
cut = prism_obj('cut_oculus', Point(0, 0).buffer(R_o, 48), -0.3, 0.6, MO, [], bpy.context.scene.collection)
G.boolean_diff(RO['garage'], [cut])

# ---------------------------------------------------------------- chimney (sitting-room end, rises through the hip)
bm = G.bmesh.new() if hasattr(G, 'bmesh') else None
import bmesh
bm = bmesh.new()
cx0, cx1 = (136 - P.X0) * P.S - 0.1, (175 - P.X0) * P.S + 0.1
G.add_box(bm, cx0, -0.55, -0.15, cx1, 0.26, 9.35, 0)
G.add_box(bm, cx0 - 0.06, -0.61, 9.05, cx1 + 0.06, 0.32, 9.2, 0)       # oversailing course
for i, px in enumerate((cx0 + 0.35, cx1 - 0.35)):                     # clay pots
    G.add_cyl(bm, G.Matrix.Translation((px, -0.15, 9.35)), 0.13, 0.45, 14, 1, r2=0.10)
G.obj_from_bm(bm, 'Chimney', C_HOUSE, [M['brick'], M['tile']])

# ---------------------------------------------------------------- site: ground, drive, patio, lawn
from lib import site as SI
SITE = SI.build_site(M, C_SITE, k_fp, g_fp, pit=sbox(20.2, 4.05, 28.6, 17.3))   # sunken terrace
bm = bmesh.new()
# sandstone terrace (image-17/24): flush with the garden room's field-side face, out ~5.5 m beyond it and
# across to the bed at the foot of the boundary wall; a planted strip along its lawn edge
PATIO = sbox(20.25, 4.05, 28.6, 17.3).difference(sbox(20.2, 4.24, 24.36, 10.9))
G.add_prism(bm, PATIO, -0.36, P.GARDEN_ROOM['floor'] + 0.005, 0)
G.obj_from_bm(bm, 'Patio', C_SITE, [M['patio']])
SI.patio_beds(M, C_SITE, [sbox(28.65, 2.6, 29.9, 14.8), sbox(20.25, 2.6, 28.6, 4.0)])

# ---------------------------------------------------------------- garden room, porch, rainwater
from lib import extras as EX
EX.garden_room(P, M, coll('GardenRoom', C_HOUSE))
EX.porch(P, M, coll('Porch', C_HOUSE), y_c=(P.px_to_world('ground', 0, 224)[1]))
bm = bmesh.new()
DP = [  # (x, y, z_bottom, z_top, offset to gutter)
    (-0.10, 13.6, 0.0, 5.45, (0, 0)), (-0.10, 6.0, 0.0, 5.45, (0, 0)), (-0.10, 0.75, 0.0, 5.45, (0, 0)),
    (8.05, 0.6, 0.0, 5.45, (0, 0)), (8.05, 13.6, 0.0, 5.45, (0, 0)),
    (-12.9, 8.25, 0.0, 2.75, (0, 0)), (-2.6, 8.25, 0.0, 2.75, (0, 0)),
]
for (x, y, z0, z1, off) in DP: EX.downpipe(bm, x, y, z0, z1, off)
G.obj_from_bm(bm, 'Downpipes', C_HOUSE, [M['black']])

# the landing is open to a coved ceiling under the wing roof (pano 10): glazing low on the north slope over
# the stair (continuing the tall stair window) and a rooflight over the hall void on the south slope
for i, (a_, b_) in enumerate(((8.15, 9.05), (9.2, 10.1))):
    RF.build_rooflight(f'stair_{i}', RS['wing_core'], 'yhi', a_, b_, 0.32, 1.05, M, C_DORM, RO['wing_core'])
RF.build_rooflight('hall_void', RS['wing_core'], 'ylo', 8.3, 9.2, 0.40, 1.15, M, C_DORM, RO['wing_core'])

# ---------------------------------------------------------------- interior: second floor, slabs, finishes, stairs
from lib import interior as IN
C_INT = coll('Interior', C_HOUSE)
st_main = IN.main_stair(P, M, C_INT)
st_loft = IN.loft_stair(P, M, C_INT)
sec_open = list(P.SECOND_OPENINGS)
for i, (side, p0, p1) in enumerate(P.DORMERS):
    line = 1400.5 if side == 'front' else 1535
    sec_open.append(dict(id=f's_dormer_{i}', at=('v', line, p0 + 3, p1 - 3), kind='recess', sill=0.0, head=2.7))
s_ob, s_info, s_U, s_fp = build_floor('Second_floor', P.SECOND_WALLS, sec_open, L['second']['z'], 8.6, ext_first, C_HOUSE)
clip = RF.solid_mesh(RF.inner_spec(RS['main']), L['second']['z'] - 0.5, 'clip_second', bpy.context.scene.collection)
G.boolean_diff(s_ob, [clip], op='INTERSECT')
for o in list(bpy.data.objects):          # openings' linings above the roof line are clipped too
    if o.name.startswith('Op_s_dormer'):
        c2 = RF.solid_mesh(RF.inner_spec(RS['main']), L['second']['z'] - 0.5, 'clip_' + o.name, bpy.context.scene.collection)
        G.boolean_diff(o, [c2], op='INTERSECT')

ST.build_floor_slab('Slab_ground', g_fp, -0.012, 0.15, M['slab'], C_HOUSE)
ST.build_floor_slab('Slab_first', f_fp.buffer(-0.01).difference(st_main['hole']).difference(sbox(*P.HALL_VOID)), L['first']['z'] - 0.012,
                    L['first']['z'] - L['ground']['ceiling'] - 0.012, M['ceiling'], C_HOUSE)
ST.build_floor_slab('Slab_second', s_fp.buffer(-0.005).difference(st_loft['hole']), L['second']['z'] - 0.012,
                    0.288, M['ceiling'], C_HOUSE)

# first-floor partition walls stop under the second-floor slab (they poked 100 mm through the carpet, pano 19);
# exterior walls (outside the inset footprint) keep rising to the eaves
_bm = bmesh.new(); G.add_prism(_bm, s_fp.buffer(0.05, join_style=2), L['second']['z'] - 0.30, L['second']['z'] + 0.5, 0)
G.boolean_diff(f_ob, [G.obj_from_bm(_bm, 'cut_first_tops', C_HOUSE, [M['paint']])])
z_c1 = L['first']['z'] + L['first']['ceiling']
PB_VAULT = sbox(*wrect('first', 1170, 158, 1281, 312))
ST.build_floor_slab('Slab_garden_room_join', sbox(17.0, 4.24, 20.3, 10.9).difference(g_fp), -0.012, 0.15, M['slab'], C_HOUSE)

ROOMS_BY_FLOOR = {}
for fl, (U_, fp_, ob_, info_, z_, zc_, dflt) in {
        'ground': (g_U, g_fp, g_ob, g_info, 0.0, L['ground']['ceiling'], 'oak'),
        'first': (f_U, f_fp, f_ob, f_info, L['first']['z'], z_c1, 'carpet'),
        'second': (s_U, s_fp, s_ob, s_info, L['second']['z'], None, 'carpet')}.items():
    rooms = IN.rooms_for(P, plan, fl, U_, fp_, dflt)
    IN.floors(f'Floors_{fl}', rooms, info_, z_, M, C_INT, dflt)
    IN.paint_walls(ob_, rooms, M, P)
    IN.skirting(f'Skirting_{fl}', rooms, info_, z_, M, C_INT)
    if zc_:
        IN.downlights(f'Downlights_{fl}', rooms, zc_, M, C_INT, skip=('Sitting Room', 'Principal Bedroom', 'Landing'))
        IN.cornice(f'Cornice_{fl}', rooms, zc_, M, C_INT, size=0.12 if fl == 'ground' else 0.08, skip=('Principal Bedroom', 'Landing'))
    ROOMS_BY_FLOOR[fl] = rooms
    print(fl, [(r['name'], round(r['poly'].area, 1), r['finish']) for r in rooms])

# first-floor ceilings: flat at 5.45 except the vaulted principal bedroom and the landing, which has a hipped
# tray ceiling (pano 10) rising from the walls to a flat at COLLAR, with shafts up to the stair/void rooflights
COLLAR = 6.30
TRAY = (*P.px_to_world('first', 956, 281), *P.px_to_world('first', 1022, 124))
# overlaps the second-floor slab by 15 mm and sits 1 mm lower, so there is no slit (black line, pano 38) or z-fight at the seam
ST.build_floor_slab('Ceiling_first', f_fp.buffer(-0.01).difference(s_fp.buffer(-0.02)).difference(PB_VAULT).difference(sbox(*TRAY)), z_c1 + 0.05, 0.051, M['ceiling'], C_HOUSE)
tray = RF.RoofSpec('tray', *TRAY, eave=z_c1, pitch=45, cap=COLLAR)
for n in ('wing_north', 'wing_south', 'wing_core', 'main'):      # their eaves/soffits must not hang in the tray
    for ob_ in (RO[n], bpy.data.objects.get('RoofTrim_' + n)):
        G.boolean_diff(ob_, [RF.solid_mesh(tray, z_c1 - 0.05, 'clip_tr', bpy.context.scene.collection)])
lv = RF.solid_mesh(tray, z_c1 - 0.05, 'Landing_vault', C_HOUSE)
for (x0_, y0_, x1_, y1_) in ((8.15, 10.62, 10.10, 11.45), (8.30, 5.95, 9.20, 6.80)):
    bm = bmesh.new(); G.add_box(bm, x0_, y0_, z_c1 - 0.02, x1_, y1_, 8.0, 0)
    sh = G.obj_from_bm(bm, 'lv_shaft', bpy.context.scene.collection, [M['ceiling']])
    G.boolean_diff(sh, [RF.solid_mesh(RF.inner_spec(RS['wing_core']), 3.5, 'clip_lv', bpy.context.scene.collection)], op='INTERSECT')
    G.boolean_diff(lv, [sh], op='UNION')
lv.data.materials.clear(); lv.data.materials.append(M['ceiling'])
bm = bmesh.new(); bm.from_mesh(lv.data)
bmesh.ops.delete(bm, geom=[f for f in bm.faces if all(v.co.z < z_c1 - 0.04 for v in f.verts)], context='FACES')
for f in bm.faces: f.normal_flip()
bm.to_mesh(lv.data); bm.free()
_d = COLLAR - z_c1
IN.downlights('Downlights_landing', [dict(name='Landing', poly=sbox(TRAY[0] + _d, TRAY[1] + _d, TRAY[2] - _d, TRAY[3] - _d).buffer(-0.3))], COLLAR, M, C_INT, spacing=1.6)

# second floor: downlights in the flat (collar) of the main roof's inner surface
_mi = RF.inner_spec(RS['main']); zc2 = _mi.cap
_d2 = (zc2 - _mi.e) / _mi.t; _mr = RS['main'].r
flat2 = sbox(_mr[0] + _d2, _mr[1] + _d2, _mr[2] - _d2, _mr[3] - _d2)
IN.downlights('Downlights_second', [dict(r, poly=r['poly'].intersection(flat2)) for r in ROOMS_BY_FLOOR['second']], zc2, M, C_INT, spacing=1.6)
_g = P.GARDEN_ROOM; _gx = lambda px: (px - P.X0) * P.S; _gy = lambda py: (P.Y0 - py) * P.S
IN.downlights('Downlights_garden_room', [dict(name='Garden Room', poly=sbox(_gx(_g['x0']) + 0.5, _gy(_g['y1']), _gx(_g['x1']), _gy(_g['y0'])))],
              _g['height'] - 0.05, M, C_INT, spacing=1.6)   # pano 08: flat ceiling with downlights

# built-in fixtures (sanitaryware, kitchen, utility, wardrobes)
from lib import fixtures as FX
for fl, items in P.FIXTURES.items():
    kit = FX.Kit(P, M); zf = L[fl]['z']
    for kind, rect, side, kw in items:
        if kind == 'island': kit.island(fl, rect, zf, **kw)
        else: getattr(kit, kind)(fl, rect, side, zf, **kw)
    kit.finish(f'Fixtures_{fl}', C_INT)

# radiators under first/second floor windows (inner face), kitchen extractor canopy
bm = bmesh.new()
for infos, fp_, zfl in ((f_info, f_fp, L['first']['z']), (s_info, s_fp, L['second']['z'])):
    for inf in infos:
        o = inf['o']
        if o['kind'] != 'window' or o.get('sill', 0) < 0.5: continue
        a, b = inf['a'] + 0.08, inf['b'] - 0.08
        mid = (a + b) / 2
        if inf['axis'] == 'x':
            lo_in = fp_.contains(Point(mid, inf['t0'] - 0.15))
            face = inf['t0'] if lo_in else inf['t1']; d = -1 if lo_in else 1
            r0, r1 = sorted((face + d * 0.03, face + d * 0.10))
            box_ = (a, r0, b, r1)
        else:
            lo_in = fp_.contains(Point(inf['t0'] - 0.15, mid))
            face = inf['t0'] if lo_in else inf['t1']; d = -1 if lo_in else 1
            r0, r1 = sorted((face + d * 0.03, face + d * 0.10))
            box_ = (r0, a, r1, b)
        h = min(0.6, o['sill'] - 0.28)
        G.add_box(bm, box_[0], box_[1], zfl + 0.15, box_[2], box_[3], zfl + 0.15 + h, 0)
        n = int((b - a) / 0.045)
        for i in range(n):
            t = a + (i + 0.5) * (b - a) / n
            if inf['axis'] == 'x': G.add_box(bm, t - 0.008, min(box_[1], box_[3]) - 0.004 if d < 0 else box_[3], zfl + 0.18, t + 0.008, box_[1] if d < 0 else box_[3] + 0.004, zfl + 0.12 + h, 0)
            else: G.add_box(bm, box_[0] - 0.004 if d < 0 else box_[2], t - 0.008, zfl + 0.18, box_[0] if d < 0 else box_[2] + 0.004, t + 0.008, zfl + 0.12 + h, 0)
G.obj_from_bm(bm, 'Radiators', C_INT, [M['white']])
bm = bmesh.new()
hx, hy = 14.67, (P.Y0 - 169) * P.S
G.add_box(bm, hx - 0.32, hy - 0.48, L['ground']['ceiling'] - 0.32, hx + 0.32, hy + 0.48, L['ground']['ceiling'], 0)
G.add_box(bm, hx - 0.28, hy - 0.44, L['ground']['ceiling'] - 0.325, hx + 0.28, hy + 0.44, L['ground']['ceiling'] - 0.32, 1)
G.obj_from_bm(bm, 'Kitchen_extractor', C_INT, [M['white'], M['alu']])

# fireplace on the sitting-room chimney breast + pendant
IN.fireplace(((136 + 175) / 2 - P.X0) * P.S, (P.Y0 - 418) * P.S, 0.0, M, C_INT)
IN.pendant(4.0, 3.2, L['ground']['ceiling'], M, C_INT, 'Pendant_sitting')
pcx, pcy = P.px_to_world('first', 1226, 235); IN.pendant(pcx, pcy, 8.40, M, C_INT, 'Pendant_principal', drop=1.6, r=0.16)

print('stage1 done', len(bpy.data.objects))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(args.out, 'coppice_avenue.blend'))

# ---------------------------------------------------------------- render
from lib import render as R
VIEWS = {
    # name: (location, target, lens)
    'aerial':  ((-14, -10, 22), (6, 8, 2), 24),
    'aerial_rear': ((32, 26, 22), (10, 7, 2), 24),
    'front':   ((-16, 6, 1.7), (4, 7, 3), 24),
    'photo00': ((-29.5, -1.6, 1.6), (-3, 7.8, 3.4), 21),
    'garage_gable': ((-22, 6, 3.5), (-13, 11.5, 3.8), 35),
    'cut_ground': ((6, -12, 24), (9, 7, 0), 30, 2.5),
    'cut_first': ((6, -12, 27), (9, 7, 3), 30, 5.3),
    'cut_second': ((4, -6, 20), (4, 7, 5.75), 30, 8.0),
    'aerial23': ((-42, -22, 34), (-2, 8, 0), 40),
    'garden':  ((30, -4, 2.0), (12, 7, 3), 24),
    'photo17': ((34.2, 5.0, 1.6), (20.5, 8.7, 3.9), 12.5),
    'photo24': ((48, -22, 30), (17, 10, 2), 30),
    'roof24':  ((34, -13, 19), (13, 7, 5), 30),
    'top':     ((12, 4, 60), (12, 4, 0), 30),
}
if args.render:
    R.setup_world()
    for v in args.views.split(','):
        loc, tgt, lens = VIEWS[v][:3]
        zcut = VIEWS[v][3] if len(VIEWS[v]) > 3 else None
        for o in bpy.data.objects:
            if o.type != 'MESH': continue
            if zcut is None: o.hide_render = False; continue
            zmin = min((o.matrix_world @ G.Vector(c)).z for c in o.bound_box)
            o.hide_render = zmin > zcut or o.name.startswith(('Chimney', 'Downpipes', 'Roof', 'Porch', 'Rooflight', 'Dormer'))
        cam = R.camera('Cam_' + v, loc, tgt, lens)
        R.render(cam, os.path.join(args.out, f'{v}.png'), res=args.res, samples=args.samples)

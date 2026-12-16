"""Mesh construction helpers (bmesh based)."""
import bpy, bmesh, math
from mathutils import Vector, Matrix
import shapely
from shapely.geometry import Polygon, MultiPolygon, box as sbox
from shapely.ops import unary_union

def collection(name, parent=None):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(c)
    return c

def obj_from_bm(bm, name, coll, mats=()):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(m)
    ob = bpy.data.objects.new(name, me); coll.objects.link(ob)
    return ob

def add_box(bm, x0, y0, z0, x1, y1, z1, mi=0):
    if x0 > x1: x0, x1 = x1, x0
    if y0 > y1: y0, y1 = y1, y0
    if z0 > z1: z0, z1 = z1, z0
    v = [bm.verts.new(p) for p in [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                                     (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]]
    fs = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    out = []
    for f in fs:
        face = bm.faces.new([v[i] for i in f]); face.material_index = mi; out.append(face)
    return out

def add_box_m(bm, M, sx, sy, sz, mi=0, origin='min'):
    """Box of size (sx,sy,sz) placed by a 4x4 matrix M (local origin at min corner or centre)."""
    if origin == 'min': pts = [(0, 0, 0), (sx, 0, 0), (sx, sy, 0), (0, sy, 0), (0, 0, sz), (sx, 0, sz), (sx, sy, sz), (0, sy, sz)]
    else:
        hx, hy, hz = sx / 2, sy / 2, sz / 2
        pts = [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz), (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]
    v = [bm.verts.new(M @ Vector(p)) for p in pts]
    for f in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
        bm.faces.new([v[i] for i in f]).material_index = mi

def add_cyl(bm, M, r, h, seg=16, mi=0, r2=None):
    r2 = r if r2 is None else r2
    bot = [bm.verts.new(M @ Vector((r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), 0))) for i in range(seg)]
    top = [bm.verts.new(M @ Vector((r2 * math.cos(2 * math.pi * i / seg), r2 * math.sin(2 * math.pi * i / seg), h))) for i in range(seg)]
    bm.faces.new(bot[::-1]).material_index = mi; bm.faces.new(top).material_index = mi
    for i in range(seg):
        j = (i + 1) % seg
        bm.faces.new([bot[i], bot[j], top[j], top[i]]).material_index = mi

def add_prism(bm, poly, z0, z1, mi_side=0, mi_top=None, mi_bot=None):
    """Extrude a shapely Polygon (with holes) between z0 and z1 using constrained triangulation."""
    nv0 = len(bm.verts)
    _add_prism(bm, poly, z0, z1, mi_side, mi_top, mi_bot)
    bm.verts.ensure_lookup_table()
    new = bm.verts[nv0:]
    bmesh.ops.remove_doubles(bm, verts=list(new), dist=1e-6)

def _add_prism(bm, poly, z0, z1, mi_side=0, mi_top=None, mi_bot=None):
    mi_top = mi_side if mi_top is None else mi_top
    mi_bot = mi_side if mi_bot is None else mi_bot
    polys = list(poly.geoms) if isinstance(poly, MultiPolygon) else [poly]
    for p in polys:
        if p.is_empty: continue
        p = shapely.geometry.polygon.orient(p, 1.0)
        rings = [list(p.exterior.coords)[:-1]] + [list(r.coords)[:-1] for r in p.interiors]
        for ring in rings:
            n = len(ring)
            for i in range(n):
                a, b = ring[i], ring[(i + 1) % n]
                f = bm.faces.new([bm.verts.new((a[0], a[1], z0)), bm.verts.new((b[0], b[1], z0)),
                                  bm.verts.new((b[0], b[1], z1)), bm.verts.new((a[0], a[1], z1))])
                f.material_index = mi_side
        tris = shapely.constrained_delaunay_triangles(p)
        for t in tris.geoms:
            c = list(t.exterior.coords)[:3]
            # orient CCW
            area = (c[1][0] - c[0][0]) * (c[2][1] - c[0][1]) - (c[2][0] - c[0][0]) * (c[1][1] - c[0][1])
            if area < 0: c = [c[0], c[2], c[1]]
            if abs(area) < 1e-12: continue
            bm.faces.new([bm.verts.new((x, y, z1)) for x, y in c]).material_index = mi_top
            bm.faces.new([bm.verts.new((x, y, z0)) for x, y in c[::-1]]).material_index = mi_bot

def weld(bm, dist=1e-5):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)

def boolean_diff(target, cutters, solver='MANIFOLD', op='DIFFERENCE'):
    """Apply a difference boolean using a temporary collection of cutter objects."""
    if not cutters: return
    tmp = bpy.data.collections.new('_cutters_tmp')
    bpy.context.scene.collection.children.link(tmp)
    for c in cutters:
        for col in list(c.users_collection): col.objects.unlink(c)
        tmp.objects.link(c)
    mod = target.modifiers.new('cut', 'BOOLEAN'); mod.operation = op
    mod.operand_type = 'COLLECTION'; mod.collection = tmp; mod.solver = solver
    if solver == 'EXACT': mod.use_self = False; mod.use_hole_tolerant = True
    dg = bpy.context.evaluated_depsgraph_get()
    ev = target.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    old = target.data; target.modifiers.remove(mod); target.data = me
    idx = [p.material_index for p in me.polygons]
    me.materials.clear()
    for m in old.materials: me.materials.append(m)
    me.polygons.foreach_set('material_index', idx)
    me.polygons.foreach_set('use_smooth', [False] * len(me.polygons))
    bpy.data.meshes.remove(old)
    for c in list(tmp.objects):
        bpy.data.meshes.remove(c.data)
    bpy.data.collections.remove(tmp)

def cutter_box(name, x0, y0, z0, x1, y1, z1):
    bm = bmesh.new(); add_box(bm, x0, y0, z0, x1, y1, z1)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    return ob

def shade_flat(ob):
    for p in ob.data.polygons: p.use_smooth = False

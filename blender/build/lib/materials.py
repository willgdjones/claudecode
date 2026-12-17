"""Procedural materials (no external textures) for the Coppice Avenue model."""
import bpy

_cache = {}

def _new(name):
    m = bpy.data.materials.get(name)
    if m: return m, None
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree
    return m, nt

def _bsdf(nt):
    return nt.nodes['Principled BSDF']

def _worlduv(nt, sx=1.0, sz=1.0):
    """Vector (u, v, 0) with u = X+Y (axis-aligned walls) and v = Z, scaled."""
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Object'], sep.inputs[0])
    add = nt.nodes.new('ShaderNodeMath'); add.operation = 'ADD'
    nt.links.new(sep.outputs[0], add.inputs[0]); nt.links.new(sep.outputs[1], add.inputs[1])
    comb = nt.nodes.new('ShaderNodeCombineXYZ')
    mu = nt.nodes.new('ShaderNodeMath'); mu.operation = 'MULTIPLY'; mu.inputs[1].default_value = sx
    mv = nt.nodes.new('ShaderNodeMath'); mv.operation = 'MULTIPLY'; mv.inputs[1].default_value = sz
    nt.links.new(add.outputs[0], mu.inputs[0]); nt.links.new(sep.outputs[2], mv.inputs[0])
    nt.links.new(mu.outputs[0], comb.inputs[0]); nt.links.new(mv.outputs[0], comb.inputs[1])
    return comb.outputs[0]

def _bump(nt, bsdf, height_socket, strength=0.2, dist=0.01):
    b = nt.nodes.new('ShaderNodeBump'); b.inputs['Strength'].default_value = strength
    b.inputs['Distance'].default_value = dist
    nt.links.new(height_socket, b.inputs['Height']); nt.links.new(b.outputs[0], bsdf.inputs['Normal'])

def _grey_vary(nt, color_socket, scale, amount, vector=None):
    """Multiply a colour by a smooth grey noise in [1-amount, 1+amount/2] (no hue shift)."""
    n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale
    if vector is not None: nt.links.new(vector, n.inputs['Vector'])
    n.inputs['Detail'].default_value = 4.0
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = 0.3; mr.inputs['From Max'].default_value = 0.7
    mr.inputs['To Min'].default_value = 1.0 - amount; mr.inputs['To Max'].default_value = 1.0 + amount / 2
    nt.links.new(n.outputs['Fac'], mr.inputs['Value'])
    mix = nt.nodes.new('ShaderNodeVectorMath'); mix.operation = 'SCALE'
    nt.links.new(color_socket, mix.inputs[0]); nt.links.new(mr.outputs[0], mix.inputs['Scale'])
    return mix.outputs[0]

def plain(name, rgb, rough=0.5, metal=0.0, noise_bump=0.0, noise_scale=40.0, metric=False, vary=0.0):
    """metric: noise in object-space metres (for large objects) instead of normalised generated coords."""
    m, nt = _new(name)
    if nt is None: return m
    b = _bsdf(nt); b.inputs['Base Color'].default_value = (*rgb, 1)
    b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    oc = nt.nodes.new('ShaderNodeTexCoord').outputs['Object'] if metric else None
    if vary:
        c = nt.nodes.new('ShaderNodeRGB'); c.outputs[0].default_value = (*rgb, 1)
        nt.links.new(_grey_vary(nt, c.outputs[0], 0.35, vary, oc), b.inputs['Base Color'])
    if noise_bump:
        n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = noise_scale
        if oc is not None: nt.links.new(oc, n.inputs['Vector'])
        n.inputs['Detail'].default_value = 8
        _bump(nt, b, n.outputs['Fac'], noise_bump, 0.002)
    m.diffuse_color = (*rgb, 1)
    return m

def render_white():
    return plain('Render_White', (0.86, 0.85, 0.82), 0.9, noise_bump=0.25, noise_scale=120)

def paint(name='Paint_Wall', rgb=(0.89, 0.87, 0.82)):
    return plain(name, rgb, 0.7)

def brick():
    m, nt = _new('Brick_Buff')
    if nt is None: return m
    b = _bsdf(nt)
    t = nt.nodes.new('ShaderNodeTexBrick')
    t.offset = 0.5; t.squash = 1.0
    t.inputs['Scale'].default_value = 1.0
    t.inputs['Brick Width'].default_value = 0.225; t.inputs['Row Height'].default_value = 0.075
    t.inputs['Mortar Size'].default_value = 0.008; t.inputs['Bias'].default_value = 0.0
    t.inputs['Color1'].default_value = (0.42, 0.19, 0.10, 1)
    t.inputs['Color2'].default_value = (0.55, 0.31, 0.18, 1)
    t.inputs['Mortar'].default_value = (0.52, 0.48, 0.42, 1)
    nt.links.new(_worlduv(nt), t.inputs['Vector'])
    nt.links.new(_grey_vary(nt, t.outputs['Color'], 6.0, 0.25), b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.92
    inv = nt.nodes.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
    nt.links.new(t.outputs['Fac'], inv.inputs[1])
    _bump(nt, b, inv.outputs[0], 0.6, 0.004)
    m.diffuse_color = (0.66, 0.47, 0.34, 1)
    return m

def roof_tile():
    m, nt = _new('Roof_PlainTile')
    if nt is None: return m
    b = _bsdf(nt)
    t = nt.nodes.new('ShaderNodeTexBrick'); t.offset = 0.5; t.inputs['Scale'].default_value = 1.0
    t.inputs['Brick Width'].default_value = 0.165; t.inputs['Row Height'].default_value = 0.075
    t.inputs['Mortar Size'].default_value = 0.004
    t.inputs['Color1'].default_value = (0.33, 0.19, 0.12, 1); t.inputs['Color2'].default_value = (0.44, 0.27, 0.17, 1)   # weathered brown plain tile (image-00)
    t.inputs['Mortar'].default_value = (0.10, 0.06, 0.04, 1)
    nt.links.new(_worlduv(nt, 1.0, 1.0), t.inputs['Vector'])
    nt.links.new(_grey_vary(nt, t.outputs['Color'], 1.5, 0.35), b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.85
    inv = nt.nodes.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
    nt.links.new(t.outputs['Fac'], inv.inputs[1])
    _bump(nt, b, inv.outputs[0], 0.8, 0.01)
    m.diffuse_color = (0.5, 0.26, 0.16, 1)
    return m

def oak_floor(name='Floor_Oak', light=1.0, along='y'):
    """Wide-plank oiled oak; boards run along world `along` (planks 2.2 m x 0.22 m), grain streaks along the boards."""
    m, nt = _new(name)
    if nt is None: return m
    b = _bsdf(nt)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Object'], sep.inputs[0])
    sw = nt.nodes.new('ShaderNodeCombineXYZ')
    a_, b_ = (1, 0) if along == 'y' else (0, 1)
    nt.links.new(sep.outputs[a_], sw.inputs[0]); nt.links.new(sep.outputs[b_], sw.inputs[1]); nt.links.new(sep.outputs[2], sw.inputs[2])
    t = nt.nodes.new('ShaderNodeTexBrick'); t.offset = 0.37; t.offset_frequency = 1; t.inputs['Scale'].default_value = 1.0
    t.inputs['Brick Width'].default_value = 2.2; t.inputs['Row Height'].default_value = 0.22
    t.inputs['Mortar Size'].default_value = 0.0012; t.inputs['Bias'].default_value = 0.0
    t.inputs['Color1'].default_value = (0.44 * light, 0.235 * light, 0.095 * light, 1)
    t.inputs['Color2'].default_value = (0.52 * light, 0.295 * light, 0.125 * light, 1)
    t.inputs['Mortar'].default_value = (0.20, 0.11, 0.05, 1)
    nt.links.new(sw.outputs[0], t.inputs['Vector'])
    # grain: noise stretched along the boards
    mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (0.6, 45.0, 1.0)
    nt.links.new(sw.outputs[0], mp.inputs['Vector'])
    n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 1.5; n.inputs['Detail'].default_value = 8
    n.inputs['Distortion'].default_value = 0.6
    nt.links.new(mp.outputs[0], n.inputs['Vector'])
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['To Min'].default_value = 0.78; mr.inputs['To Max'].default_value = 1.12
    nt.links.new(n.outputs['Fac'], mr.inputs['Value'])
    vm = nt.nodes.new('ShaderNodeVectorMath'); vm.operation = 'SCALE'
    nt.links.new(t.outputs['Color'], vm.inputs[0]); nt.links.new(mr.outputs[0], vm.inputs['Scale'])
    nt.links.new(vm.outputs[0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.42
    inv = nt.nodes.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
    nt.links.new(t.outputs['Fac'], inv.inputs[1])
    _bump(nt, b, inv.outputs[0], 0.35, 0.001)
    m.diffuse_color = (0.55, 0.32, 0.13, 1)
    return m

def carpet(name='Carpet', rgb=(0.66, 0.59, 0.48)):
    return plain(name, rgb, 0.98, noise_bump=0.5, noise_scale=400)

def tiles(name='Tile_Porcelain', rgb=(0.82, 0.81, 0.78), size=0.6, grout=(0.6, 0.6, 0.58)):
    m, nt = _new(name)
    if nt is None: return m
    b = _bsdf(nt)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    t = nt.nodes.new('ShaderNodeTexBrick'); t.offset = 0.0; t.inputs['Scale'].default_value = 1.0
    t.inputs['Brick Width'].default_value = size; t.inputs['Row Height'].default_value = size
    t.inputs['Mortar Size'].default_value = 0.003
    t.inputs['Color1'].default_value = (*rgb, 1); t.inputs['Color2'].default_value = (rgb[0] * 0.97, rgb[1] * 0.97, rgb[2] * 0.97, 1)
    t.inputs['Mortar'].default_value = (*grout, 1)
    nt.links.new(tc.outputs['Object'], t.inputs['Vector'])
    nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.25
    m.diffuse_color = (*rgb, 1)
    return m

def glass():
    m, nt = _new('Glass')
    if nt is None: return m
    b = _bsdf(nt)
    b.inputs['Base Color'].default_value = (0.9, 0.95, 0.95, 1)
    b.inputs['Roughness'].default_value = 0.0
    b.inputs['Transmission Weight'].default_value = 1.0
    b.inputs['IOR'].default_value = 1.45
    m.diffuse_color = (0.6, 0.75, 0.8, 0.3)
    return m

def joinery():          # external windows/doors: pale blue-grey paint
    return plain('Paint_Joinery', (0.47, 0.53, 0.55), 0.45)

def white_wood():
    return plain('Paint_WhiteWood', (0.86, 0.86, 0.84), 0.4)

def stone():
    return plain('Stone_Recon', (0.80, 0.76, 0.68), 0.85, noise_bump=0.3, noise_scale=60)

def lead():
    return plain('Lead_Grey', (0.16, 0.17, 0.18), 0.6, metal=0.0, noise_bump=0.05, noise_scale=8)

def zinc():
    return plain('Zinc_Grey', (0.27, 0.30, 0.32), 0.5, metal=0.2)

def alu_grey():
    return plain('Alu_Grey', (0.30, 0.34, 0.36), 0.4, metal=0.35)

def black_metal():
    return plain('Metal_Black', (0.03, 0.03, 0.03), 0.4, metal=0.6)

def stain_wood():
    m, nt = _new('Timber_Stained')
    if nt is None: return m
    b = _bsdf(nt)
    w = nt.nodes.new('ShaderNodeTexWave'); w.wave_type = 'BANDS'; w.bands_direction = 'Z'
    w.inputs['Scale'].default_value = 12; w.inputs['Distortion'].default_value = 6
    cr = nt.nodes.new('ShaderNodeValToRGB')
    cr.color_ramp.elements[0].color = (0.18, 0.09, 0.04, 1); cr.color_ramp.elements[1].color = (0.32, 0.17, 0.08, 1)
    nt.links.new(w.outputs['Fac'], cr.inputs[0]); nt.links.new(cr.outputs[0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.55
    m.diffuse_color = (0.28, 0.15, 0.07, 1)
    return m

def paving():
    m, nt = _new('Paving_Block')
    if nt is None: return m
    b = _bsdf(nt)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    t = nt.nodes.new('ShaderNodeTexBrick'); t.offset = 0.5; t.inputs['Scale'].default_value = 1.0
    t.inputs['Brick Width'].default_value = 0.2; t.inputs['Row Height'].default_value = 0.1
    t.inputs['Mortar Size'].default_value = 0.004
    t.inputs['Color1'].default_value = (0.085, 0.055, 0.035, 1); t.inputs['Color2'].default_value = (0.16, 0.105, 0.068, 1)
    t.inputs['Mortar'].default_value = (0.30, 0.27, 0.21, 1)
    nt.links.new(tc.outputs['Object'], t.inputs['Vector'])
    nt.links.new(_grey_vary(nt, t.outputs['Color'], 0.6, 0.35), b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.9
    m.diffuse_color = (0.48, 0.29, 0.2, 1)
    return m

def patio():
    """Riven Indian sandstone flags (image-17): mixed buff/grey/pink, ~0.9x0.6 m, darker joints."""
    m, nt = _new('Patio_Sandstone')
    if nt is None: return m
    b = _bsdf(nt)
    oc = nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    t = nt.nodes.new('ShaderNodeTexBrick'); t.offset = 0.37; t.offset_frequency = 1; t.squash = 0.65; t.squash_frequency = 3
    t.inputs['Scale'].default_value = 1.0
    t.inputs['Brick Width'].default_value = 0.88; t.inputs['Row Height'].default_value = 0.58
    t.inputs['Mortar Size'].default_value = 0.022; t.inputs['Mortar Smooth'].default_value = 0.3; t.inputs['Bias'].default_value = 0.0
    t.inputs['Color1'].default_value = (0.36, 0.31, 0.25, 1); t.inputs['Color2'].default_value = (0.58, 0.50, 0.40, 1)
    t.inputs['Mortar'].default_value = (0.20, 0.18, 0.15, 1)
    nt.links.new(oc, t.inputs['Vector'])
    # riven surface: low-frequency mottling (pink/grey) + fine grain bump
    mot = nt.nodes.new('ShaderNodeTexNoise'); mot.inputs['Scale'].default_value = 2.5; mot.inputs['Detail'].default_value = 6
    nt.links.new(oc, mot.inputs['Vector'])
    cr = nt.nodes.new('ShaderNodeValToRGB')
    cr.color_ramp.elements[0].color = (0.72, 0.78, 0.84, 1); cr.color_ramp.elements[1].color = (1.10, 0.96, 0.86, 1)
    nt.links.new(mot.outputs['Fac'], cr.inputs[0])
    mul = nt.nodes.new('ShaderNodeMix'); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'; mul.inputs['Factor'].default_value = 1.0
    nt.links.new(_grey_vary(nt, t.outputs['Color'], 1.3, 0.3, oc), mul.inputs[6]); nt.links.new(cr.outputs[0], mul.inputs[7])
    nt.links.new(mul.outputs[2], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.88
    g = nt.nodes.new('ShaderNodeTexNoise'); g.inputs['Scale'].default_value = 14; g.inputs['Detail'].default_value = 10
    nt.links.new(oc, g.inputs['Vector'])
    h = nt.nodes.new('ShaderNodeMath'); h.operation = 'MULTIPLY'
    nt.links.new(t.outputs['Fac'], h.inputs[0]); nt.links.new(g.outputs['Fac'], h.inputs[1])
    inv = nt.nodes.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'
    nt.links.new(g.outputs['Fac'], inv.inputs[0]); nt.links.new(t.outputs['Fac'], inv.inputs[1])
    _bump(nt, b, inv.outputs[0], 0.5, 0.01)
    m.diffuse_color = (0.55, 0.49, 0.40, 1)
    return m

def grass():
    m, nt = _new('Grass')
    if nt is None: return m
    b = _bsdf(nt)
    oc = nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 0.6; n.inputs['Detail'].default_value = 6
    nt.links.new(oc, n.inputs['Vector'])
    fb = nt.nodes.new('ShaderNodeTexNoise'); fb.inputs['Scale'].default_value = 90; nt.links.new(oc, fb.inputs['Vector'])
    _bump(nt, b, fb.outputs['Fac'], 0.5, 0.01)
    cr = nt.nodes.new('ShaderNodeValToRGB')
    cr.color_ramp.elements[0].color = (0.035, 0.085, 0.022, 1); cr.color_ramp.elements[1].color = (0.085, 0.165, 0.038, 1)
    nt.links.new(n.outputs['Fac'], cr.inputs[0])
    # mowing stripes (image-24): bands ~1.1 m wide running along the garden (x)
    sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(oc, sep.inputs[0])
    sw = nt.nodes.new('ShaderNodeMath'); sw.operation = 'PINGPONG'; sw.inputs[1].default_value = 1.1
    nt.links.new(sep.outputs[1], sw.inputs[0])
    st = nt.nodes.new('ShaderNodeMath'); st.operation = 'GREATER_THAN'; st.inputs[1].default_value = 0.55
    nt.links.new(sw.outputs[0], st.inputs[0])
    sm = nt.nodes.new('ShaderNodeMapRange'); sm.inputs['To Min'].default_value = 0.93; sm.inputs['To Max'].default_value = 1.04
    nt.links.new(st.outputs[0], sm.inputs['Value'])
    sc = nt.nodes.new('ShaderNodeVectorMath'); sc.operation = 'SCALE'
    nt.links.new(cr.outputs[0], sc.inputs[0]); nt.links.new(sm.outputs[0], sc.inputs['Scale'])
    nt.links.new(sc.outputs[0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.95
    m.diffuse_color = (0.18, 0.33, 0.06, 1)
    return m

def _tile_grey():
    m = roof_tile().copy(); m.name = 'Roof_Tile_Grey'
    t = [n for n in m.node_tree.nodes if n.type == 'TEX_BRICK'][0]
    t.inputs['Color1'].default_value = (0.20, 0.19, 0.18, 1); t.inputs['Color2'].default_value = (0.27, 0.26, 0.24, 1)
    return m

def all_core():
    return dict(render=render_white(), brick=brick(), tile=roof_tile(), paint=paint(),
                ceiling=paint('Paint_Ceiling', (0.92, 0.92, 0.91)), oak=oak_floor(), oak_x=oak_floor('Floor_Oak_X', along='x'), carpet=carpet(),
                ptile=tiles(), glass=glass(), joinery=joinery(), white=white_wood(), stone=stone(),
                lead=lead(), zinc=zinc(), alu=alu_grey(), black=black_metal(), timber=stain_wood(),
                paving=paving(), patio=patio(), grass=grass(),
                slab=plain('Concrete', (0.5, 0.5, 0.48), 0.9),
                skirting=plain('Paint_Skirting', (0.9, 0.9, 0.88), 0.35),
                chrome=plain('Chrome', (0.85, 0.86, 0.88), 0.08, metal=1.0),
                bark=bark(), mulch=mulch(), tarmac=tarmac(), solar=solar(),
                tile_grey=_tile_grey(),
                field=plain('Field_Tilled', (0.36, 0.28, 0.18), 0.95, noise_bump=0.8, noise_scale=3, metric=True, vary=0.35),
                leaf_dark=foliage('Leaf_Dark', (0.035, 0.07, 0.025)), leaf_mid=foliage('Leaf_Mid', (0.07, 0.13, 0.035)),
                leaf_light=foliage('Leaf_Light', (0.14, 0.22, 0.05)), leaf_gold=foliage('Leaf_Gold', (0.30, 0.27, 0.07)),
                leaf_grey=foliage('Leaf_Grey', (0.12, 0.14, 0.10)), leaf_purple=foliage('Leaf_Purple', (0.12, 0.05, 0.05)),
                leaf_bloom=foliage('Leaf_Bloom', (0.36, 0.36, 0.24), clump=30))

def foliage(name, rgb, clump=14.0):
    """Leaf mass: clumpy colour/bump noise, slightly translucent."""
    m, nt = _new(name)
    if nt is None: return m
    b = _bsdf(nt)
    tc = nt.nodes.new('ShaderNodeTexCoord'); oc = tc.outputs['Object']      # metres
    c = nt.nodes.new('ShaderNodeRGB'); c.outputs[0].default_value = (*rgb, 1)
    # leaf-scale speckle (dark gaps between leaves) on top of clump-scale variation
    v = nt.nodes.new('ShaderNodeTexVoronoi'); v.inputs['Scale'].default_value = 22
    nt.links.new(oc, v.inputs['Vector'])
    sp = nt.nodes.new('ShaderNodeMapRange'); sp.inputs['From Min'].default_value = 0.0; sp.inputs['From Max'].default_value = 0.5
    sp.inputs['To Min'].default_value = 0.45; sp.inputs['To Max'].default_value = 1.15
    nt.links.new(v.outputs['Distance'], sp.inputs['Value'])
    cv = _grey_vary(nt, c.outputs[0], 1.2, 0.5, oc)
    mul = nt.nodes.new('ShaderNodeVectorMath'); mul.operation = 'SCALE'
    nt.links.new(cv, mul.inputs[0]); nt.links.new(sp.outputs[0], mul.inputs['Scale'])
    nt.links.new(mul.outputs[0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.75
    n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 4; n.inputs['Detail'].default_value = 8
    nt.links.new(oc, n.inputs['Vector'])
    add = nt.nodes.new('ShaderNodeMath'); add.operation = 'ADD'
    nt.links.new(v.outputs['Distance'], add.inputs[0]); nt.links.new(n.outputs['Fac'], add.inputs[1])
    _bump(nt, b, add.outputs[0], 0.6, 0.02)
    # translucency: mix in a translucent BSDF
    out = nt.nodes['Material Output']
    tr = nt.nodes.new('ShaderNodeBsdfTranslucent'); tr.inputs['Color'].default_value = (rgb[0] * 0.8, rgb[1] * 1.1, rgb[2] * 0.5, 1)
    mx = nt.nodes.new('ShaderNodeMixShader'); mx.inputs['Fac'].default_value = 0.18
    nt.links.new(b.outputs[0], mx.inputs[1]); nt.links.new(tr.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs['Surface'])
    m.diffuse_color = (*rgb, 1)
    return m

def bark():
    return plain('Bark', (0.16, 0.13, 0.10), 0.9, noise_bump=0.6, noise_scale=30)

def mulch():
    return plain('Bark_Mulch', (0.11, 0.07, 0.045), 0.95, noise_bump=0.7, noise_scale=12, metric=True, vary=0.4)

def tarmac():
    return plain('Tarmac', (0.12, 0.12, 0.12), 0.85, noise_bump=0.3, noise_scale=30, metric=True, vary=0.3)

def solar():
    """Black mono PV: cells grid, glossy glass."""
    m, nt = _new('Solar_PV')
    if nt is None: return m
    b = _bsdf(nt)
    t = nt.nodes.new('ShaderNodeTexBrick'); t.offset = 0.0; t.inputs['Scale'].default_value = 1.0
    t.inputs['Brick Width'].default_value = 0.156; t.inputs['Row Height'].default_value = 0.156
    t.inputs['Mortar Size'].default_value = 0.004
    t.inputs['Color1'].default_value = (0.012, 0.014, 0.02, 1); t.inputs['Color2'].default_value = (0.015, 0.017, 0.024, 1)
    t.inputs['Mortar'].default_value = (0.08, 0.08, 0.09, 1)
    nt.links.new(_worlduv(nt, 1.0, 1.0), t.inputs['Vector'])
    nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.08
    m.diffuse_color = (0.02, 0.02, 0.03, 1)
    return m

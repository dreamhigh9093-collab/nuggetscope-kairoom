"""Kai's Room engine (NuggetScope v5): any job script -> 3D frames, rendered with Blender EEVEE on the laptop.
usage: blender -b -P scene.py -- <project> [res=1.0] [frames: all | a-b | a,b,c (stills -> review/)] [save.blend]
Reads <project>/script.json (the job, see JOB_FORMAT.md), data/lines.json, words.json, visemes.json, cards/*.png.
Writes frames/####.jpg at 30 fps (or review/t_####.jpg for stills)."""
import bpy, math, json, sys, os, random
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from anchors import Timeline

argv = sys.argv[sys.argv.index('--') + 1:]
ROOT = argv[0]; RES = float(argv[1]) if len(argv) > 1 else 1.0
FR = argv[2] if len(argv) > 2 and argv[2] != 'all' else None
SAVE = argv[3] if len(argv) > 3 else None
FPS = 30
S = json.load(open(f'{ROOT}/script.json', encoding='utf-8-sig'))
TL = Timeline(json.load(open(f'{ROOT}/data/lines.json')), json.load(open(f'{ROOT}/data/words.json')))
try: VIS = json.load(open(f'{ROOT}/data/visemes.json'))['mouthCues']
except Exception: VIS = []
DUR = TL.DUR; LN = TL.LN; CUT = TL.CUT; NL = len(LN)
NF = int(DUR * FPS)
D2R = math.pi / 180
random.seed(7)
SHOT = [ln.get('shot', {}) for ln in S['lines']]

def A(a, li, default='L'): return TL.at(a, li, default)
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def ease(x): x = clamp(x); return x * x * (3 - 2 * x)
def eob(x):  # ease out back
    x = clamp(x); c = 1.7; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2
def lerp(a, b, k): return a + (b - a) * k
def deg(v): return [x * D2R for x in v]

# ---------------------------------------------------------------- render setup
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
for eng in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE'):
    try: sc.render.engine = eng; break
    except Exception: pass
sc.render.resolution_x, sc.render.resolution_y = int(1080 * RES), int(1920 * RES)
sc.render.fps = FPS; sc.frame_start = 0; sc.frame_end = NF - 1
if FR and '-' in FR: a, b = FR.split('-'); sc.frame_start, sc.frame_end = int(a), int(b)
sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 92
sc.render.filepath = f'{ROOT}/frames/'
try: sc.eevee.taa_render_samples = 16
except Exception: pass
for k, v in (('use_raytracing', True), ('use_shadows', True)):
    try: setattr(sc.eevee, k, v)
    except Exception: pass
try: sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Punchy'
except Exception: sc.view_settings.view_transform = 'Standard'
world = bpy.data.worlds.new('w'); sc.world = world; world.use_nodes = True
WBG = world.node_tree.nodes['Background']

# ---------------------------------------------------------------- builders
def mat(name, col, rough=.55, emit=0.0, spec=.3):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough
    try: b.inputs['Specular IOR Level'].default_value = spec
    except Exception: pass
    if emit: b.inputs['Emission Color'].default_value = (*col, 1); b.inputs['Emission Strength'].default_value = emit
    return m

def img_mat(name, path, emit=.12):
    # printed paper lit by the room (a little emission only keeps it readable at night); dithered alpha so it casts shadows
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    tx = nt.nodes.new('ShaderNodeTexImage'); tx.image = bpy.data.images.load(path)
    nt.links.new(tx.outputs['Color'], b.inputs['Base Color']); nt.links.new(tx.outputs['Color'], b.inputs['Emission Color'])
    nt.links.new(tx.outputs['Alpha'], b.inputs['Alpha']); b.inputs['Emission Strength'].default_value = emit
    b.inputs['Roughness'].default_value = .82
    try: b.inputs['Specular IOR Level'].default_value = .15
    except Exception: pass
    for attr, val in (('surface_render_method', 'DITHERED'), ('blend_method', 'HASHED')):
        try: setattr(m, attr, val); break
        except Exception: pass
    return m

def _fin(o, m, parent, loc, rot, scale, smooth=True):
    if m: o.data.materials.append(m)
    if parent: o.parent = parent
    o.location = loc; o.rotation_euler = deg(rot); o.scale = scale
    if smooth and o.type == 'MESH':
        for p in o.data.polygons: p.use_smooth = True
    return o
def sphere(loc, r, m, parent=None, scale=(1, 1, 1), rot=(0, 0, 0), seg=32):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, radius=r, location=(0, 0, 0))
    return _fin(bpy.context.object, m, parent, loc, rot, scale)
def cyl(loc, r, depth, m, parent=None, scale=(1, 1, 1), rot=(0, 0, 0), verts=32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=(0, 0, 0))
    o = _fin(bpy.context.object, m, parent, loc, rot, scale)
    md = o.modifiers.new('b', 'BEVEL'); md.width = min(r, depth) * .3; md.segments = 3; md.limit_method = 'ANGLE'
    return o
def box(loc, size, m, parent=None, rot=(0, 0, 0), bevel=.05):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
    o = bpy.context.object; o.scale = size; bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o = _fin(o, m, parent, loc, rot, (1, 1, 1))
    if bevel: md = o.modifiers.new('b', 'BEVEL'); md.width = bevel; md.segments = 4
    return o
def cone(loc, r1, r2, depth, m, parent=None, rot=(0, 0, 0), verts=32):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2, depth=depth, location=(0, 0, 0))
    return _fin(bpy.context.object, m, parent, loc, rot, (1, 1, 1))
def torus(loc, R, r, m, parent=None, rot=(0, 0, 0), scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, location=(0, 0, 0))
    return _fin(bpy.context.object, m, parent, loc, rot, scale)
def plane(loc, w, h, m, parent=None):
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0))
    o = bpy.context.object; o.scale = (w, h, 1); bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return _fin(o, m, parent, loc, (90, 0, 0), (1, 1, 1), smooth=False)
def empty(name, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None); sc.collection.objects.link(o)
    if parent: o.parent = parent
    o.location = loc; return o
def curve(pts, m, parent, loc, bevel=.024):
    cu = bpy.data.curves.new('c', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = bevel; cu.bevel_resolution = 4
    sp = cu.splines.new('BEZIER'); sp.bezier_points.add(len(pts) - 1)
    for p, (x, y, z) in zip(sp.bezier_points, pts): p.co = (x, y, z); p.handle_left_type = p.handle_right_type = 'AUTO'
    o = bpy.data.objects.new('c', cu); sc.collection.objects.link(o); o.data.materials.append(m)
    o.parent = parent; o.location = loc; return o
def rod(a, b, r, m, parent=None):   # a thin cylinder from point a to point b (legs, poles)
    a, b = Vector(a), Vector(b); d = b - a
    o = cyl(tuple((a + b) / 2), r, d.length, m, parent); o.rotation_euler = d.to_track_quat('Z', 'Y').to_euler(); return o
FONT3D = None
def text(s, loc, size, m, rot=(90, 0, 0), extrude=.02, parent=None):
    global FONT3D
    cu = bpy.data.curves.new('t', 'FONT'); cu.body = s; cu.size = size; cu.extrude = extrude; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'
    try:
        FONT3D = FONT3D or bpy.data.fonts.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'fonts', 'Inter-Black.otf'))
        cu.font = FONT3D
    except Exception: pass
    o = bpy.data.objects.new('t', cu); sc.collection.objects.link(o); o.data.materials.append(m)
    if parent: o.parent = parent
    o.location = loc; o.rotation_euler = deg(rot); return o

# ---------------------------------------------------------------- materials
SKIN = mat('skin', (.9, .54, .35), .5); SKIN2 = mat('skin2', (.84, .46, .3), .5)
HAIR = mat('hair', (.05, .035, .03), .45)
HOOD = mat('hood', (.03, .52, .58), .7); HOOD2 = mat('hood2', (.02, .38, .44), .7)
PANTS = mat('pants', (.07, .08, .14), .7)
WHITE = mat('white', (.95, .95, .95), .35); BLACK = mat('black', (.01, .01, .015), .2, spec=.6)
SHINE = mat('shine', (1, 1, 1), .2, emit=3); MOUTH = mat('mouth', (.1, .02, .025), .5)
RED = mat('red', (.85, .06, .05), .5)
STUB = mat('stubble', (.62, .44, .34), .8); IRIS = mat('iris', (.16, .09, .045), .25, spec=.6)
FRAME = mat('frame', (.05, .05, .06), .3, spec=.6); SOLE = mat('sole', (.95, .95, .95), .6)
INK = mat('ink', (.03, .06, .1), .5)
PCOL = dict(gold=(1, .7, .1), red=(.9, .08, .05), blue=(.1, .4, 1), teal=(.03, .6, .66), green=(.15, .7, .25), white=(.95, .95, .95),
            pink=(1, .3, .55), orange=(1, .42, .06), purple=(.5, .25, 1))
_PM = {}
def pmat(c, emit=.25):
    emit *= .25    # props are lit by the room; strong self-glow made them look pasted on
    key = (c, emit)
    if key not in _PM: _PM[key] = mat('p_' + c + str(emit), PCOL.get(c, PCOL['gold']), .4, emit=emit)
    return _PM[key]

# ---------------------------------------------------------------- Kai v5 (locked design: late-20s man, glasses, quiff, stubble, teal hoodie)
HIPZ = 1.6
kai = empty('kai'); hips = empty('hips', (0, 0, HIPZ), kai)
box((0, 0, .55), (1.16, .62, 1.15), HOOD, hips, bevel=.3)
sphere((0, 0, 1.0), .5, HOOD, hips, scale=(1.18, .62, .42))
box((0, -.3, .3), (.66, .06, .32), HOOD2, hips, bevel=.08)
box((0, -.315, .72), (.025, .02, .7), HOOD2, hips, bevel=0)
for x in (-.12, .12): cyl((x, -.32, .95), .016, .34, WHITE, hips)
box((0, 0, -.04), (1.0, .56, .2), PANTS, hips, bevel=.08)
for nm, x in (('A', .25), ('B', -.25)):
    lp = empty('leg' + nm, (x, 0, 0), hips)
    cyl((0, 0, -.72), .19, 1.42, PANTS, lp)
    sphere((0, -.1, -1.5), .2, WHITE, lp, scale=(1, 1.6, .55))
    box((0, -.1, -1.58), (.36, .62, .06), SOLE, lp, bevel=.03)
SH, EL = {}, {}
for nm, x in (('A', .64), ('B', -.64)):
    s = empty('sh' + nm, (x, 0, 1.02), hips); SH[nm] = s
    sphere((0, 0, 0), .2, HOOD, s); cyl((0, 0, -.31), .135, .62, HOOD, s)
    e = empty('el' + nm, (0, 0, -.62), s); EL[nm] = e
    sphere((0, 0, 0), .125, HOOD, e); cyl((0, 0, -.27), .12, .54, HOOD, e)
    torus((0, 0, -.5), .115, .035, HOOD2, e)
    sphere((0, 0, -.64), .12, SKIN, e, scale=(.85, .6, 1.25))
    sphere((.07 if nm == 'A' else -.07, -.05, -.6), .05, SKIN, e, scale=(.8, .8, 1.5))
neck = empty('neck', (0, 0, 1.12), hips)
cyl((0, .02, .08), .2, .24, SKIN, neck)
torus((0, .1, 0), .36, .12, HOOD2, neck, scale=(1, 1, .6))
R = .45
head = empty('head', (0, 0, .14), neck); head.scale = (1.12, 1.12, 1.12)
sphere((0, 0, .47), R, SKIN, head, scale=(.93, .95, 1.07))
sphere((0, -.035, .2), .36, STUB, head, scale=(.98, .93, .62))
for x in (-.43, .43): sphere((x, .03, .45), .1, SKIN, head, scale=(.5, .8, 1.2))
sphere((0, -.425, .4), .06, SKIN2, head, scale=(.75, .85, 1.35))
sphere((0, .14, .76), .46, HAIR, head, scale=(1.0, 1.0, .78))
for x, z, rz in ((-.2, .9, 20), (-.05, .93, 10), (.1, .92, 0), (.24, .87, -10)):
    sphere((x, -.16 + abs(x) * .2, z + .07), .2, HAIR, head, scale=(1.15, .95, .58), rot=(30, 0, rz + 35))
for x in (-.41, .41): sphere((x, .08, .66), .12, HAIR, head, scale=(.35, 1.3, .8))
EYE, PUP, BROW, PUP0, BROW0 = {}, {}, {}, {}, {}
for nm, x in (('A', .16), ('B', -.16)):
    ep = empty('eye' + nm, (x, -.385, .5), head); EYE[nm] = ep
    sphere((0, 0, 0), .085, WHITE, ep, scale=(1.15, .5, .85))
    pp = empty('pup' + nm, (0, -.033, 0), ep); PUP[nm] = pp; PUP0[nm] = (0, -.033, 0)
    sphere((0, 0, 0), .052, IRIS, pp, scale=(1, .5, 1)); sphere((0, -.012, 0), .026, BLACK, pp, scale=(1, .5, 1))
    sphere((.018, -.03, .022), .013, SHINE, pp)
    BROW0[nm] = (x, -.425, .615); BROW[nm] = box(BROW0[nm], (.2, .055, .05), HAIR, head, bevel=.018)
    torus((x, -.455, .5), .105, .011, FRAME, head, rot=(90, 0, 0), scale=(1.12, 1, .82))
    cyl((x * 2.65, -.2, .52), .01, .5, FRAME, head, rot=(90, 0, 0))
cyl((0, -.46, .52), .01, .1, FRAME, head, rot=(0, 90, 0))
MO = {}
mo = empty('mouth', (0, -.415, .27), head)
MO['smile'] = curve([(-.12, 0, .025), (0, -.008, -.03), (.12, 0, .025)], MOUTH, mo, (0, 0, 0), bevel=.017)
MO['smug'] = curve([(-.11, 0, -.008), (.02, -.008, -.02), (.12, 0, .035)], MOUTH, mo, (0, 0, 0), bevel=.017)
MO['flat'] = curve([(-.1, 0, 0), (0, -.008, -.004), (.1, 0, 0)], MOUTH, mo, (0, 0, 0), bevel=.017)
MO['sad'] = curve([(-.1, 0, -.02), (0, -.008, .015), (.1, 0, -.02)], MOUTH, mo, (0, 0, 0), bevel=.017)
for nm, (rx, rz) in {'small': (.055, .035), 'mid': (.075, .06), 'big': (.09, .095), 'round': (.05, .055)}.items():
    o = sphere((0, 0, 0), 1, MOUTH, mo, scale=(rx, .025, rz)); MO[nm] = o
    sphere((0, -.008, -rz * .45), 1, mat('tongue' + nm, (.85, .3, .3), .6), o, scale=(.6, .5, .35))
    box((0, -.012, rz * .55), (1.3, .3, .28), WHITE, o, bevel=0)
MO_BASE = {k: tuple(o.scale) for k, o in MO.items()}

# ---------------------------------------------------------------- Kai's Room (home set: height chart, window, bed, lamp, poster, rug)
WALL = mat('wall', (.93, .82, .66), .8); WALL2 = mat('wall2', (.86, .74, .6), .8)
FLOOR = mat('floor', (.5, .3, .17), .45, spec=.5); WOOD = mat('wood', (.42, .24, .12), .5)
CREAM = mat('cream', (.97, .95, .88), .6); RUG = mat('rug', (.15, .35, .6), .9)
BED1 = mat('sheet', (.96, .96, .98), .7); BLANKET = mat('blanket', (.95, .55, .2), .85)
GLASS = mat('glass', (1, .78, .5), .3, emit=2.5); GLASS_N = GLASS.node_tree.nodes['Principled BSDF']
MOON = mat('moon', (1, .97, .85), .5, emit=4)
LAMP = mat('lamp', (1, .85, .55), .5, emit=0); LAMP_N = LAMP.node_tree.nodes['Principled BSDF']
box((0, 0, -.05), (30, 30, .1), FLOOR, bevel=0)
for i in range(-12, 13): box((i * .55, 0, .001), (.012, 30, .004), WOOD, bevel=0)
box((0, 2.55, 4), (30, .1, 8), WALL, bevel=0); box((-3.3, 0, 4), (.1, 30, 8), WALL2, bevel=0)
box((0, 2.48, .12), (30, .06, .24), CREAM, bevel=.01)
cyl((-.4, .4, .006), 1.5, .012, RUG, scale=(1.3, .8, 1))
WX, WZ = 1.25, 2.55
box((WX, 2.47, WZ), (1.7, .1, 1.9), CREAM, bevel=.03); box((WX, 2.43, WZ), (1.5, .02, 1.7), GLASS, bevel=0)
box((WX, 2.4, WZ), (.07, .05, 1.7), CREAM, bevel=.01); box((WX, 2.4, WZ), (1.5, .05, .07), CREAM, bevel=.01)
box((WX, 2.3, WZ - 1.0), (1.9, .3, .08), CREAM, bevel=.02)
moon = sphere((WX + .35, 2.42, WZ + .4), .22, MOON, scale=(1, .2, 1))
CX = -2.15
box((CX, 2.47, 2.35), (.8, .05, 4.4), CREAM, bevel=.02)
for k in range(19):
    z = .3 + k * .23; box((CX - .1 if k % 2 else CX - .15, 2.43, z), (.45 if k % 2 else .35, .02, .025), BLACK, bevel=0)
for k, s_ in enumerate(('100', '150', '200')): text(s_, (CX + .23, 2.42, .45 + k * 1.6), .17, BLACK)
box((-2.75, 1.6, .5), (.6, .6, 1.0), WOOD, bevel=.04); cyl((-2.75, 1.6, 1.25), .04, .5, BLACK)
cone((-2.75, 1.6, 1.62), .32, .18, .36, LAMP)
box((-.4, 2.47, 3.3), (1.0, .03, 1.3), mat('poster', (.12, .1, .3), .6), bevel=.01)
star = mat('star', (1, .85, .2), .4, emit=1.5)
for i in range(7): sphere((-.4 + random.uniform(-.4, .4), 2.44, 3.3 + random.uniform(-.5, .5)), .04, star, scale=(1, .3, 1))
sphere((-.25, 2.43, 3.45), .22, mat('planet', (.95, .45, .25), .5), scale=(1, .3, 1))
BX, BY = 2.95, 1.45
box((BX, BY, .22), (4.4, 1.7, .44), WOOD, bevel=.06); box((BX, BY, .58), (4.3, 1.6, .3), BED1, bevel=.12)
box((BX + 2.25, BY, .75), (.14, 1.7, 1.5), WOOD, bevel=.05)
sphere((BX + 1.75, BY - .05, .86), .5, BED1, scale=(.75, 1.3, .38))
box((BX - .9, BY - .05, 1.25), (2.5, 1.62, 1.1), BLANKET, bevel=.45)

# ---------------------------------------------------------------- lights + camera
def area(name, loc, look, size, energy, col):
    l = bpy.data.lights.new(name, 'AREA'); l.size = size; l.energy = energy; l.color = col
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
def point(name, loc, energy, col, r=.2):
    l = bpy.data.lights.new(name, 'POINT'); l.energy = energy; l.color = col; l.shadow_soft_size = r
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc; return o
KEY = area('key', (-3.5, -5.5, 5.5), (0, 0, 1.5), 5, 900, (1, .92, .82))
FILL = area('fill', (4.5, -4.5, 3), (0, 0, 1.5), 4, 300, (.85, .9, 1))
RIM = area('rim', (1.0, 2.0, 4.5), (-.5, 0, 2), 2, 250, (1, .85, .7))
WIN = point('win', (WX, 2.0, WZ), 250, (1, .7, .4), r=.7)
LMP = point('lmp', (-2.75, 1.45, 1.55), 0, (1, .7, .4), r=.3)
cam_d = bpy.data.cameras.new('cam'); cam_d.sensor_fit = 'VERTICAL'; cam_d.sensor_height = 24
cam = bpy.data.objects.new('cam', cam_d); sc.collection.objects.link(cam); sc.camera = cam
TOD = {  # key E, key col, fill E, rim E, window E, window col, glass col, glass E, lamp E, world col, moon
    'morning': (900, (1, .9, .78), 300, 260, 260, (1, .65, .35), (1, .72, .42), 3.0, 0, (.32, .27, .24), 0),
    'day':     (950, (1, .97, .92), 320, 200, 150, (.8, .9, 1), (.6, .8, 1), 2.2, 0, (.3, .3, .32), 0),
    'night':   (560, (.62, .7, 1), 380, 160, 40, (.4, .5, 1), (.03, .05, .16), 1.0, 450, (.07, .08, .15), 1),
}
def set_tod(name, f):
    k, kc, fe, re_, we, wc, gc, ge, le, wcol, mo_ = TOD[name]
    KEY.data.energy = k; KEY.data.color = kc; FILL.data.energy = fe; RIM.data.energy = re_
    WIN.data.energy = we; WIN.data.color = wc; LMP.data.energy = le
    for o in (KEY.data, FILL.data, RIM.data, WIN.data, LMP.data): o.keyframe_insert('energy', frame=f)
    KEY.data.keyframe_insert('color', frame=f); WIN.data.keyframe_insert('color', frame=f)
    GLASS_N.inputs['Emission Color'].default_value = (*gc, 1); GLASS_N.inputs['Base Color'].default_value = (*gc, 1)
    GLASS_N.inputs['Emission Strength'].default_value = ge
    for nm in ('Emission Color', 'Base Color', 'Emission Strength'): GLASS_N.inputs[nm].keyframe_insert('default_value', frame=f)
    LAMP_N.inputs['Emission Strength'].default_value = 3.0 if le else 0.0; LAMP_N.inputs['Emission Strength'].keyframe_insert('default_value', frame=f)
    WBG.inputs[0].default_value = (*wcol, 1); WBG.inputs[0].keyframe_insert('default_value', frame=f)
    moon.scale = (1, .2, 1) if mo_ else (0, 0, 0); moon.keyframe_insert('scale', frame=f)

# ---------------------------------------------------------------- shot composition (from the job)
SPOT = {'left': -1.0, 'center': .1, 'right': 1.2}
TODS = ('morning', 'day', 'night')
def compose(li):
    sh = SHOT[li]; spot = sh.get('spot', 'left'); cv = sh.get('cam', 'wide'); props = sh.get('props', [])
    tod = sh.get('tod', TODS[li % 3])
    if spot == 'bed':
        return dict(tod=tod, cam=dict(pos=(3.25, -7.2, 3.7), look=(3.25, 1.4, 1.65), lens=24.0), place=(.8, BY - .05, 1.37, 90, 0, .94),
                    bed=True, pbase=(2.2, .5, 2.45), head=(BX + 1.25, BY - .2, 2.15))   # props inside the frame (x 1.6 cut the sign off)
    if props and cv in ('medium', 'close'): cv = 'wide'
    kx = SPOT.get(spot, -1.0)
    # with props: Kai left of centre, props right of centre but inside the safe area (YouTube buttons cover x > 910 px)
    if props: px, cx, turn, wl = kx + 1.5, kx + .85, sh.get('turn', 12), 22.0
    else: px, cx, turn, wl = kx + 1.4, kx - .05, sh.get('turn', 6), 26.0   # was 24: Kai fills more of the frame
    cams = {
        'wide': dict(pos=(cx, -6.3, 2.55), look=(cx, 0, 2.2), lens=wl),
        'medium': dict(pos=(kx, -6.0, 3.3), look=(kx, 0, 3.0), lens=30.0),
        'close': dict(pos=(kx + .15, -4.6, 3.6), look=(kx, 0, 3.35), lens=36.0),
        'low': dict(pos=(cx, -5.8, .95), look=(cx, 0, 2.45), lens=wl - 2),
    }
    return dict(tod=tod, cam=cams.get(cv, cams['wide']), place=(kx, 0, 0, 0, turn, 1.0), bed=False,
                pbase=(px, -.4, 0), head=(kx + .5, -.3, 3.85))
COMP = [compose(i) for i in range(NL)]

# Opening: the Shorts feed shows frame 0 first, so every video opens on a close-up of Kai already reacting
# (the hook line's strongest emotion), not the same wide idle shot every day. At the hook's first key word
# (line 1's second act) it cuts to the shot the job asked for. The angle changes daily (picked from the title).
OPEN_PRI = ('shocked', 'curious', 'worried', 'excited', 'smug', 'deadpan')
OPEN_POSE = {'shocked': 'cringe', 'curious': 'think', 'worried': 'cringe', 'excited': 'idle', 'smug': 'hips', 'deadpan': 'hips'}
_acts0 = SHOT[0].get('acts') or [{'pose': 'idle', 'emo': 'happy'}]
_emos0 = [a.get('emo', 'happy') for a in _acts0]
OPEN_EMO = next((e for e in OPEN_PRI if e in _emos0), 'curious')
OPEN_POSE_ = OPEN_POSE[OPEN_EMO]
_t2 = A(_acts0[1].get('at', 'L'), 0) if len(_acts0) > 1 else 1.2
OPEN_T = clamp(_t2, .7, min(1.6, CUT[1] - .3))
_kx0 = COMP[0]['place'][0]
_side = (-.55, 0.0, .55)[sum(map(ord, S.get('title', ''))) % 3]
OPEN = dict(COMP[0], bed=False, cam=dict(pos=(_kx0 + .15 + _side, -4.5, 3.62), look=(_kx0, 0, 3.4), lens=36.0))
if COMP[0]['bed']: OPEN = dict(COMP[0])   # a sleeping-Kai opening keeps the bed shot
COMP[NL - 1] = dict(OPEN)               # loop: the last shot is framed exactly like frame 0, so the replay is seamless

# ---------------------------------------------------------------- acting
POSE = {
    'idle':     dict(shA=(0, -9, 0), shB=(0, 9, 0), elA=(-14, 0, 0), elB=(-14, 0, 0)),
    'stretch':  dict(shA=(0, -166, 0), shB=(0, 166, 0), elA=(0, -8, 0), elB=(0, 8, 0), head=(-10, 0, 0), hz=1.05, lift=.04),
    'cheer':    dict(shA=(0, -150, 0), shB=(0, 150, 0), elA=(0, -30, 0), elB=(0, 30, 0), head=(-8, 0, 0), lift=.06),
    'hips':     dict(shA=(0, -42, 0), shB=(0, 42, 0), elA=(0, 108, 0), elB=(0, -108, 0)),
    'present':  dict(shA=(-25, -42, 0), shB=(0, 9, 0), elA=(-12, 0, 0), elB=(-14, 0, 0), head=(0, 0, 8)),
    'presentB': dict(shA=(0, -9, 0), shB=(-25, 42, 0), elA=(-14, 0, 0), elB=(-12, 0, 0), head=(0, 0, -8)),
    'shrug':    dict(shA=(0, -28, 0), shB=(0, 28, 0), elA=(0, -98, 0), elB=(0, 98, 0), head=(0, 12, 0), lift=.05),
    'cringe':   dict(shA=(-30, -16, 0), shB=(-30, 16, 0), elA=(-70, 0, 0), elB=(-70, 0, 0), head=(12, 0, 0), hz=.97, lift=-.06),
    'pointup':  dict(shA=(0, -158, 0), shB=(0, 9, 0), elA=(0, -12, 0), elB=(-14, 0, 0), head=(-8, 0, 6)),
    'think':    dict(shA=(0, -9, 0), shB=(-38, 14, 0), elA=(-14, 0, 0), elB=(-128, 0, 0), head=(6, -8, -6)),
    'wave':     dict(shA=(0, -150, 0), shB=(0, 9, 0), elA=(0, -35, 0), elB=(-14, 0, 0), head=(0, 0, 6)),
    'facepalm': dict(shA=(0, -9, 0), shB=(-50, 10, 0), elB=(-140, 0, 0), elA=(-14, 0, 0), head=(14, 0, 0), lift=-.03),
    'sleep':    dict(shA=(0, -4, 0), shB=(0, 4, 0), elA=(-6, 0, 0), elB=(-6, 0, 0)),
}
EMO = {  # lid, brow dz A/B, brow tilt A/B (deg), closed mouth
    'happy': (1.0, .02, .02, 0, 0, 'smile'), 'excited': (1.12, .08, .08, -6, 6, 'smile'),
    'smug': (.55, .07, -.02, -10, -4, 'smug'), 'deadpan': (.5, -.03, -.03, 0, 0, 'flat'),
    'worried': (1.05, .04, .04, 16, -16, 'sad'), 'curious': (1.08, .08, 0, -8, 0, 'flat'),
    'shocked': (1.25, .12, .12, 8, -8, 'flat'), 'sleep': (.07, -.02, -.02, 0, 0, 'smile'),
}
ACT = []
for li in range(NL):
    acts = SHOT[li].get('acts') or [{'pose': 'idle', 'emo': 'happy'}]
    if COMP[li]['bed']: acts = [dict(a, pose='sleep') for a in acts]
    out = []
    for k, a in enumerate(acts):
        t = CUT[li] - 1.0 if k == 0 else A(a.get('at', 'L'), li)
        out.append((t, a.get('pose', 'idle'), a.get('emo', 'happy'), a.get('look', 'cam')))
    ACT.append(sorted(out, key=lambda x: x[0]))
if not COMP[0]['bed']:
    ACT[0][0] = (ACT[0][0][0], OPEN_POSE_, OPEN_EMO, 'cam')          # frame 0 already reacting
    ACT[NL - 1] = [(CUT[NL - 1] - 1.0, OPEN_POSE_, OPEN_EMO, 'cam')]  # loop shot ends exactly like frame 0

def vec(p, k): return p.get(k, (0, 0, 0))
def pose_at(t, si):
    acts = ACT[si]; cur = acts[0]; prev = acts[0]
    for a in acts:
        if t >= a[0]: prev, cur = cur, a
    k = ease((t - cur[0]) / .22) if cur is not prev else 1.0
    P0, P1 = POSE.get(prev[1], POSE['idle']), POSE.get(cur[1], POSE['idle'])
    out = {j: tuple(lerp(a, b, k) for a, b in zip(vec(P0, j), vec(P1, j))) for j in ('shA', 'shB', 'elA', 'elB', 'head')}
    if cur[1] == 'wave': out['elA'] = (0, -35 + 28 * math.sin(t * 13), 0)
    out['hz'] = lerp(P0.get('hz', 1), P1.get('hz', 1), k); out['lift'] = lerp(P0.get('lift', 0), P1.get('lift', 0), k)
    e0, e1 = EMO.get(prev[2], EMO['happy']), EMO.get(cur[2], EMO['happy']); ke = ease((t - cur[0]) / .15) if cur is not prev else 1.0
    out['emo'] = tuple(lerp(a, b, ke) for a, b in zip(e0[:5], e1[:5])) + (e1[5],)
    out['pop'] = 1 + .06 * math.sin(clamp((t - cur[0]) / .3) * math.pi) if cur is not prev else 1
    out['look'] = cur[3]
    return out

def viseme(t):
    for c in VIS:
        if c['start'] <= t < c['end']: return c['value']
    return 'X'
VMAP = {'A': None, 'X': None, 'B': 'small', 'C': 'mid', 'D': 'big', 'E': 'round', 'F': 'round', 'G': 'small', 'H': 'mid'}
BLINKS = [b for b in [0.9 + i * 2.6 + random.uniform(-.4, .4) for i in range(8)] if .5 < b < DUR - .6]

def kf(o, *paths):
    for p in paths: o.keyframe_insert(p)

# ---------------------------------------------------------------- props (one set per line, visible only in that line's shot)
SLOTZ = {'low': 1.6, 'mid': 2.95, 'high': 3.85}
class Prop:
    def __init__(self, li, pi, p):
        self.li, self.p = li, p; C = COMP[li]
        self.t0 = A(p.get('at', 'cut'), li, 'cut'); self.t1 = A(p['until'], li) if p.get('until') else CUT[li + 1] + 1
        bx, by, _ = C['pbase']; self.size = float(p.get('size', 1.0))
        dz = SLOTZ.get(p.get('slot'), None)
        if C['bed']: self.loc = Vector((bx + float(p.get('dx', 0)), by, C['pbase'][2] + (dz - 2.95 if dz else 0)))
        else: self.loc = Vector((bx + float(p.get('dx', 0)), by, dz if dz else self.default_z()))
        self.root = empty(f'prop{li}_{pi}', tuple(self.loc)); self.build(li, pi)
    def default_z(self): return SLOTZ['mid']
    def build(self, li, pi): pass
    grounded = False   # True: stands on the floor (easel, pole, side table) instead of floating
    def ground(self):
        """Move the root down to the floor; returns the old height in root space (where the object's top part goes)."""
        h = self.loc.z / self.size; self.loc = Vector((self.loc.x, self.loc.y, 0.0)); self.root.location = self.loc
        cx, cy, _ = COMP[self.li]['cam']['pos']   # turn a little toward the camera, like a sign set up for it
        self.yaw = -.6 * math.degrees(math.atan2(self.loc.x - cx, max(.5, self.loc.y - cy)))
        return h
    def vis(self, t):  # 0..1 pop-in, shrink-out
        return eob((t - self.t0) / .3) * (1 - ease((t - self.t1) / .15))
    def frame(self, t, si):
        s = self.vis(t) if si == self.li and t >= self.t0 else 0.0
        self.root.scale = (s * self.size,) * 3
        if self.grounded:   # stands still on the floor; one small wobble as it lands
            lt = max(0.0, t - self.t0 - .15); wob = 4 * math.sin(lt * 15) * math.exp(-lt * 6)
            self.root.location = self.loc; self.root.rotation_euler = deg((wob, 0, self.yaw))
        else:
            self.root.location = self.loc + Vector((0, 0, .04 * math.sin(t * 2.4 + self.li)))
            self.root.rotation_euler = deg((0, 0, 5 * math.sin(t * 1.3 + self.li)))
        self.anim(t); kf(self.root, 'scale', 'location', 'rotation_euler')
    def anim(self, t): pass
    def sfx(self): return [dict(t=self.t0, type='pop', gain=.55)]

METAL = mat('metal', (.55, .56, .58), .35, spec=.6)
def side_table(root, width, top, legs_to):
    """Small wooden table in root space: top surface at z=top, legs down to z=legs_to (the floor)."""
    box((0, 0, top - .05), (width, .8, .1), WOOD, root, bevel=.025)
    for sx in (-1, 1):
        for sy in (-1, 1): rod((sx * (width / 2 - .1), sy * .28, top - .08), (sx * (width / 2 - .08), sy * .3, legs_to), .04, WOOD, root)

class Card(Prop):
    # card: printed sign on a wooden easel; icon: round printed sign on a pole. Both stand on the floor.
    grounded = True
    def build(self, li, pi):
        H = self.ground(); face = img_mat(f'card{li}_{pi}', f'{ROOT}/cards/card_{li}_{pi}.png')
        if self.p['type'] == 'icon':
            w = 1.1; r = w / 2
            cyl((0, .03, H), r + .05, .06, CREAM, self.root, rot=(90, 0, 0))               # disc
            plane((0, -.002, H), w, w, face, self.root)                                   # print on its front
            rod((0, .07, H - r + .1), (0, .07, .03), .035, METAL, self.root)              # pole behind the disc
            cyl((0, .07, .025), .24, .05, WOOD, self.root)                                # base on the floor
        else:
            w = 1.25; b = w + .14
            box((0, .035, H), (b, .07, b), WOOD, self.root, bevel=.025)                   # board
            plane((0, -.003, H), w, w, face, self.root)                                   # print on its front
            zb = H - b / 2
            box((0, -.04, zb - .025), (b * .9, .16, .05), WOOD, self.root, bevel=.015)    # ledge it rests on
            for sx in (-1, 1): rod((sx * .4, .0, zb + .45), (sx * .62, -.15, 0), .035, WOOD, self.root)
            rod((0, .08, H + .3), (0, .8, 0), .03, WOOD, self.root)                       # back leg

class Orb(Prop):
    def build(self, li, pi):
        self.ball = sphere((0, 0, 0), .55, pmat(self.p.get('color', 'blue'), .15), self.root)
        if self.p.get('label'): text(self.p['label'], (0, -.1, -.85), .3, INK, parent=self.root)
    def anim(self, t): self.ball.rotation_euler = deg((0, 0, t * 40)); kf(self.ball, 'rotation_euler')

class Arrow(Prop):
    DIRS = {'down': (0, 0, 0), 'up': (0, 180, 0), 'left': (0, 90, 0), 'right': (0, -90, 0)}
    VEC = {'down': (0, 0, -1), 'up': (0, 0, 1), 'left': (-1, 0, 0), 'right': (1, 0, 0)}
    def default_z(self): return SLOTZ['high']
    def build(self, li, pi):
        d = self.p.get('dir', 'down'); self.loc += Vector({'up': (0, 0, .75), 'left': (.4, 0, 0), 'right': (-.4, 0, 0)}.get(d, (0, 0, 0)))
        self.root.location = self.loc   # the root is the arrow TIP: an up-arrow is lifted so its shaft clears what sits below
        self.inner = empty('arr', (0, 0, 0), self.root); self.inner.rotation_euler = deg(self.DIRS.get(d))
        m = pmat(self.p.get('color', 'red'), .2)
        cyl((0, 0, .45), .1, .7, m, self.inner); cone((0, 0, 0), .26, 0, .38, m, self.inner, rot=(180, 0, 0))
    def anim(self, t):
        v = Vector(self.VEC.get(self.p.get('dir', 'down'))); self.inner.location = v * (.12 * abs(math.sin(t * 6))); kf(self.inner, 'location')
    def sfx(self): return [dict(t=self.t0, type='whoosh', gain=.4)]

class Stack(Prop):
    grounded = True
    def default_z(self): return 1.45
    def build(self, li, pi):
        top = self.ground(); self.anchor = empty('stk', (0, 0, top), self.root)   # stack sits on a side table
        side_table(self.root, 1.0, top - .12, 0)
        n = int(self.p.get('n', 4)); self.blocks, self.discs = [], []
        bm = mat(f'blk{li}{pi}', (.95, .9, .78), .5); dm = pmat(self.p.get('color', 'blue'), .25)
        for k in range(n + 1): self.blocks.append(cyl((0, 0, 0), .34, .24, bm, self.anchor))
        for k in range(n): self.discs.append(cyl((0, 0, 0), .3, .16, dm, self.anchor))
        self.ts = A(self.p['squish'], li) if self.p.get('squish') else None
        self.tg = A(self.p['grow'], li) if self.p.get('grow') else None
    def sq(self, t):
        v = float(self.p.get('start', 1.0))
        if self.ts is not None and t >= self.ts - .01: v = lerp(v, .5, ease((t - self.ts) / .7))
        if self.tg is not None and t >= self.tg - .01: v = lerp(v, 1.0, eob((t - self.tg) / .45))
        return v
    def anim(self, t):
        sq = self.sq(t); z = 0
        for k, b in enumerate(self.blocks):
            b.location = (0, 0, z); kf(b, 'location')
            if k < len(self.discs):
                d = self.discs[k]; d.location = (0, 0, z + .12 + .08 * sq); d.scale = (1 + .35 * (1 - sq), 1 + .35 * (1 - sq), sq)
                kf(d, 'location', 'scale'); z += .24 + .16 * sq
    def sfx(self):
        out = [dict(t=self.t0, type='pop', gain=.45)]
        if self.ts is not None: out.append(dict(t=self.ts + .05, type='plop', gain=.7))
        if self.tg is not None: out.append(dict(t=self.tg, type='boing', gain=.5))
        return out

class Bars(Prop):
    grounded = True
    def default_z(self): return 1.4
    def build(self, li, pi):
        top = self.ground(); self.anchor = empty('bars', (0, 0, top), self.root)   # chart stands on a side table
        vals = [float(v) for v in self.p['values']]; mx = max(vals) or 1; n = len(vals)
        self.h = [max(.08, 2.1 * v / mx) for v in vals]; self.bars, self.lbl = [], []
        cols = self.p.get('colors') or ['teal', 'gold', 'red'][:n]; labels = self.p.get('labels') or [''] * n
        w, gap = .4, .14; x0 = -(n * w + (n - 1) * gap) / 2 + w / 2
        box((0, 0, -.05), (n * w + (n - 1) * gap + .3, .7, .1), WOOD, self.anchor, bevel=.02)
        side_table(self.root, n * w + (n - 1) * gap + .25, top - .1, 0)
        for k in range(n):
            x = x0 + k * (w + gap)
            self.bars.append(box((x, 0, 0), (w, .5, 1), pmat(cols[k % len(cols)], .15), self.anchor, bevel=0))
            self.lbl.append(text(str(labels[k]), (x, -.3, 0), .26, INK, parent=self.anchor))
    def anim(self, t):
        for k, (b, l) in enumerate(zip(self.bars, self.lbl)):
            g = max(.001, eob((t - self.t0 - .25 - .18 * k) / .6)) * self.h[k]
            b.scale = (1, 1, g); b.location.z = g / 2; l.location.z = g + .2; kf(b, 'scale', 'location'); kf(l, 'location')
    def sfx(self): return [dict(t=self.t0, type='pop', gain=.45)] + [dict(t=self.t0 + .25 + .18 * k, type='zip', gain=.3) for k in range(len(self.bars))]

KIND = dict(card=Card, icon=Card, orb=Orb, arrow=Arrow, stack=Stack, bars=Bars)
PROPS = [KIND[p['type']](li, pi, p) for li in range(NL) for pi, p in enumerate(SHOT[li].get('props', []))]

# floating fx near Kai's head: zzz, question, exclaim, sparkle
class Fx:
    def __init__(self, li, f):
        self.li, self.f, self.kind = li, f, f['type']
        self.t0 = A(f.get('at', 'cut'), li, 'cut'); self.t1 = A(f['until'], li) if f.get('until') else CUT[li + 1] + 1
        h = COMP[li]['head']; self.base = Vector(h); self.objs = []
        if self.kind == 'zzz':
            self.objs = [text('Z', (0, 0, 0), .3 + .08 * k, mat('zz', (.6, .8, 1), .5, emit=2)) for k in range(3)]
        elif self.kind in ('question', 'exclaim'):
            ch, c = ('?', 'gold') if self.kind == 'question' else ('!', 'red')
            self.objs = [text(ch, (0, 0, 0), .75 - .2 * k, pmat(c, 1.2), extrude=.06) for k in range(2)]
        elif self.kind == 'sparkle':
            self.objs = [sphere((0, 0, 0), .07, star, scale=(1, .4, 1)) for k in range(6)]
    def frame(self, t, si):
        on = si == self.li and self.t0 <= t < self.t1
        for k, o in enumerate(self.objs):
            if not on: o.scale = (0, 0, 0)
            elif self.kind == 'zzz':
                ph = (t * .7 + k / 3) % 1; o.location = self.base + Vector((.3 * ph + .12 * k, 0, 1.0 * ph)); s = math.sin(ph * math.pi); o.scale = (s, s, s)
            elif self.kind in ('question', 'exclaim'):
                s = eob((t - self.t0 - .1 * k) / .3); o.location = self.base + Vector((.15 + .35 * k, -.05, .2 + .25 * k + .06 * math.sin(t * 5 + k)))
                o.rotation_euler = deg((90, 0, 12 * math.sin(t * 3 + k))); o.scale = (s, s, s); kf(o, 'rotation_euler')
            else:
                ang = k / 6 * 6.283 + t * 1.5; s = .5 + .5 * math.sin(t * 9 + k * 2)
                o.location = self.base + Vector((1.1 * math.cos(ang) - .4, .35, .75 * math.sin(ang) - .2)); o.scale = (s, s * .4, s)
            kf(o, 'location', 'scale')
FXS = [Fx(li, f) for li in range(NL) for f in SHOT[li].get('fx', [])]

# ---------------------------------------------------------------- per-frame animation
for f in range(NF):
    t = f / FPS; si = TL.shot_of(t); C = COMP[si]; sh = SHOT[si]; lt = t - CUT[si]
    opening = si == 0 and t < OPEN_T
    if opening: C = OPEN
    sc.frame_set(f); set_tod(C['tod'], f)
    cm = C['cam']; lens = cm['lens']; pos = Vector(cm['pos']); look = Vector(cm['look'])
    if opening or si == NL - 1:
        if si == 0: lens *= 1 + .05 * ease(t / 1.8)        # gentle push on the hook; the loop shot holds still like frame 0
    else:
        s0 = OPEN_T if si == 0 else CUT[si]; st = t - s0
        slen = max(1.0, min(CUT[si + 1], DUR) - s0)
        lens *= 1 + .08 * (1 - ease(st / .3))                 # quick settle on each cut
        k = ease(st / slen); side = 1 if si % 2 else -1          # slow dolly in + sideways drift over the whole shot (parallax)
        pos = pos + (look - pos) * (.07 * k) + Vector((side * .12 * k, 0, .03 * k)); look = look + Vector((side * .05 * k, 0, 0))
    if sh.get('punch'): lens *= 1 + .07 * eob((t - A(sh['punch'], si)) / .3)
    cam_d.lens = lens; cam_d.keyframe_insert('lens', frame=f)
    cam.location = pos; cam.rotation_euler = (look - pos).to_track_quat('-Z', 'Y').to_euler()
    kf(cam, 'location', 'rotation_euler')
    x, y, z, ry, rz, bs = C['place']; P = pose_at(t, si); bed = C['bed']
    vz = viseme(t); talking = vz != 'X'
    bob = .015 * math.sin(t * 2.2) + (.012 * math.sin(t * 11) if talking and not bed else 0)
    kai.location = (x, y, z + (0 if bed else bob)); kai.rotation_euler = deg((0, ry, rz))
    kai.scale = (P['pop'], P['pop'], bs * P['hz'] * P['pop']); kf(kai, 'location', 'rotation_euler', 'scale')
    hips.location = (0, 0, HIPZ + P['lift']); kf(hips, 'location')
    for nm in 'AB':
        SH[nm].rotation_euler = deg(P['sh' + nm]); EL[nm].rotation_euler = deg(P['el' + nm]); kf(SH[nm], 'rotation_euler'); kf(EL[nm], 'rotation_euler')
    hx, hy, hzr = P['head']; nod = 3.5 * math.sin(t * 7.5) if talking and not bed else 0
    look = (0, 0)
    if P['look'] == 'prop' and not bed: look = (.035, .02); hzr += 14
    elif P['look'] == 'up': look = (0, .04); hx -= 10
    head.rotation_euler = deg((hx + nod, hy, hzr)); kf(head, 'rotation_euler')
    lid, bzA, bzB, btA, btB, closed = P['emo']
    for bt in BLINKS:
        if bt <= t < bt + .14: lid = min(lid, .1)
    for nm, bz, btl, sgn in (('A', bzA, btA, 1), ('B', bzB, btB, -1)):
        EYE[nm].scale = (1, 1, max(.07, lid)); kf(EYE[nm], 'scale')
        PUP[nm].location = (look[0] * .7, PUP0[nm][1], look[1] * .7); kf(PUP[nm], 'location')
        BROW[nm].location = (BROW0[nm][0], BROW0[nm][1], BROW0[nm][2] + bz * .7 + (0 if lid > .2 else -.03))
        BROW[nm].rotation_euler = deg((0, btl * sgn, 0)); kf(BROW[nm], 'location', 'rotation_euler')
    shape = VMAP.get(vz) or closed
    for k, o in MO.items(): o.scale = MO_BASE[k] if k == shape else (0, 0, 0); kf(o, 'scale')
    for p in PROPS: p.frame(t, si)
    for fx in FXS: fx.frame(t, si)

json.dump({'cues': [c for p in PROPS for c in p.sfx()]}, open(f'{ROOT}/data/prop_cues.json', 'w'))
if SAVE: bpy.ops.wm.save_as_mainfile(filepath=SAVE)
print('SCENE READY frames', sc.frame_start, sc.frame_end, 'engine', sc.render.engine, flush=True)
if FR and ',' in FR:
    os.makedirs(f'{ROOT}/review', exist_ok=True)
    for fr in [x for x in FR.split(',') if x]:
        sc.frame_set(int(fr)); sc.render.filepath = f'{ROOT}/review/t_{int(fr):04d}.jpg'; bpy.ops.render.render(write_still=True)
else:
    bpy.ops.render.render(animation=True)
print('RENDER DONE', flush=True)

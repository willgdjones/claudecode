"""Render an equirectangular view of the model at a tour camera position and stack it over the real panorama.

.venv-blender/bin/python blender/tools/pano_compare.py -- NN x y z heading_deg [samples]
heading: world direction (degrees, 0 = +Y, 90 = -X ... Blender Z rotation) shown at the image centre.
"""
import sys, os, math
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'blender', 'build'))
import bpy
from PIL import Image
args = sys.argv[sys.argv.index('--') + 1:]
nn = args[0]; x, y, z, h = map(float, args[1:5]); samples = int(args[5]) if len(args) > 5 else 24
bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, 'blender', 'out', 'coppice_avenue.blend'))
from lib import render as R
R.setup_world()
cam = R.pano_camera('PanoCam', (x, y, z), h)
out = os.path.join(ROOT, 'blender', 'out', f'pano_{nn}_model.png')
R.render(cam, out, res=1280, aspect=0.5, samples=samples, exposure=float(os.environ.get('EXPO', '2.8')))
pf = [f for f in os.listdir(os.path.join(ROOT, 'cloudpano-knABoFXXo', 'panoramas')) if f.startswith(nn + '_')][0]
real = Image.open(os.path.join(ROOT, 'cloudpano-knABoFXXo', 'panoramas', pf)).resize((1280, 640))
mod = Image.open(out).convert('RGB')
st = Image.new('RGB', (1280, 1280)); st.paste(real, (0, 0)); st.paste(mod, (0, 640))
st.save(os.path.join(ROOT, 'blender', 'out', f'pano_{nn}_compare.jpg'), quality=85)
print('saved', pf)

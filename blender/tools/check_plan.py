"""Overlay plan_data walls/openings on the source drawing for visual verification."""
import sys, cv2, numpy as np
sys.path.insert(0, 'blender/data'); import plan_data as P
img = cv2.imread('cloudpano-knABoFXXo/floorplan/floorplan_original.jpg')
out = sys.argv[1]; z = 3
def draw(name, walls, opens, box):
    x0, y0, x1, y1 = box
    v = cv2.resize(img[y0:y1, x0:x1], None, fx=z, fy=z, interpolation=cv2.INTER_CUBIC)
    v = (v * 0.55 + 110).astype(np.uint8)
    ov = v.copy()
    for (a, b, c, d, k) in walls:
        col = (0, 0, 200) if k == 'ext' else (200, 80, 0)
        cv2.rectangle(ov, ((a - x0) * z, (b - y0) * z), ((c - x0) * z, (d - y0) * z), col, -1)
    v = cv2.addWeighted(ov, 0.6, v, 0.4, 0)
    for o in opens:
        ax, line, a, b = o['at']
        col = {'window': (255, 200, 0), 'french': (0, 220, 255), 'door': (0, 200, 0), 'double': (0, 150, 0)}.get(o['kind'], (255, 0, 255))
        if ax == 'h': p, q = ((a - x0) * z, (line - 5 - y0) * z), ((b - x0) * z, (line + 5 - y0) * z)
        else: p, q = ((line - 5 - x0) * z, (a - y0) * z), ((line + 5 - x0) * z, (b - y0) * z)
        cv2.rectangle(v, p, q, col, 2)
        cv2.putText(v, o['id'].split('_', 1)[1], (p[0], p[1] - 2), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 0, 0), 1)
    cv2.imwrite(f'{out}/check_{name}.png', v)
draw('ground', P.GROUND_WALLS, P.GROUND_OPENINGS, (40, 45, 710, 440))
draw('first', P.FIRST_WALLS, P.FIRST_OPENINGS, (735, 45, 1345, 440))

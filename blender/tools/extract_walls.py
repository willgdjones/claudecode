"""Vectorise floorplan walls into metric polygons (with openings filled) per floor.

World frame (metres): X = (px - X0) * S, Y = (Y0 - py) * S using ground-floor image pixels.
Other floor drawings are mapped into ground-floor pixels by a per-floor offset.
"""
import json, sys, numpy as np, cv2
SRC = 'cloudpano-knABoFXXo/floorplan/floorplan_original.jpg'
S = 0.0377            # metres per pixel (sitting room 7.45m = 198px)
X0, Y0 = 49.0, 432.0  # ground floor: outer face of front wall / bottom outer wall
REG = {'ground': (40, 40, 710, 440), 'first': (735, 40, 1345, 440), 'second': (1380, 80, 1560, 410),
       'garage': (40, 495, 350, 680), 'studio': (385, 505, 655, 680)}
# offset to add to a floor's own image pixel coords to get ground-floor pixel coords
OFF = {'ground': (0, 0), 'first': (-696, -1), 'second': (-1380 + 40 + 35 - 7, -80 + 40 + 30),
       'garage': (0, 0), 'studio': (0, 0)}
img = cv2.cvtColor(cv2.imread(SRC), cv2.COLOR_BGR2GRAY)

def wall_mask(x0, y0, x1, y1):
    sub = img[y0:y1, x0:x1]
    m = (sub < 70).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    keep = np.zeros_like(m)
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if max(w, h) >= 12 and a >= 25: keep[lab == i] = 1
    # strip 1-2px protrusions (dimension arrow ticks) but keep thin walls
    keep = cv2.morphologyEx(keep, cv2.MORPH_OPEN, np.ones((3, 1), np.uint8)) | cv2.morphologyEx(keep, cv2.MORPH_OPEN, np.ones((1, 3), np.uint8))
    return keep

def fill_gaps(keep, maxlen=75, maxthk=15):
    filled = keep.copy(); gaps = []
    for axis in 'hv':
        k = np.ones((1, maxlen), np.uint8) if axis == 'h' else np.ones((maxlen, 1), np.uint8)
        c = cv2.morphologyEx(keep, cv2.MORPH_CLOSE, k)
        gap = ((c > 0) & (keep == 0)).astype(np.uint8)
        n, lab, st, _ = cv2.connectedComponentsWithStats(gap, 4)
        for i in range(1, n):
            x, y, w, h, a = st[i]
            L, T = (w, h) if axis == 'h' else (h, w)
            if T > maxthk or L < 4: continue
            if axis == 'h':
                l = keep[y:y + h, max(x - 1, 0)].mean(); r = keep[y:y + h, min(x + w, keep.shape[1] - 1)].mean()
            else:
                l = keep[max(y - 1, 0), x:x + w].mean(); r = keep[min(y + h, keep.shape[0] - 1), x:x + w].mean()
            if l < 0.6 or r < 0.6: continue
            filled[lab == i] = 1; gaps.append((axis, int(x), int(y), int(w), int(h)))
    return filled, gaps

out = {'S': S, 'X0': X0, 'Y0': Y0, 'offsets': OFF, 'floors': {}}
for name, (x0, y0, x1, y1) in REG.items():
    keep = wall_mask(x0, y0, x1, y1)
    filled, gaps = fill_gaps(keep)
    cnts, hier = cv2.findContours(filled, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    ox, oy = OFF[name]
    def tow(pt):  # crop pixel (corner-based) -> world metres
        px = pt[0] + x0 + ox; py = pt[1] + y0 + oy
        return [round((px - X0) * S, 4), round((Y0 - py) * S, 4)]
    polys = []
    for i, c in enumerate(cnts):
        if hier[0][i][3] != -1: continue  # holes handled with parent
        outer = [tow(p[0]) for p in cv2.approxPolyDP(c, 0.6, True)]
        holes = []
        j = hier[0][i][2]
        while j != -1:
            holes.append([tow(p[0]) for p in cv2.approxPolyDP(cnts[j], 0.6, True)]); j = hier[0][j][0]
        if cv2.contourArea(c) < 20: continue
        polys.append({'outer': outer, 'holes': holes})
    out['floors'][name] = {'polys': polys, 'gaps_px': gaps, 'crop': [x0, y0, x1, y1]}
    cv2.imwrite(f'{sys.argv[1]}/{name}_filled.png', cv2.resize(filled * 255 - keep * 120, None, fx=3, fy=3, interpolation=cv2.INTER_NEAREST))
    print(name, len(polys), 'polys', len(gaps), 'gaps')
json.dump(out, open('blender/data/walls_auto.json', 'w'))

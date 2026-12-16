"""Detect wall openings (gaps between collinear black wall runs) on each floorplan crop."""
import sys, json, numpy as np, cv2
SRC = 'cloudpano-knABoFXXo/floorplan/floorplan_original.jpg'
OUT = sys.argv[1]
im = cv2.imread(SRC); g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
REG = {'ground': (40, 40, 710, 440), 'first': (735, 40, 1345, 440), 'second': (1380, 80, 1560, 410),
       'garage': (40, 495, 350, 680), 'studio': (385, 505, 655, 680)}
allres = {}
for name, (x0, y0, x1, y1) in REG.items():
    sub = g[y0:y1, x0:x1]
    keep = (cv2.imread(f'{OUT}/{name}_walls.png', 0) > 0).astype(np.uint8)
    res = []
    for axis in ('h', 'v'):
        k = np.ones((1, 70), np.uint8) if axis == 'h' else np.ones((70, 1), np.uint8)
        c = cv2.morphologyEx(keep, cv2.MORPH_CLOSE, k)
        gap = ((c > 0) & (keep == 0)).astype(np.uint8)
        n, lab, st, _ = cv2.connectedComponentsWithStats(gap, 4)
        for i in range(1, n):
            x, y, w, h, a = st[i]
            L, T = (w, h) if axis == 'h' else (h, w)
            if not (3 <= T <= 14 and 6 <= L <= 70): continue
            if a < 0.8 * w * h: continue
            # both ends must touch wall pixels with similar thickness
            if axis == 'h':
                le = keep[y:y + h, max(x - 1, 0)].mean(); re = keep[y:y + h, min(x + w, keep.shape[1] - 1)].mean()
            else:
                le = keep[max(y - 1, 0), x:x + w].mean(); re = keep[min(y + h, keep.shape[0] - 1), x:x + w].mean()
            if le < 0.7 or re < 0.7: continue
            patch = sub[y:y + h, x:x + w].astype(int)
            # window lines: count rows (along wall) with dark-grey pixels spanning the gap
            prof = (patch < 215).mean(axis=1 if axis == 'h' else 0)
            lines = int((prof > 0.8).sum())
            res.append(dict(axis=axis, x=int(x), y=int(y), w=int(w), h=int(h), lines=lines,
                            kind='window' if lines >= 2 else 'door'))
    # dedupe
    res.sort(key=lambda r: (r['y'], r['x']))
    for i, r in enumerate(res): r['id'] = f'{name[0]}{i:02d}'
    allres[name] = res
    vis = cv2.cvtColor(sub, cv2.COLOR_GRAY2BGR)
    vis = cv2.resize(vis, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    for r in res:
        col = (255, 0, 0) if r['kind'] == 'window' else (0, 0, 255)
        cv2.rectangle(vis, (r['x'] * 3, r['y'] * 3), ((r['x'] + r['w']) * 3, (r['y'] + r['h']) * 3), col, 2)
        cv2.putText(vis, r['id'], (r['x'] * 3, r['y'] * 3 - 3), cv2.FONT_HERSHEY_SIMPLEX, 0.5, col, 1)
    cv2.imwrite(f'{OUT}/{name}_openings.png', vis)
json.dump(allres, open(f'{OUT}/openings_auto.json', 'w'), indent=1)
for k, v in allres.items(): print(k, len(v), sum(r['kind'] == 'window' for r in v))

"""Extract wall masks, footprints and wall gaps (openings) from the Bidwells floorplan."""
import sys, json, numpy as np, cv2
SRC = 'cloudpano-knABoFXXo/floorplan/floorplan_original.jpg'
OUT = sys.argv[1]
im = cv2.imread(SRC); g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
REG = {'ground': (40, 40, 710, 440), 'first': (735, 40, 1345, 440), 'second': (1380, 80, 1560, 410),
       'garage': (40, 495, 350, 680), 'studio': (385, 505, 655, 680)}
res = {}
for name, (x0, y0, x1, y1) in REG.items():
    sub = g[y0:y1, x0:x1]
    m = (sub < 70).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    keep = np.zeros_like(m)
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if max(w, h) >= 12 and a >= 25:  # drop text glyphs
            keep[lab == i] = 1
    closed = cv2.morphologyEx(keep, cv2.MORPH_CLOSE, np.ones((1, 45), np.uint8))
    closed = cv2.morphologyEx(closed, cv2.MORPH_CLOSE, np.ones((45, 1), np.uint8))
    gaps = (closed > 0) & (keep == 0)
    fp = closed.copy()
    cnts, _ = cv2.findContours(fp, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    foot = np.zeros_like(fp); cv2.drawContours(foot, cnts, -1, 1, -1)
    ys, xs = np.nonzero(keep)
    res[name] = dict(origin=[x0, y0], bbox=[int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())])
    cv2.imwrite(f'{OUT}/{name}_walls.png', keep * 255)
    cv2.imwrite(f'{OUT}/{name}_gaps.png', gaps.astype(np.uint8) * 255)
    vis = cv2.cvtColor(sub, cv2.COLOR_GRAY2BGR)
    vis[keep > 0] = (0, 0, 0); vis[gaps] = (0, 0, 255)
    cv2.imwrite(f'{OUT}/{name}_vis.png', cv2.resize(vis, None, fx=3, fy=3, interpolation=cv2.INTER_NEAREST))
print(json.dumps(res, indent=1))

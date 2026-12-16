import sys, cv2, numpy as np
SRC='cloudpano-knABoFXXo/floorplan/floorplan_original.jpg'; OUT=sys.argv[1]
im=cv2.imread(SRC)
def crop(name,x0,y0,x1,y1,z=5):
    c=cv2.resize(im[y0:y1,x0:x1],None,fx=z,fy=z,interpolation=cv2.INTER_NEAREST)
    for x in range((x0//10+1)*10,x1,10):
        X=(x-x0)*z; col=(0,160,255) if x%50 else (0,0,255)
        cv2.line(c,(X,0),(X,c.shape[0]),col,1)
        if x%50==0: cv2.putText(c,str(x),(X+2,12),cv2.FONT_HERSHEY_SIMPLEX,0.4,(0,0,255),1)
    for y in range((y0//10+1)*10,y1,10):
        Y=(y-y0)*z; col=(0,160,255) if y%50 else (0,0,255)
        cv2.line(c,(0,Y),(c.shape[1],Y),col,1)
        if y%50==0: cv2.putText(c,str(y),(2,Y-2),cv2.FONT_HERSHEY_SIMPLEX,0.4,(0,0,255),1)
    cv2.imwrite(f'{OUT}/{name}.png',c)
regs=[l.split() for l in sys.argv[2:]]
for r in regs: crop(r[0],*map(int,r[1:]))

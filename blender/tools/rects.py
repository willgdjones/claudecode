"""Decompose black wall pixels into axis-aligned rectangles (orig image px) and draw labelled overlay."""
import sys, json, numpy as np, cv2
SRC='cloudpano-knABoFXXo/floorplan/floorplan_original.jpg'
img=cv2.cvtColor(cv2.imread(SRC),cv2.COLOR_BGR2GRAY)
def mask(x0,y0,x1,y1,thr=80):
    sub=img[y0:y1,x0:x1]; m=(sub<thr).astype(np.uint8)
    n,lab,st,_=cv2.connectedComponentsWithStats(m,8); k=np.zeros_like(m)
    for i in range(1,n):
        x,y,w,h,a=st[i]
        if max(w,h)>=10 and a>=20: k[lab==i]=1
    return k
def decompose(k, minthk=2):
    k=k.copy(); rects=[]
    H,W=k.shape
    while True:
        ys,xs=np.nonzero(k)
        if len(ys)==0: break
        # largest-area greedy: try each remaining pixel's maximal horizontal & vertical bar
        best=None
        # horizontal bars: row runs
        for y in np.unique(ys)[::1]:
            row=k[y]; 
            if not row.any(): continue
        # simpler: pick top-left pixel, grow
        y,x=ys[0],xs[0]
        # grow right
        x1=x
        while x1+1<W and k[y,x1+1]: x1+=1
        y1=y
        while y1+1<H and k[y1+1,x:x1+1].all(): y1+=1
        # alternative: grow down first
        y2=y
        while y2+1<H and k[y2+1,x]: y2+=1
        x2=x
        while x2+1<W and k[y:y2+1,x2+1].all(): x2+=1
        a1=(x1-x+1)*(y1-y+1); a2=(x2-x+1)*(y2-y+1)
        if a1>=a2: r=(x,y,x1+1,y1+1)
        else: r=(x,y,x2+1,y2+1)
        k[r[1]:r[3],r[0]:r[2]]=0
        if (r[2]-r[0])>=minthk and (r[3]-r[1])>=minthk: rects.append(r)
    return rects
if __name__=='__main__':
    name=sys.argv[1]; x0,y0,x1,y1=map(int,sys.argv[2:6]); out=sys.argv[6]
    k=mask(x0,y0,x1,y1)
    rs=decompose(k)
    rs=[(int(a+x0),int(b+y0),int(c+x0),int(d+y0)) for a,b,c,d in rs if (c-a)*(d-b)>=12]
    json.dump(rs,open(f'{out}/{name}_rects.json','w'))
    z=4; vis=cv2.resize(cv2.cvtColor(img[y0:y1,x0:x1],cv2.COLOR_GRAY2BGR),None,fx=z,fy=z,interpolation=cv2.INTER_NEAREST)
    vis=(vis*0.5+127).astype(np.uint8)
    for i,(a,b,c,d) in enumerate(rs):
        col=[(0,0,255),(0,150,0),(255,0,0),(200,0,200),(0,140,255)][i%5]
        cv2.rectangle(vis,((a-x0)*z,(b-y0)*z),((c-x0)*z-1,(d-y0)*z-1),col,1)
        cv2.putText(vis,str(i),((a-x0)*z+1,(b-y0)*z+10),cv2.FONT_HERSHEY_SIMPLEX,0.33,col,1)
    cv2.imwrite(f'{out}/{name}_rects.png',vis)
    for i,r in enumerate(rs): print(i,r,'w',r[2]-r[0],'h',r[3]-r[1])

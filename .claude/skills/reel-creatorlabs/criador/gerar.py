"""python gerar.py config.json <pose>: gera base, 36 bocas e 5 olhos de uma pose em out/<pose>."""
from lp import *
import cv2,json,os
FORMA[:]=[dict(eee=11),dict(),dict(woo=11,eee=-7),dict(woo=21,eee=-14)]
ABRE[:]=[dict(lip=0.,woo=10,eee=-5,smile=-.2),dict(lip=.035),dict(lip=.07),dict(lip=.11),dict(lip=.155),dict(lip=.205),dict(lip=.26),dict(lip=.31,aaa=10),dict(lip=.32,aaa=32)]
POSES=CFG["poses"]
E=1.25; X0,Y0,X1,Y1=CFG["corte"]               # corte do busto na arte original
RM=CFG["boca"]; RO=CFG["olhos"]      # retângulos na arte original
w,h=round((X1-X0)*E),round((Y1-Y0)*E)
base=cv2.resize(ORIG[Y0:Y1,X0:X1],(w,h),interpolation=cv2.INTER_CUBIC).astype(np.float32)/255
a=math.radians(ROT); N=1024
# recorte(N) -> quadro final
k=LADO/N; c,s=math.cos(a)*k*E,math.sin(a)*k*E
Mx=np.array([[c,-s,(CX-X0)*E-(c-s)*N/2],[s,c,(CY-Y0)*E-(s+c)*N/2]])
g=np.abs((np.arange(N)+.5)/N-.5); e=np.clip((.5-g)/.07,0,1); m=np.outer(e,e).astype(np.float32); m[:N//2]=np.minimum(1,np.tile(e,(N//2,1)))
m=cv2.warpAffine(m,Mx,(w,h))[...,None]
def quadro(im,ret=None):
    if ret is None: z=nitido(im); z=cv2.resize(z,(N,N),interpolation=cv2.INTER_AREA)
    else:   # só a parte que interessa passa pela nitidez
        x0,y0,x1,y1=ret; ca,sa=math.cos(a),math.sin(a)
        P=[((x-CX)*ca+(y-CY)*sa,-(x-CX)*sa+(y-CY)*ca) for x in(x0,x1) for y in(y0,y1)]
        q=[int(np.clip((f(p[i] for p in P)/LADO+.5)*512+o,0,512)) for i,f,o in((0,min,-10),(1,min,-10),(0,max,10),(1,max,10))]
        z=np.zeros((N,N,3),np.float32); t=nitido(im[q[1]:q[3],q[0]:q[2]])
        z[q[1]*2:q[3]*2,q[0]*2:q[2]*2]=cv2.resize(t,((q[2]-q[0])*2,(q[3]-q[1])*2),interpolation=cv2.INTER_AREA)
    sua=cv2.resize(im,(N,N),interpolation=cv2.INTER_CUBIC); z=z*.65+sua*.35
    return np.clip(base*(1-m)+cv2.warpAffine(z.astype(np.float32),Mx,(w,h),flags=cv2.INTER_LINEAR)*m,0,1)
def salva(im,nome,ret=None):
    if ret: x0,y0,x1,y1=[round(v*E) for v in(ret[0]-X0,ret[1]-Y0,ret[2]-X0,ret[3]-Y0)]; im=im[y0:y1,x0:x1]
    Image.fromarray((im*255+.5).astype('u1')).save(nome,quality=93,method=4)
if __name__=='__main__':
    p=int(sys.argv[2]); D=f'out/{p}'; os.makedirs(D,exist_ok=True)
    def faz(nome,ret,f):
        if not os.path.exists(f'{D}/{nome}.webp'): salva(quadro(f(),ret),f'{D}/{nome}.webp',ret)
    if not os.path.exists(f'{D}/base.png'): salva(quadro(boca(0,1,pose=POSES[p])),f'{D}/base.png')
    for n,kw in {'aberto':{},'meio':dict(eye=.17),'fechado':dict(eye=0.),'cima':dict(brow=9),'alto':dict(brow=20)}.items():
        faz('olho-'+n,RO,lambda:boca(0,1,pose=POSES[p],**kw))
    for f in range(4):
        for o in range(9): faz(f'boca-{o}-{f}',RM,lambda:boca(o,f,pose=POSES[p]))
    print('ok',p)

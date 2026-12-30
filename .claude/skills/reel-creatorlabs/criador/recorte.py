"""Fundo transparente de cada pose. Uso: python recorte.py <pasta out> <modelo BiRefNet .onnx> <arte> <x0> <y0> <escala>"""
import sys,glob,os,numpy as np,cv2,onnxruntime as o
from PIL import Image
out,mod,arte,X0,Y0,E=sys.argv[1],sys.argv[2],sys.argv[3],int(sys.argv[4]),int(sys.argv[5]),float(sys.argv[6])
op=o.SessionOptions(); op.enable_cpu_mem_arena=False; op.enable_mem_pattern=False     # sem isso passa de 15 GB
s=o.InferenceSession(mod,op,providers=['CPUExecutionProvider']); A=np.array(Image.open(arte).convert('RGB')); H,W=A.shape[:2]
for d in sorted(glob.glob(out+'/*/base.png')):
    if os.path.exists(d.replace('.png','.webp')): continue
    b=np.array(Image.open(d).convert('RGB')); h,w=round(b.shape[0]/E),round(b.shape[1]/E)
    f=A.copy(); f[Y0:Y0+h,X0:X0+w]=cv2.resize(b,(w,h),interpolation=cv2.INTER_AREA)
    x=((cv2.resize(f,(1024,1024),interpolation=cv2.INTER_AREA)/255.-(.485,.456,.406))/(.229,.224,.225)).astype('f4').transpose(2,0,1)[None]
    y=1/(1+np.exp(-s.run(None,{s.get_inputs()[0].name:x})[-1][0,0])); y=np.clip((cv2.resize(y,(W,H),interpolation=cv2.INTER_CUBIC)-.04)/.92,0,1)[Y0:Y0+h,X0:X0+w]
    a=cv2.resize(y,(b.shape[1],b.shape[0]),interpolation=cv2.INTER_CUBIC).clip(0,1)
    Image.fromarray(np.dstack([b,(a*255).astype('u1')])).save(d.replace('.png','.webp'),quality=95,method=5,exact=True); print(d); break      # uma pose por execução: libera a memória

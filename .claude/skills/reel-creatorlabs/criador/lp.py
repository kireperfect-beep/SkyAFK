import json,torch,yaml,numpy as np,time,glob,math,sys
sys.path.insert(0,'.')
from PIL import Image
from src.modules.appearance_feature_extractor import AppearanceFeatureExtractor as A
from src.modules.motion_extractor import MotionExtractor as M
from src.modules.warping_network import WarpingNetwork as Wn
from src.modules.spade_generator import SPADEDecoder as G
from src.modules.stitching_retargeting_network import StitchingRetargetingNetwork as St
torch.set_grad_enabled(False)
P=yaml.safe_load(open('src/config/models.yaml'))['model_params']
ld=lambda n:torch.load(f'w/{n}.pth',map_location='cpu',weights_only=True)
F_=A(**P['appearance_feature_extractor_params']);F_.load_state_dict(ld('appearance_feature_extractor'));F_.eval()
M_=M(**P['motion_extractor_params']);M_.load_state_dict(ld('motion_extractor'));M_.eval()
W_=Wn(**P['warping_module_params']);W_.load_state_dict(ld('warping_module'));W_.eval()
G_=G(**P['spade_generator_params']);G_.load_state_dict(ld('spade_generator'));G_.eval()
ck=ld('stitching_retargeting_module'); sr={}
for k,n in (('stitching','retarget_shoulder'),('lip','retarget_mouth'),('eye','retarget_eye')):
    m=St(**P['stitching_retargeting_module_params'][k]);m.load_state_dict({a.replace('module.',''):b for a,b in ck[n].items()});sr[k]=m.eval()
CFG=json.load(open(sys.argv[1]))      # ver references/avatares.md
ORIG=np.array(Image.open(CFG['arte']).convert('RGB'))
CX,CY=CFG['centro'];LADO,ROT=float(CFG['lado']),float(CFG['inclinacao'])
def grade(n):   # coordenadas na imagem original de cada pixel do recorte
    a=math.radians(ROT);g=(np.arange(n)+.5)/n-.5;u,v=np.meshgrid(g*LADO,g*LADO)
    return CX+u*math.cos(a)-v*math.sin(a),CY+u*math.sin(a)+v*math.cos(a)
def recorte(n):
    x,y=grade(n*2);im=torch.from_numpy(ORIG).permute(2,0,1)[None].float()/255
    q=torch.from_numpy(np.stack([(x+.5)/ORIG.shape[1]*2-1,(y+.5)/ORIG.shape[0]*2-1],-1))[None].float()
    return torch.nn.functional.avg_pool2d(torch.nn.functional.grid_sample(im,q,padding_mode='border',align_corners=False),2)
def rot(p,y,r):
    p,y,r=[torch.tensor(math.radians(v)) for v in (p,y,r)];c,s=torch.cos,torch.sin
    X=torch.tensor([[1,0,0],[0,c(p),-s(p)],[0,s(p),c(p)]]);Y=torch.tensor([[c(y),0,s(y)],[0,1,0],[-s(y),0,c(y)]]);Z=torch.tensor([[c(r),-s(r),0],[s(r),c(r),0],[0,0,1]])
    return (Z@Y@X).T
src=recorte(256);k=M_(src)
deg=lambda b:float((torch.softmax(b,1)*torch.arange(66)).sum()*3-97.5)
PO=[deg(k[n]) for n in('pitch','yaw','roll')];KP=k['kp'].view(1,21,3);EXP=k['exp'].view(1,21,3);SC=k['scale'].view(1,1,1);TT=k['t'].clone();TT[:,2]=0;TT=TT.view(1,1,3)
XS=SC*(KP@rot(*PO)+EXP)+TT; FS=F_(src)
def exp_delta(aaa=0,eee=0,woo=0,smile=0,blink=0,brow=0):
    d=torch.zeros(1,21,3)
    def a(i,j,v):d[0,i,j]+=v
    a(19,1,aaa*.001);a(19,2,aaa*.0001);a(17,1,-aaa*.0001)
    a(20,2,-eee*.001);a(20,1,-eee*.001);a(14,1,-eee*.001)
    a(14,1,woo*.001);a(3,1,-woo*.0005);a(7,1,-woo*.0005);a(17,2,-woo*.0005)
    a(20,1,-smile*.01);a(14,1,-smile*.02);a(17,1,smile*.0065);a(17,2,smile*.003);a(13,1,-smile*.00275);a(16,1,-smile*.00275);a(3,1,-smile*.0035);a(7,1,-smile*.0035)
    a(11,1,-blink*.001);a(13,1,blink*.0003);a(15,1,-blink*.001);a(16,1,blink*.0003)
    if brow>0:a(1,1,brow*.001);a(2,1,-brow*.001)
    else:a(1,0,-brow*.001);a(2,0,brow*.001);a(1,1,brow*.0003);a(2,1,-brow*.0003)
    return d
def gera(lip=None,pose=(0,0,0),src_lip=.32,eye=None,src_eye=.36,**e):
    x=SC*(KP@rot(*[a+b for a,b in zip(PO,pose)])+EXP+exp_delta(**e))+TT
    if lip is not None: x=x+sr['lip'](torch.cat([XS.view(1,-1),torch.tensor([[src_lip,lip]])],1)).view(1,21,3)
    if eye is not None: x=x+sr['eye'](torch.cat([XS.view(1,-1),torch.tensor([[src_eye,src_eye,eye]])],1)).view(1,21,3)
    d=sr['stitching'](torch.cat([XS.view(1,-1),x.view(1,-1)],1)); x=x+d[:,:63].view(1,21,3);x[...,:2]+=d[:,63:].view(1,1,2)
    return G_(feature=W_(FS,kp_source=XS,kp_driving=x)['out'])[0].permute(1,2,0).clamp(0,1).numpy()
import torch.nn as nn
class SRV(nn.Module):
    def __init__(s,nf=64,nc=32):
        super().__init__();b=[nn.Conv2d(3,nf,3,1,1),nn.PReLU(nf)]
        for _ in range(nc):b+=[nn.Conv2d(nf,nf,3,1,1),nn.PReLU(nf)]
        b+=[nn.Conv2d(nf,48,3,1,1)];s.body=nn.ModuleList(b)
    def forward(s,x):
        o=x
        for l in s.body:o=l(o)
        return nn.functional.pixel_shuffle(o,4)+nn.functional.interpolate(x,scale_factor=4,mode='nearest')
SR=SRV();SR.load_state_dict(torch.load('sr.pth',map_location='cpu',weights_only=True)['params']);SR.eval()
def nitido(a): # HxWx3 0..1 -> 4x
    return SR(torch.from_numpy(a).permute(2,0,1)[None].float())[0].permute(1,2,0).clamp(0,1).numpy()
ABRE=[dict(lip=0.,smile=-.05),dict(lip=.05),dict(lip=.1),dict(lip=.16),dict(lip=.22),dict(lip=.29,aaa=8),dict(lip=.32,aaa=32)]
FORMA=[dict(eee=11),dict(),dict(woo=14,eee=-9),dict(woo=27,eee=-19)]
def boca(o,f,**k):
    a=dict(ABRE[o]);
    for q,v in FORMA[f].items():a[q]=a.get(q,0)+v
    return gera(**a,**k)

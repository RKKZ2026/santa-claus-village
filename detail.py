"""Photo-informed winter architecture. Original procedural textures, not projected photographs."""
from __future__ import annotations
import math, collections, random, struct, json, io
from array import array
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import base as b
P=Path(__file__).resolve().parent
# color, texture, roughness, emissive color (linear RGB)
M={
 'log':('FFFFFF','log',.86,None),'redlog':('FFFFFF','redlog',.85,None),'timber':('FFFFFF','timber',.87,None),
 'lightwood':('B68B5C',None,.85,None),'stone':('FFFFFF','stone',.95,None),'snow':('FFFFFF','snow',.95,None),
 'roof':('FFFFFF','roof',.68,None),'spire':('FFFFFF','spire',.68,None),'redspire':('FFFFFF','redspire',.7,None),
 'trim':('72462D',None,.8,None),'ivory':('ECE3CB',None,.8,None),'red':('9D342B',None,.75,None),
 'glass':('E0AE68',None,.26,(.40,.20,.055)),'darkglass':('4D686D',None,.28,None),
 'light':('FAD898',None,.35,(.9,.42,.09)),'metal':('354D51',None,.52,None),
 'pine':('28493E',None,.95,None),'pine2':('3F6051',None,.95,None),'bark':('584536',None,.95,None),
 'tree_snow':('D8E4EA',None,.94,None),'road':('707B81',None,.96,None),'path':('BEC6C7',None,.95,None),
 'sign':('FFFFFF','sign',.7,None),'office_sign':('FFFFFF','office_sign',.8,None),
 'hotel_sign':('FFFFFF','hotel_sign',.8,None),'white':('EFF4F5',None,.94,None),
 'concrete':('ABB2AE',None,.85,None),'dark':('30302B',None,.9,None),'commercial':('BEA98C',None,.85,None),
 'blueglass':('65949F',None,.25,None)
}
FONT='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def font_at(size):
 try:return ImageFont.truetype(FONT,size)
 except OSError:
  try:return ImageFont.truetype('DejaVuSans-Bold.ttf',size)
  except OSError:return ImageFont.load_default()

def png(img):
 o=io.BytesIO();img.save(o,format='PNG',optimize=True);return o.getvalue()
def jpeg(img):
 o=io.BytesIO();img.save(o,format='JPEG',quality=93,subsampling=0,optimize=True);return o.getvalue()
def make_textures():
 rng=np.random.default_rng(42); N=256; yy,xx=np.indices((N,N))
 tex={}
 def timber(color,vertical=False):
  # Periodic log profiles with grain, knots and thin dark joints.
  v=xx if vertical else yy; u=yy if vertical else xx
  n=8 if not vertical else 16; t=(v/(N/n))%1
  grain=3*np.sin(u*.25+np.sin(v*.16)*2)+1.7*np.sin(u*.66+v*.13)
  shade=.80+.22*np.sin(np.pi*t)**.65-.22*(t<.07)-.13*(t>.95)
  base=np.array(color)[None,None,:]*shade[...,None]+grain[...,None]+rng.normal(0,2.2,(N,N,1))
  img=Image.fromarray(np.uint8(np.clip(base,0,255)),'RGB')
  d=ImageDraw.Draw(img)
  for _ in range(12):
   x=int(rng.integers(10,N-10)); y=int(rng.integers(10,N-10));a=int(rng.integers(4,10));c=tuple(max(0,int(k*.58)) for k in color)
   if vertical:d.ellipse((x-2,y-a,x+2,y+a),outline=c,width=1)
   else:d.ellipse((x-a,y-2,x+a,y+2),outline=c,width=1)
  return jpeg(img)
 tex['log']=timber((90,61,43));tex['redlog']=timber((151,61,44));tex['timber']=timber((151,106,68),True)
 # Voronoi masonry: material texture generated from synthetic stones.
 centers=rng.uniform(0,N,(48,2)); dist=[]
 for x,y in centers:
  dx=np.minimum(abs(xx-x),N-abs(xx-x));dy=np.minimum(abs(yy-y),N-abs(yy-y));dist.append(dx*dx+dy*dy)
 dist=np.stack(dist); idx=dist.argmin(axis=0); ds=np.partition(dist,1,axis=0)
 edge=np.sqrt(ds[1])-np.sqrt(ds[0])
 pal=np.array([[117,117,110],[134,125,109],[150,141,126],[101,105,101],[163,155,142]])
 stone=pal[rng.integers(0,len(pal),size=len(centers))][idx].astype(float)
 stone+=rng.normal(0,5,(N,N,1));stone=np.where((edge<1.8)[...,None],np.array([75,75,70]),stone)
 tex['stone']=jpeg(Image.fromarray(np.uint8(np.clip(stone,0,255)),'RGB'))
 # snow and standing-seam roofs
 smooth=np.sin(xx*.045)*np.cos(yy*.053)*2.3+rng.normal(0,1.7,(N,N))
 tex['snow']=jpeg(Image.fromarray(np.uint8(np.clip(np.array([239,243,246])+smooth[...,None],0,255)),'RGB'))
 def seam(c):
  t=xx%32; sh=np.where(t<2,-26,np.where(t==2,16,0))+2*np.sin(yy*.18)+rng.normal(0,2,(N,N))
  return jpeg(Image.fromarray(np.uint8(np.clip(np.array(c)+sh[...,None],0,255)),'RGB'))
 tex['roof']=seam((65,80,84));tex['spire']=seam((65,71,69));tex['redspire']=seam((113,64,54))
 def sign(key,text,roundsign=False):
  im=Image.new('RGB',(256,256) if roundsign else (512,128),(151,37,31));d=ImageDraw.Draw(im)
  if roundsign:
   d.ellipse((8,8,248,248),fill='#F2D9AC',outline='#9C362E',width=7)
   # original stylised Santa motif, not a copied commercial mark
   d.polygon([(77,118),(106,60),(155,72),(188,125)],fill='#B32E29')
   d.ellipse((94,110,163,183),fill='#FFF5DB');d.ellipse((118,129,127,138),fill='#674033')
   d.ellipse((150,55,165,70),fill='white');d.rounded_rectangle((74,112,187,125),5,fill='white')
   for line,y,size in [('SANTA CLAUS',27,19),('OFFICE',205,20)]:
    font=font_at(size);d.text((128,y),line,font=font,fill='#692E26',anchor='mt')
  else:
   d.rounded_rectangle((6,6,506,122),15,outline='#F5D29B',width=5)
   font=font_at(32 if len(text)>17 else 40);d.text((256,64),text,font=font,anchor='mm',fill='#FFF1D4')
  tex[key]=png(im)
 sign('sign','',True);sign('office_sign','SANTA CLAUS OFFICE');sign('hotel_sign','HOLIDAY VILLAGE')
 return tex

class DetailMesh:
 def __init__(self):self.parts=collections.defaultdict(list);self.preview=[];self.textures=make_textures();self.roof_audit=[]
 def tri(self,a,c,d,mat,uv=None):
  u=[c[i]-a[i] for i in range(3)];v=[d[i]-a[i] for i in range(3)]
  n=(u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]);mag=math.sqrt(sum(x*x for x in n))
  if mag<1e-8:return
  n=tuple(x/mag for x in n)
  if uv is None:
   if abs(n[2])>.75:uv=[(p[0]/4,p[1]/4) for p in (a,c,d)]
   else:
    l=math.hypot(n[0],n[1]); t=(-n[1]/l,n[0]/l) if l else (1,0)
    # 8 horizontal log courses per 2.2m; upright wood tiling on elevation.
    uv=[((p[0]*t[0]+p[1]*t[1])/4,p[2]/2.2) for p in (a,c,d)]
  vals=self.parts[mat]
  for p,q in zip((a,c,d),uv):vals.append((p[0],p[2],-p[1],n[0],n[2],-n[1],q[0],1-q[1]))
  self.preview.append((a,c,d,mat,n))
 def quad(self,a,c,d,e,mat,uv=None):
  self.tri(a,c,d,mat,None if uv is None else (uv[0],uv[1],uv[2]));self.tri(a,d,e,mat,None if uv is None else (uv[0],uv[2],uv[3]))
 def poly(self,p,z,mat):
  for i,j,k in b.triangulate(p):self.tri((*p[i],z),(*p[j],z),(*p[k],z),mat)
 def prism(self,p,z0,z1,wall,top=None,bottom=False):
  if z1<=z0:return
  for a,c in zip(p,p[1:]+p[:1]):self.quad((*a,z0),(*c,z0),(*c,z1),(*a,z1),wall)
  if top:self.poly(p,z1,top)
  if bottom:
   for i,j,k in b.triangulate(p):self.tri((*p[k],z0),(*p[j],z0),(*p[i],z0),wall)
 def cone(self,p,z0,z1,mat):
  cx=sum(x for x,y in p)/len(p);cy=sum(y for x,y in p)/len(p)
  for a,c in zip(p,p[1:]+p[:1]):self.tri((*a,z0),(*c,z0),(cx,cy,z1),mat)
 def strip(self,a,c,w,z,mat):
  dx,dy=c[0]-a[0],c[1]-a[1];l=math.hypot(dx,dy)
  if l<.1:return
  x,y=-dy/l*w/2,dx/l*w/2
  self.quad((a[0]-x,a[1]-y,z),(c[0]-x,c[1]-y,z),(c[0]+x,c[1]+y,z),(a[0]+x,a[1]+y,z),mat)
 def glb(self,path):
  data=bytearray();views=[];access=[];prims=[];materials=[];images=[];textures=[]
  def view(blob,target=None,stride=None):
   off=len(data);data.extend(blob);n=len(blob);data.extend(b'\0'*((-n)%4))
   v={'buffer':0,'byteOffset':off,'byteLength':n}
   if target:v['target']=target
   if stride:v['byteStride']=stride
   views.append(v);return len(views)-1
  tex_idx={}
  for key,img in self.textures.items():
   iv=view(img);images.append({'name':key,'bufferView':iv,'mimeType':'image/png' if img.startswith(b'\x89PNG') else 'image/jpeg'});textures.append({'source':len(images)-1,'sampler':0});tex_idx[key]=len(textures)-1
  for name,values in sorted(self.parts.items()):
   color,t,rough,em=M[name];rgb=b.tint(color);rgb=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in rgb]
   pbr={'baseColorFactor':[*rgb,1.0],'metallicFactor':0,'roughnessFactor':rough}
   if t:pbr['baseColorTexture']={'index':tex_idx[t]}
   mat={'name':name,'doubleSided':True,'pbrMetallicRoughness':pbr}
   if em:mat['emissiveFactor']=list(em)
   materials.append(mat)
   uniques={};verts=[];inds=[]
   for v in values:
    key=tuple(round(x,5) for x in v)
    idx=uniques.get(key)
    if idx is None:idx=len(verts);uniques[key]=idx;verts.append(v)
    inds.append(idx)
   a=np.asarray(verts,dtype='<f4'); typ='<u2' if len(verts)<65536 else '<u4'; ic=5123 if typ=='<u2' else 5125
   vi=view(a.tobytes(),34962,32); ii=view(np.array(inds,dtype=typ).tobytes(),34963)
   k=len(access)
   access.extend([{'bufferView':vi,'byteOffset':0,'componentType':5126,'count':len(verts),'type':'VEC3','min':a[:,:3].min(axis=0).tolist(),'max':a[:,:3].max(axis=0).tolist()},
    {'bufferView':vi,'byteOffset':12,'componentType':5126,'count':len(verts),'type':'VEC3'},
    {'bufferView':vi,'byteOffset':24,'componentType':5126,'count':len(verts),'type':'VEC2'},
    {'bufferView':ii,'componentType':ic,'count':len(inds),'type':'SCALAR','min':[0],'max':[len(verts)-1]}])
   prims.append({'attributes':{'POSITION':k,'NORMAL':k+1,'TEXCOORD_0':k+2},'indices':k+3,'material':len(materials)-1,'mode':4})
  d={'asset':{'version':'2.0','generator':'Santa Claus Village winter v3 • original photo-informed geometry','copyright':b.ATTR},'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'mesh':0,'name':'Santa Claus Village winter'}],'meshes':[{'primitives':prims}],'buffers':[{'byteLength':len(data)}],'bufferViews':views,'accessors':access,'materials':materials,'images':images,'textures':textures,'samplers':[{'magFilter':9729,'minFilter':9987,'wrapS':10497,'wrapT':10497}]}
  j=json.dumps(d,separators=(',',':'),ensure_ascii=True).encode();j+=b' '*((-len(j))%4)
  path.write_bytes(struct.pack('<4sII',b'glTF',2,12+8+len(j)+8+len(data))+struct.pack('<I4s',len(j),b'JSON')+j+struct.pack('<I4s',len(data),b'BIN\0')+data)

def rect(cx,cy,w,l,theta):
 c,s=math.cos(theta),math.sin(theta)
 return [(cx+c*x-s*y,cy+s*x+c*y) for x,y in [(-w/2,-l/2),(w/2,-l/2),(w/2,l/2),(-w/2,l/2)]]
def midpoint(p):return (sum(x for x,y in p)/len(p),sum(y for x,y in p)/len(p))
def frame(poly):
 # Minimum bounding rectangle from footprint edges.
 best=None
 for p,q in zip(poly,poly[1:]+poly[:1]):
  th=math.atan2(q[1]-p[1],q[0]-p[0]); c,s=math.cos(th),math.sin(th)
  x=[p[0]*c+p[1]*s for p in poly];y=[-p[0]*s+p[1]*c for p in poly]
  w,l=max(x)-min(x),max(y)-min(y)
  if best is None or w*l<best[0]:best=(w*l,th,w,l,(max(x)+min(x))/2,(max(y)+min(y))/2)
 _,th,w,l,x,y=best;c,s=math.cos(th),math.sin(th);cx=x*c-y*s;cy=x*s+y*c
 if l>w:th+=math.pi/2; w,l=l,w
 return cx,cy,w,l,th
def cut(p,axis,mid,keep):
 # clip one triangle against roof ridge half-plane
 out=[]
 def value(q):return (q[0]*axis[0]+q[1]*axis[1]-mid)*keep
 for a,c in zip(p,p[1:]+p[:1]):
  x,y=value(a),value(c)
  if x>=-1e-8:out.append(a)
  if (x>0)!=(y>0):
   t=x/(x-y);out.append((a[0]+(c[0]-a[0])*t,a[1]+(c[1]-a[1])*t))
 return out
def panel(mesh,cx,cy,z,w,h,t,n,mat,offset=.014):
 x,y=cx+n[0]*offset,cy+n[1]*offset
 a=(x-t[0]*w/2,y-t[1]*w/2,z-h/2);c=(x+t[0]*w/2,y+t[1]*w/2,z-h/2)
 d=(c[0],c[1],z+h/2);e=(a[0],a[1],z+h/2)
 mesh.quad(a,c,d,e,mat,((0,0),(1,0),(1,1),(0,1)) if mat in ('sign','office_sign','hotel_sign') else None)
def window(mesh,x,y,z,w,h,t,n,trim='ivory',grid=False,warm=False):
 panel(mesh,x,y,z,w+.14,h+.14,t,n,trim,.035);panel(mesh,x,y,z,w,h,t,n,'glass' if warm else 'darkglass',.05)
 if grid:
  for i in (-1,0,1):
   if i!=0:panel(mesh,x+t[0]*w*i/3,y+t[1]*w*i/3,z,.045,h,t,n,trim,.065)
  panel(mesh,x,y,z,w,.045,t,n,trim,.065);panel(mesh,x,y,z,.045,h,t,n,trim,.065)
 else:panel(mesh,x,y,z,.045,h,t,n,trim,.065)
def arch_window(mesh,x,y,z,w,h,t,n,trim='ivory'):
 # A distinctly arched upper tower window, with a wooden surround and mullions.
 def shape(width,height,mat,offset):
  r=width/2;bottom=-height/2;mid=height/2-r
  pts=[(-r,bottom),(r,bottom),(r,mid)]+[(r*math.cos(a*math.pi/10),mid+r*math.sin(a*math.pi/10)) for a in range(1,11)]
  C=(x+n[0]*offset,y+n[1]*offset,z)
  def pos(q):return(C[0]+t[0]*q[0],C[1]+t[1]*q[0],C[2]+q[1])
  for i in range(1,len(pts)-1):mesh.tri(pos(pts[0]),pos(pts[i]),pos(pts[i+1]),mat)
 shape(w+.18,h+.18,trim,.035);shape(w,h,'glass',.056)
 panel(mesh,x,y,z-.13,.07,h-.27,t,n,trim,.07)
 for zz in (z-h*.20,z+h*.03,z+h*.21):panel(mesh,x,y,zz,w,.055,t,n,trim,.07)
def railing(mesh,a,c):
 length=math.dist(a,c);n=max(1,round(length/1.75))
 for j in range(n+1):
  x=a[0]+(c[0]-a[0])*j/n;y=a[1]+(c[1]-a[1])*j/n
  mesh.prism(rect(x,y,.22,.22,0),.11,1.13,'red','snow')
 for z in (.55,1.05):beam(mesh,(*a,z),(*c,z),.16,.14,'red')
def lights_on_edge(mesh,a,c,z,step=.62):
 length=math.dist(a,c);n=max(1,int(length/step))
 for i in range(n+1):
  t=i/n;x=a[0]+(c[0]-a[0])*t;y=a[1]+(c[1]-a[1])*t
  mesh.prism(rect(x,y,.082,.082,0),z-.045,z+.045,'light','light')
def facade(mesh,p,z0,eave,wall,detail=False,trim='ivory',density=3.4,door=False,seed=0,exclude=(),arched=False,skip_edges=()):
 if eave-z0<1.6:return
 rng=random.Random(seed)
 for i,(a,c) in enumerate(zip(p,p[1:]+p[:1])):
  l=math.dist(a,c)
  if l<3.2 or i in skip_edges:continue
  t=((c[0]-a[0])/l,(c[1]-a[1])/l);n=(t[1],-t[0])
  count=max(1,min(15,int(l/density)))
  # not every wall is glazed; still preserve readable facade architecture.
  if not detail:count=min(count,5)
  for j in range(count):
   frac=(j+1)/(count+1)
   x=a[0]+(c[0]-a[0])*frac;y=a[1]+(c[1]-a[1])*frac
   if any(inside_convex((x,y),ring,.15) for ring in exclude):continue
   if door and i==0 and j==count//2:
    panel(mesh,x,y,z0+1.08,.95,2.05,t,n,trim,.055);panel(mesh,x,y,z0+1.08,.76,1.86,t,n,'red',.07);continue
   h=min(1.45,(eave-z0)*.45);w=min(1.35,l/(count+1)*.55)
   if arched and eave-z0>2.7:arch_window(mesh,x,y,z0+(eave-z0)*.52,min(w*1.12,1.6),min(2.35,eave-z0-.48),t,n,trim)
   else:window(mesh,x,y,z0+max(1.1,(eave-z0)*.58),w,h,t,n,trim,detail,rng.random()<.55)
def inside_convex(q,ring,margin=0):
 return all((c[0]-a[0])*(q[1]-a[1])-(c[1]-a[1])*(q[0]-a[0])>=-margin*math.dist(a,c)-1e-7 for a,c in zip(ring,ring[1:]+ring[:1]))
def offset_ring(p,dist):
 # An actual parallel edge offset, not an unrelated roof centre or rotated bounding box.
 # Limit sharp miters; fall back to the exact wall ring on complex self-crossing offsets.
 if not dist:return p[:]
 r=[]
 for i,v in enumerate(p):
  a,c=p[i-1],p[(i+1)%len(p)];la,lc=math.dist(a,v),math.dist(v,c)
  if min(la,lc)<1e-5:return p[:]
  na=((v[1]-a[1])/la,(a[0]-v[0])/la);nc=((c[1]-v[1])/lc,(v[0]-c[0])/lc)
  den=1+na[0]*nc[0]+na[1]*nc[1]
  if den<.15:return p[:]
  r.append((v[0]+dist*(na[0]+nc[0])/den,v[1]+dist*(na[1]+nc[1])/den))
 if b.area(r)<b.area(p):return p[:]
 def cross(a,c,d):return (c[0]-a[0])*(d[1]-a[1])-(c[1]-a[1])*(d[0]-a[0])
 n=len(r)
 for i in range(n):
  a,c=r[i],r[(i+1)%n]
  for j in range(i+2,n):
   if i==0 and j==n-1:continue
   d,e=r[j],r[(j+1)%n]
   if cross(a,c,d)*cross(a,c,e)<-1e-9 and cross(d,e,a)*cross(d,e,c)<-1e-9:return p[:]
 return r
def subtract_convex(poly,ring):
 out=[];part=poly
 for a,c in zip(ring,ring[1:]+ring[:1]):
  axis=(a[1]-c[1],c[0]-a[0]);mid=a[0]*axis[0]+a[1]*axis[1]
  outside=cut(part,axis,mid,-1);part=cut(part,axis,mid,1)
  if len(outside)>=3 and abs(b.area(outside))>1e-8:out.append(outside)
  if len(part)<3 or abs(b.area(part))<1e-8:break
 return out
def draw_poly(mesh,q,z,mat,reverse=False):
 for j in range(1,len(q)-1):
  a,c,d=(*q[0],z(q[0])),(*q[j],z(q[j])),(*q[j+1],z(q[j+1]))
  mesh.tri(a,d,c,mat) if reverse else mesh.tri(a,c,d,mat)
def roof_exact(mesh,p,eave,rise,wall,theta=None,overhang=.35,roof_mat='snow',base=0,detail=False,hipped=False,cutouts=(),wall_ring=None,roof_ring=None,soffit_extra=()):
 # Roof, fascia and underside share exactly the same coordinate frame and vertices.
 # wall_ring may be the recessed cabin front, with roof still following the mapped footprint.
 support=p if wall_ring is None else wall_ring
 cx,cy,w,l,th=frame(p);th=th if theta is None else theta
 axis=(-math.sin(th),math.cos(th));vals=[x*axis[0]+y*axis[1] for x,y in p];lo,hi=min(vals),max(vals);mid=(lo+hi)/2
 roof_base=p if roof_ring is None else roof_ring
 rr=offset_ring(roof_base,overhang)
 soffit_support=support if len(support)==len(roof_base) else roof_base
 # Roof surfaces are the lower envelope of planar slopes. Clip every facet at
 # the exact crease lines instead of deforming a roof mesh or moving it off-centre.
 slope=rise/max(.1,(hi-lo)/2)
 planes=[(axis[0]*slope,axis[1]*slope,eave-lo*slope),(-axis[0]*slope,-axis[1]*slope,eave+hi*slope)]
 if hipped:
  along=(math.cos(th),math.sin(th));us=[x*along[0]+y*along[1] for x,y in p];u0,u1=min(us),max(us)
  hs=rise/max(.15,min((u1-u0)*.5,(hi-lo)*.52))
  planes.extend([(along[0]*hs,along[1]*hs,eave-u0*hs),(-along[0]*hs,-along[1]*hs,eave+u1*hs)])
 def value(plane,q):return plane[0]*q[0]+plane[1]*q[1]+plane[2]
 def z(q):return min(value(f,q) for f in planes)
 def partition(poly):
  for i,f in enumerate(planes):
   q=poly
   for j,g in enumerate(planes):
    if i==j:continue
    q=cut(q,(g[0]-f[0],g[1]-f[1]),f[2]-g[2],1)
    if len(q)<3:break
   if len(q)>=3 and abs(b.area(q))>1e-8:yield q
 def split(a,c):
  ts=[0.,1.]
  for i,f in enumerate(planes):
   for g in planes[i+1:]:
    va=value(f,a)-value(g,a);vc=value(f,c)-value(g,c)
    if va*vc< -1e-12:ts.append(va/(va-vc))
  for ring in cutouts:
   for u,v in zip(ring,ring[1:]+ring[:1]):
    va=(v[0]-u[0])*(a[1]-u[1])-(v[1]-u[1])*(a[0]-u[0])
    vc=(v[0]-u[0])*(c[1]-u[1])-(v[1]-u[1])*(c[0]-u[0])
    if va*vc< -1e-12:ts.append(va/(va-vc))
  return [(a[0]+(c[0]-a[0])*t,a[1]+(c[1]-a[1])*t) for t in sorted(set(ts))]
 def outside(q):return not any(inside_convex(q,ring,.0001) for ring in cutouts)
 for a,c in zip(support,support[1:]+support[:1]):
  seq=split(a,c)
  for a1,c1 in zip(seq,seq[1:]):
   if outside(midpoint([a1,c1])):mesh.quad((*a1,base),(*c1,base),(*c1,z(c1)),(*a1,z(a1)),wall)
 # Cut at each ridge, hip and tower intersection; the roof is never a floating plane.
 for i,j,k in b.triangulate(rr):
  pieces=list(partition([rr[i],rr[j],rr[k]]))
  for ring in cutouts:
   pieces=[q for poly in pieces for q in subtract_convex(poly,ring)]
  for q in pieces:draw_poly(mesh,q,lambda a:z(a)+.14,roof_mat)
 for i,(a,c) in enumerate(zip(rr,rr[1:]+rr[:1])):
  j=(i+1)%len(rr);seq=split(a,c)
  for a1,c1 in zip(seq,seq[1:]):
   if outside(midpoint([a1,c1])):mesh.quad((*a1,z(a1)-.05),(*c1,z(c1)-.05),(*c1,z(c1)+.14),(*a1,z(a1)+.14),'roof')
  if rr!=soffit_support:
   q=[soffit_support[j],c,a,soffit_support[i]]
   pieces=list(partition(q))
   for ring in cutouts:pieces=[q for poly in pieces for q in subtract_convex(poly,ring)]
   for pts in pieces:draw_poly(mesh,pts,lambda v:z(v)-.015,'lightwood')
 for polygon in soffit_extra:
  for q in partition(polygon[::-1]):draw_poly(mesh,q,lambda v:z(v)-.015,'lightwood')
 mesh.roof_audit.append({'kind':'hip' if hipped else 'gable','support_vertices':len(support),'roof_vertices':len(rr),'overhang_m':overhang if rr!=p else 0})
def frustum(mesh,p,q,z1,z2,mat):
 for i in range(len(p)):
  j=(i+1)%len(p);mesh.quad((*p[i],z1),(*p[j],z1),(*q[j],z2),(*q[i],z2),mat)
def ring_scaled(p,f):
 c=midpoint(p);return [(c[0]+(x-c[0])*f,c[1]+(y-c[1])*f) for x,y in p]
def cylinder(mesh,x,y,r,z0,z1,mat,n=8):mesh.prism(b.circle(x,y,r,n),z0,z1,mat,mat)
def beam(mesh,a,c,width,depth,mat):
 # rectangular structural member along arbitrary 3D segment
 ax=np.asarray(a);bx=np.asarray(c);u=bx-ax;u/=np.linalg.norm(u);v=np.cross(u,[0,0,1])
 if np.linalg.norm(v)<.05:v=np.cross(u,[0,1,0])
 v=v/np.linalg.norm(v);w=np.cross(u,v)
 p=[tuple(ax+i*v*width/2+j*w*depth/2) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
 q=[tuple(bx+i*v*width/2+j*w*depth/2) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
 for i in range(4):mesh.quad(p[i],p[(i+1)%4],q[(i+1)%4],q[i],mat)
 mesh.quad(*q,mat)
def tower_roof(mesh,support,eave,hip,peak,overhang=1.1,mat='spire',sign=False):
 # One shared wall ring determines rotation, corners, ridge and spire centre.
 cx,cy=midpoint(support);outer=offset_ring(support,overhang);mid=ring_scaled(outer,.57)
 tip=ring_scaled(outer,.024)
 for i,a in enumerate(support):
  j=(i+1)%len(support)
  mesh.quad((*support[j],eave),(*outer[j],eave),(*outer[i],eave),(*a,eave),'lightwood')
 frustum(mesh,outer,outer,eave,eave+.17,'roof')
 frustum(mesh,outer,mid,eave+.17,hip,'snow');frustum(mesh,mid,tip,hip,peak,mat)
 mesh.poly(tip,peak,'metal')
 cylinder(mesh,cx,cy,.046,peak,peak+1.35,'metal',6)
 mesh.roof_audit.append({'kind':'spire','support_center':[cx,cy],'roof_center':list(midpoint(outer)),'center_offset_m':math.dist(midpoint(support),midpoint(outer)),'support_vertices':len(support),'roof_vertices':len(outer),'overhang_m':overhang,'wall_top_m':eave,'soffit_m':eave})
 if sign and len(support)==4:
  # Original circular interpretation, models actual emblem placement without reproducing the exact logo.
  for i in range(4):
   a,c=mid[i],mid[(i+1)%4];j=(i+1)%4;s=(tip[i],tip[j])
   frac=.17
   lo1=(a[0]+(s[0][0]-a[0])*frac,a[1]+(s[0][1]-a[1])*frac)
   lo2=(c[0]+(s[1][0]-c[0])*frac,c[1]+(s[1][1]-c[1])*frac)
   edge=math.dist(lo1,lo2);t=((lo2[0]-lo1[0])/edge,(lo2[1]-lo1[1])/edge);n=(t[1],-t[0]);center=midpoint([lo1,lo2])
   # disc lies on sloping spire face. Build a textured circular fan in its local plane.
   z=hip+(peak-hip)*frac;rad=min(1.42,edge*.32);rise=(peak-hip); hvec=(s[0][0]+s[1][0]-a[0]-c[0],s[0][1]+s[1][1]-a[1]-c[1]);up=np.array([hvec[0]/2,hvec[1]/2,rise]);up/=np.linalg.norm(up)
   C=np.array([center[0]+n[0]*.035,center[1]+n[1]*.035,z]);U=np.array([t[0],t[1],0]);V=up
   for k in range(24):
    a0=k*2*math.pi/24;a1=(k+1)*2*math.pi/24
    q0=C+rad*(math.cos(a0)*U+math.sin(a0)*V);q1=C+rad*(math.cos(a1)*U+math.sin(a1)*V)
    mesh.tri(tuple(C),tuple(q0),tuple(q1),'sign',((.5,.5),(.5+.5*math.cos(a0),.5+.5*math.sin(a0)),(.5+.5*math.cos(a1),.5+.5*math.sin(a1))))
 return outer
def porch(mesh,cx,cy,w,d,th,wall='lightwood',sign='office_sign'):
 # th = horizontal front edge; forward is + local y.
 c,s=math.cos(th),math.sin(th);u=(c,s);v=(-s,c)
 def p(x,y,z):return (cx+u[0]*x+v[0]*y,cy+u[1]*x+v[1]*y,z)
 for k in range(4):
  # broad stone steps
  pc=(cx+v[0]*(d*.36+k*.23),cy+v[1]*(d*.36+k*.23))
  mesh.prism(rect(*pc,w+1.1,d*.50,th),0,.62-k*.13,'stone','concrete')
 for x in (-w*.43,w*.43):
  for y in (-d*.38,d*.38):
   X,Y,_=p(x,y,0); cylinder(mesh,X,Y,.23,.2,3.45,wall,10)
 for x in (-w*.43,w*.43):
  beam(mesh,p(x,-d*.54,3.36),p(x,d*.54,3.36),.34,.35,wall)
 for y in (-d*.52,d*.52):
  beam(mesh,p(-w/2,y,3.28),p(w/2,y,3.28),.30,.28,wall)
  beam(mesh,p(-w/2,y,3.34),p(0,y,5.0),.29,.34,wall);beam(mesh,p(0,y,5.0),p(w/2,y,3.34),.29,.34,wall)
  beam(mesh,p(0,y,3.4),p(0,y,4.9),.24,.23,wall)
 # Two snowy roof slopes, extend eaves outward.
 for signx in (-1,1):
  a=p(signx*(w/2+.45),-d*.59,3.43);c1=p(signx*(w/2+.45),d*.59,3.43);d1=p(0,d*.59,5.19);e=p(0,-d*.59,5.19)
  mesh.quad(a,c1,d1,e,'snow')
  low=lambda v:(v[0],v[1],v[2]-.16)
  mesh.quad(low(e),low(d1),low(c1),low(a),'lightwood')
  mesh.quad(a,low(a),low(e),e,'roof');mesh.quad(c1,d1,low(d1),low(c1),'roof')
  beam(mesh,a,c1,.11,.17,'roof')
  beam(mesh,p(signx*(w/2+.38),d*.58,3.41),p(0,d*.58,5.14),.075,.075,'light')
 X,Y,_=p(0,d*.55,0);panel(mesh,X,Y,3.83,w*.67,.58,(-u[0],-u[1]),v,sign,.10)
def chimney(mesh,cx,cy,z,th=0):
 p=rect(cx,cy,.7,.67,th);mesh.prism(p,z,z+1.0,'stone','metal');mesh.prism(rect(cx,cy,.86,.80,th),z+1.0,z+1.15,'metal','snow')
def building(mesh,p,t,name,height,base_m=0,seed=0):
 typ=t.get('building','yes');cx,cy,w,l,th=frame(p); lab=name or ''
 rng=random.Random(seed);A=abs(b.area(p));is_small=A<180
 detail=lab in ('Santa Claus Office','Santa Claus Holiday Village Reception','Santa Claus Gift House','Christmas House',"Santa Claus' Main Post Office",'Iittala Outlet Napapiiri','Marimekko','Mrs. Santa Claus Christmas Cottage','Roosevelt Cottage')
 wall='redlog' if typ=='cabin' or 'Holiday Village' in lab or lab in ('Christmas House','Mrs. Santa Claus Christmas Cottage') else ('timber' if typ=='bungalow' else 'log')
 if typ in ('industrial','commercial','office','service') and not detail:wall='commercial'
 if seed==995434135:
  # mapped entrance canopy is already reconstructed as the open timber porch in the office mesh.
  return 5.19,'photo_informed_shared_entrance'
 if typ=='roof':
  mesh.prism(p,max(.1,height-.28),height,'metal','snow')
  for x,y in p[::max(1,len(p)//4)]:cylinder(mesh,x,y,.12,0,height-.28,'metal',6)
  return height,'canopy'
 if lab=='Santa Claus Office':
  tx,ty=-1.5,-28.1;θ=math.radians(43)
  tower=rect(tx,ty,10.5,10.5,θ);rr=b.circle(40.6,-24.8,8.3,16)
  mesh.prism(p,0,.65,'stone')
  roof_exact(mesh,p,3.65,2.7,'log',theta=math.radians(25),base=.65,detail=True,cutouts=(tower,rr),overhang=.16)
  facade(mesh,p,.65,3.65,'log',True,'trim',3.8,False,seed,exclude=(tower,rr))
  mesh.prism(tower,0,4.45,'stone')
  mesh.prism(tower,4.45,8.95,'timber')
  for a,c in zip(tower,tower[1:]+tower[:1]):
   ll=math.dist(a,c);tang=((c[0]-a[0])/ll,(c[1]-a[1])/ll);norm=(tang[1],-tang[0])
   for j in range(4):
    f=(j+1)/5;x=a[0]+(c[0]-a[0])*f;y=a[1]+(c[1]-a[1])*f
    window(mesh,x,y,6.45,1.73,2.05,tang,norm,'trim',True,True)
   for j in range(5):
    f=j/4;x=a[0]+(c[0]-a[0])*f;y=a[1]+(c[1]-a[1])*f
    panel(mesh,x,y,6.63,.24,4.34,tang,norm,'trim',.05)
  outer=tower_roof(mesh,tower,8.95,12.7,24.5,1.6,'spire',True)
  # Round back pavilion with a flared roof transition, photographed from the air.
  mesh.prism(rr,0,.7,'stone');mesh.prism(rr,.7,5.4,'log')
  facade(mesh,rr,.7,5.4,'log',True,'trim',3.4,False,77)
  tower_roof(mesh,rr,5.4,11.2,25.4,1.25,'spire')
  # Entrance has genuine open log structure, separate snow gable and steps.
  porch(mesh,-10.0,-19.9,8.5,7.1,θ,'lightwood','office_sign')
  # Doors behind the sheltered entrance; avoid a blank wall under the portico.
  ee=min(((a,c) for a,c in zip(p,p[1:]+p[:1]) if math.dist(a,c)>3),key=lambda e:math.dist(midpoint(e),(-7.5,-23.0)))
  a,c=ee;L=math.dist(a,c);T=((c[0]-a[0])/L,(c[1]-a[1])/L);N=(T[1],-T[0]);x,y=midpoint([a,c])
  panel(mesh,x,y,1.76,2.4,2.40,T,N,'trim',.035);panel(mesh,x,y,1.76,2.18,2.25,T,N,'red',.05)
  for d in (-.50,.50):panel(mesh,x+T[0]*d,y+T[1]*d,1.98,.74,1.24,T,N,'glass',.07)
  for a,c in zip(outer,outer[1:]+outer[:1]):lights_on_edge(mesh,a,c,8.88,1.05)
  railing(mesh,(-31.8,-28.2),(-18.9,-19.0));railing(mesh,(-5.1,-10.8),(4.7,-4.1))
  # Distinctive stone-and-red Arctic Circle marker lanterns are illustrative placement.
  for x,y in [(-27,-12),(-20,-5)]:
   mesh.prism(rect(x,y,.74,.74,θ),0,.68,'stone','stone')
   mesh.prism(rect(x,y,.40,.40,θ),.68,2.77,'red','red')
   mesh.prism(rect(x,y,.63,.63,θ),2.77,3.32,'ivory','snow')
   mesh.prism(rect(x,y,.45,.45,θ),2.81,3.27,'glass','glass')
   roof=rect(x,y,.87,.87,θ);mesh.cone(roof,3.33,3.78,'roof')
  chimney(mesh,18.5,-38.5,4.9,θ);chimney(mesh,-6,-37,5.1,θ)
  return 26.75,'photo_informed_square_and_round_spires'
 if lab=='Santa Claus Holiday Village Reception':
  a,c=max(zip(p,p[1:]+p[:1]),key=lambda e:(midpoint(e)[0] if math.dist(*e)>8 else -1e9))
  L=math.dist(a,c);T=((c[0]-a[0])/L,(c[1]-a[1])/L);N=(T[1],-T[0]);fx,fy=midpoint([a,c])
  depth=8.4;inward=lambda q:(q[0]-N[0]*depth,q[1]-N[1]*depth)
  main=[a,c,inward(c),inward(a)]
  main_cut=[(a[0]+N[0]*1.5,a[1]+N[1]*1.5),(c[0]+N[0]*1.5,c[1]+N[1]*1.5),inward(c),inward(a)]
  rear=rect(-132.5,-51.5,5.1,5.1,math.radians(24))
  for aa,cc in zip(p,p[1:]+p[:1]):
   if aa!=a or cc!=c:mesh.quad((*aa,0),(*cc,0),(*cc,.65),(*aa,.65),'stone')
  roof_exact(mesh,p,3.9,2.65,'redlog',base=.65,hipped=True,cutouts=(main_cut,rear),overhang=.48)
  facade(mesh,p,.65,3.9,'redlog',True,'ivory',3.4,True,seed,exclude=(main,rear),arched=True)
  for i,(ring,e,h,peak,stone_top) in enumerate([(main,9.2,12.2,23.7,2.9),(rear,8.4,10.1,17.7,3.9)]):
   if i==0:mesh.prism(ring,0,stone_top,'stone')
   mesh.prism(ring,stone_top,e,'redlog')
   for aa,cc in zip(ring,ring[1:]+ring[:1]):
    side=math.dist(aa,cc);tang=((cc[0]-aa[0])/side,(cc[1]-aa[1])/side);norm=(tang[1],-tang[0]);wx,wy=midpoint([aa,cc])
    arch_window(mesh,wx,wy,e-1.92,min(1.85,side*.38),min(2.85,e-stone_top-.22),tang,norm,'ivory')
   tower_roof(mesh,ring,e,h,peak,.94 if i==0 else .65,'roof')
  # Porch opens out from the mapped tower facade. The axes are from this actual wall.
  ang=math.atan2(-T[1],-T[0]);porch(mesh,fx+N[0]*2.15,fy+N[1]*2.15,5.8,4.3,ang,'red','hotel_sign')
  panel(mesh,fx,fy,1.36,2.30,2.48,T,N,'ivory',.04)
  panel(mesh,fx,fy,1.36,2.10,2.28,T,N,'darkglass',.06)
  panel(mesh,fx,fy,1.36,.10,2.28,T,N,'ivory',.08)
  return 25.05,'photo_informed_aligned_hotel_spires'
 if lab in ('Christmas House','Santa Claus Gift House'):
  towers=[(rect(x,y,size,size,math.radians(39)),z,peak) for x,y,size,z,peak in [(-205,-49,8.4,7.5,20),(-231,-73,6.1,7.6,15.3)]] if lab=='Christmas House' else []
  mesh.prism(p,0,.6,'stone');roof_exact(mesh,p,4.5,2.8,wall,base=.6,cutouts=tuple(r for r,z,peak in towers),hipped=True);facade(mesh,p,.6,4.5,wall,True,'ivory',3.5,True,seed,exclude=tuple(r for r,z,peak in towers))
  if lab=='Christmas House':
   for ring,z,peak in towers:
    mesh.prism(ring,3.8,z,'redlog');facade(mesh,ring,3.8,z,'redlog',True,'ivory',3.4,False,seed)
    tower_roof(mesh,ring,z,z+2.5,peak,.85,'redspire')
   return 21.35,'illustrative_multi_spires'
  for x,y,z in [(-42,19,6.1),(11,41,6.5),(30,41,6.5)]:chimney(mesh,x,y,z,th)
  return 8.45,'estimated_gabled'
 if lab in ('Iittala Outlet Napapiiri','Marimekko'):
  mesh.prism(p,0,.60,'stone');roof_exact(mesh,p,3.6,2.95,'log',base=.60,overhang=.17)
  facade(mesh,p,.60,3.6,'log',True,'trim',3.6,True,seed)
  return 6.65,'photo_informed_log_wing'
 if detail or typ in ('cabin','bungalow','shed') or (typ=='yes' and A<900):
  # Actual footprint, winter architectural style; height values stay within available source estimates.
  foot=max(.24,min(.6,height*.13)); eave=max(foot+1.2,height-max(.6,min(2.0,l*.23,height*.36)))
  mesh.prism(p,base_m,base_m+foot,'stone')
  support=p;skip_edges=();roof_ring=None;soffit_extra=()
  if typ=='cabin' and len(p)==4 and w>=5 and l>=3.5 and A<150:
   i=min(range(4),key=lambda j:math.dist(p[j],p[(j+1)%4]))
   a,c=p[i],p[(i+1)%4];length=math.dist(a,c);tang=((c[0]-a[0])/length,(c[1]-a[1])/length);norm=(tang[1],-tang[0]);dep=min(1.45,w*.19)
   skip_edges=(i,);support=p[:];support[i]=(a[0]-norm[0]*dep,a[1]-norm[1]*dep);support[(i+1)%4]=(c[0]-norm[0]*dep,c[1]-norm[1]*dep)
   # Painted white structural posts and a front beam beneath the continuous main gable.
   for frac in (.06,.94):
    x=a[0]+(c[0]-a[0])*frac-norm[0]*.09;y=a[1]+(c[1]-a[1])*frac-norm[1]*.09
    mesh.prism(rect(x,y,.18,.18,th),base_m+foot-.03,eave+.12,'white','white')
   beam(mesh,(*a,eave-.1),(*c,eave-.1),.15,.20,'white')
   x,y=midpoint([support[i],support[(i+1)%4]])
   panel(mesh,x,y,base_m+foot+.94,.95,1.88,tang,norm,'white',.045)
   panel(mesh,x,y,base_m+foot+.94,.76,1.73,tang,norm,'red',.06)
   mesh.poly(p,base_m+foot-.005,'lightwood')
  if typ=='cabin' and len(p)==8:
   # Most mapped cottages have a rectangular entry recess. Its concave corners
   # determine an open gabled porch, not a random attached box.
   concave=[i for i in range(8) if b.cross(p[i-1],p[i],p[(i+1)%8])<0]
   for i in concave:
    j=(i+1)%8
    if j not in concave:continue
    a,c=p[i],p[j];L=math.dist(a,c)
    if not 1.6<L<5:continue
    T=((c[0]-a[0])/L,(c[1]-a[1])/L);N=(T[1],-T[0]);dep=min(math.dist(p[i-1],a),math.dist(c,p[(j+1)%8]),2.6)
    if dep<.65:continue
    fx,fy=midpoint([a,c]);front=(fx+N[0]*dep,fy+N[1]*dep);basez=base_m+foot;ez=eave-.10;ridge=ez+.71
    def pt(x,y,z):return (fx+T[0]*x+N[0]*y,fy+T[1]*x+N[1]*y,z)
    for x in (-L*.41,L*.41):
     px,py,_=pt(x,dep-.14,0);mesh.prism(rect(px,py,.15,.15,th),basez,ez,'white','white')
    beam(mesh,pt(-L/2,dep-.14,ez-.08),pt(L/2,dep-.14,ez-.08),.14,.17,'white')
    for side in (-1,1):
     A=pt(side*(L/2+.10),-.13,ez);C=pt(side*(L/2+.10),dep+.18,ez);D=pt(0,dep+.18,ridge);E=pt(0,-.13,ridge)
     mesh.quad(A,C,D,E,'snow');beam(mesh,C,D,.12,.12,'white')
     mesh.quad((A[0],A[1],A[2]-.08),(E[0],E[1],E[2]-.08),(D[0],D[1],D[2]-.08),(C[0],C[1],C[2]-.08),'lightwood')
    mesh.quad(pt(-L/2,0,basez),pt(L/2,0,basez),pt(L/2,dep,basez),pt(-L/2,dep,basez),'lightwood')
    panel(mesh,fx,fy,basez+.96,.99,1.92,T,N,'white',.04)
    panel(mesh,fx,fy,basez+.96,.79,1.75,T,N,'red',.06)
    skip_edges=(i,)
    roof_ring=[v for j1,v in enumerate(p) if j1 not in (i,j)]
    soffit_extra=([p[i-1],p[(j+1)%8],c,a],)
  roof_exact(mesh,p,eave,max(.35,height-eave),wall,base=base_m+foot,wall_ring=support,roof_ring=roof_ring,soffit_extra=soffit_extra)
  if typ!='shed':facade(mesh,support,base_m+foot,eave,wall,detail,'white' if wall=='redlog' else 'trim',3.3,(typ in ('cabin','bungalow') or detail) and support is p,seed,skip_edges=skip_edges)
  if detail and A>90:chimney(mesh,cx,cy,height-.25,th)
  return height+.14,'estimated_gabled'
 # Large modern buildings remain recognisable via actual footprints, clean snow and facade glazing.
 h=max(base_m+.4,height);mesh.prism(p,base_m,min(h,base_m+.40),'stone');mesh.prism(p,base_m+.40,h,wall,'snow')
 facade(mesh,p,base_m+.4,h,wall,False,'ivory',4.6,False,seed)
 return h,'estimated_flat'
def pine(mesh,x,y,h,seed):
 rng=random.Random(seed);h=max(2.5,h);r=h*rng.uniform(.17,.24)
 cylinder(mesh,x,y,max(.08,h*.024),0,h*.31,'bark',6)
 for i in range(3):
  z=h*(.18+i*.23);top=min(h,z+h*.42);rad=r*(1-i*.23)
  # Tiered eight-point evergreen boughs, irregular edges, snow draped over upper part.
  pts=[(x+rad*(1 if j%2==0 else .70)*math.cos(j*math.pi/6),y+rad*(1 if j%2==0 else .70)*math.sin(j*math.pi/6)) for j in range(12)]
  mesh.cone(pts,z,top,'pine' if i%2==0 else 'pine2')
  pts2=[(x+(a-x)*.78,y+(c-y)*.78) for a,c in pts]
  mesh.cone(pts2,z+(top-z)*.23+.04,top+.055,'tree_snow')

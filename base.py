#!/usr/bin/env python3
"""Rebuild OSM-derived GeoJSON, GLB and OGC 3D Tiles; Python standard library only."""
import argparse, collections, json, math, pathlib, struct, urllib.request, xml.etree.ElementTree as ET
from array import array
P=pathlib.Path(__file__).resolve().parent
LAT,LON=66.5436416667,25.8476222222
S,W,N,E=66.538,25.835,66.548,25.86
ATTR="© OpenStreetMap contributors; ODbL 1.0 — https://www.openstreetmap.org/copyright"
URL=f"https://api.openstreetmap.org/api/0.6/map?bbox={W},{S},{E},{N}"
A=6378137.0; E2=6.69437999014e-3
lat0,lon0=map(math.radians,(LAT,LON))
rn=A/math.sqrt(1-E2*math.sin(lat0)**2)
rm=A*(1-E2)/(1-E2*math.sin(lat0)**2)**1.5
def xy(lon,lat): return ((lon-LON)*math.pi/180*rn*math.cos(lat0),(lat-LAT)*math.pi/180*rm)
def ll(x,y): return (LON+x/(rn*math.cos(lat0))*180/math.pi,LAT+y/rm*180/math.pi)
def area(p): return sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(p,p[1:]+p[:1]))/2
def cross(a,b,c): return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
def clean(p):
    res=[]
    for x in p:
        if not res or math.dist(x,res[-1])>1e-5:res.append(x)
    if len(res)>1 and math.dist(res[0],res[-1])<1e-5:res.pop()
    change=True
    while change and len(res)>3:
        change=False
        for i in range(len(res)):
            if abs(cross(res[i-1],res[i],res[(i+1)%len(res)]))<1e-7:
                res.pop(i);change=True;break
    return res if area(res)>0 else res[::-1]
def triangulate(poly):
    ids=list(range(len(poly))); tris=[]
    while len(ids)>3:
        found=False
        for k,b in enumerate(ids):
            a,c=ids[k-1],ids[(k+1)%len(ids)]
            x,y,z=poly[a],poly[b],poly[c]
            if cross(x,y,z)<=1e-9: continue
            if any(min(cross(x,y,poly[j]),cross(y,z,poly[j]),cross(z,x,poly[j]))>=-1e-9 for j in ids if j not in (a,b,c)):continue
            tris.append((a,b,c));ids.pop(k);found=True;break
        if not found: raise ValueError("non-simple footprint or triangulation failure")
    if len(ids)==3:tris.append(tuple(ids))
    return tris
def num(s):
    try: return float(s.strip().replace(' m','').replace(',','.'))
    except (ValueError,AttributeError):return None
def tags(e):return {v.get('k'):v.get('v') for v in e.findall('tag')}
def geo(features,path):
    path.write_text(json.dumps({"type":"FeatureCollection","name":path.stem,"attribution":ATTR,"features":features},ensure_ascii=False,separators=(',',':')),encoding='utf-8')
def feature(g,p,i):return {"type":"Feature","id":i,"geometry":g,"properties":p}
def tint(c):return tuple(int(c[i:i+2],16)/255 for i in (0,2,4))
COLORS={
 'wood':('B98056','7C4642'),'commercial':('C4AE91','744A4A'),'hotel':('9D765D','5C6A70'),
 'shed':('A78469','817B71'),'santa':('A95049','493B3C'),'roof':('9B8F80','67757A'),
 'white':('F4F6F8','F4F6F8'),'road':('697781','697781'),'path':('B9B2A6','B9B2A6'),
 'trunk':('53616F','53616F'),'pine':('3C675B','3C675B'),'bark':('87604B','87604B'),
 'polar':('E4B75B','E4B75B')
}
class Mesh:
    def __init__(self):self.parts=collections.defaultdict(list); self.preview=[]
    def tri(self,a,b,c,mat):
        u=[b[i]-a[i] for i in range(3)];v=[c[i]-a[i] for i in range(3)]
        n=(u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]);norm=math.sqrt(sum(x*x for x in n))
        if norm<1e-9:return
        n=tuple(x/norm for x in n)
        # Local east,north,up -> glTF right-handed X east, Y up, Z south.
        def convert(p):return (p[0],p[2],-p[1])
        for pt in (a,b,c):self.parts[mat].extend((*convert(pt),*convert(n)))
        self.preview.append((a,b,c,mat,n))
    def quad(self,a,b,c,d,mat):self.tri(a,b,c,mat);self.tri(a,c,d,mat)
    def poly(self,p,z,mat):
        for i,j,k in triangulate(p):self.tri((*p[i],z),(*p[j],z),(*p[k],z),mat)
    def prism(self,p,base,top,wall,roof):
        for a,b in zip(p,p[1:]+p[:1]):self.quad((*a,base),(*b,base),(*b,top),(*a,top),wall)
        self.poly(p,top,roof)
        # Closed bottom, winding down.
        for i,j,k in triangulate(p):self.tri((*p[k],base),(*p[j],base),(*p[i],base),wall)
    def cone(self,p,base,top,mat):
        cx=sum(x for x,y in p)/len(p);cy=sum(y for x,y in p)/len(p)
        for a,b in zip(p,p[1:]+p[:1]):self.tri((*a,base),(*b,base),(cx,cy,top),mat)
    def gable(self,p,base,eave,ridge,wall,roof):
        # Four corners in CCW order; choose longer opposing edges as eaves.
        if math.dist(p[0],p[1])+math.dist(p[2],p[3]) < math.dist(p[1],p[2])+math.dist(p[3],p[0]):p=p[1:]+p[:1]
        a,b,c,d=p
        m1=((a[0]+d[0])/2,(a[1]+d[1])/2,ridge);m2=((b[0]+c[0])/2,(b[1]+c[1])/2,ridge)
        self.prism(p,base,eave,wall,wall)
        self.quad((*a,eave),(*b,eave),m2,m1,roof);self.quad((*c,eave),(*d,eave),m1,m2,roof)
        self.tri((*b,eave),(*c,eave),m2,wall);self.tri((*d,eave),(*a,eave),m1,wall)
    def strip(self,a,b,w,z,mat):
        dx,dy=b[0]-a[0],b[1]-a[1];l=math.hypot(dx,dy)
        if l<0.1:return
        x,y=-dy/l*w/2,dx/l*w/2
        p=[(a[0]-x,a[1]-y),(b[0]-x,b[1]-y),(b[0]+x,b[1]+y),(a[0]+x,a[1]+y)]
        self.quad(*[(*q,z) for q in p],mat)
    def glb(self,path):
        data=bytearray();views=[];access=[];prims=[];materials=[]
        for mat,values in sorted(self.parts.items()):
            name,role=mat.split(':');color=tint(COLORS[name][int(role)])
            # input palette is sRGB; glTF requires linear RGB.
            rgb=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in color]
            materials.append({"name":mat,"doubleSided":True,"pbrMetallicRoughness":{"baseColorFactor":[*rgb,1],"metallicFactor":0,"roughnessFactor":.93}})
            b=array('f',values).tobytes();off=len(data);data.extend(b); vi=len(views); views.append({"buffer":0,"byteOffset":off,"byteLength":len(b),"byteStride":24,"target":34962})
            n=len(values)//6
            pi=len(access); coords=[values[i::6] for i in range(3)]
            access.append({"bufferView":vi,"byteOffset":0,"componentType":5126,"count":n,"type":"VEC3","min":[min(c) for c in coords],"max":[max(c) for c in coords]})
            access.append({"bufferView":vi,"byteOffset":12,"componentType":5126,"count":n,"type":"VEC3"})
            prims.append({"attributes":{"POSITION":pi,"NORMAL":pi+1},"material":len(materials)-1,"mode":4})
        d={"asset":{"version":"2.0","generator":"Santa Claus Village GIS generator","copyright":ATTR},"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"mesh":0,"name":"Santa Claus Village"}],"meshes":[{"primitives":prims}],"buffers":[{"byteLength":len(data)}],"bufferViews":views,"accessors":access,"materials":materials}
        j=json.dumps(d,separators=(',',':')).encode();j+=b' '*((-len(j))%4);data+=b'\0'*((-len(data))%4)
        path.write_bytes(struct.pack('<4sII',b'glTF',2,12+8+len(j)+8+len(data))+struct.pack('<I4s',len(j),b'JSON')+j+struct.pack('<I4s',len(data),b'BIN\0')+data)
def mat_name(t):
    typ=t.get('building')
    name=t.get('name:en',t.get('name',''))
    if name=='Santa Claus Office' or name=="Santa Claus' Main Post Office" or name=='Santa Claus Gift House':return 'santa'
    return {'cabin':'wood','bungalow':'wood','shed':'shed','hotel':'hotel','roof':'roof','retail':'commercial','commercial':'commercial','industrial':'commercial'}.get(typ,'wood')
def clip(a,b,box):
    x,y=a;dx,dy=b[0]-x,b[1]-y;l,h=0.,1.
    for p,q in [(-dx,x-box[0]),(dx,box[2]-x),(-dy,y-box[1]),(dy,box[3]-y)]:
        if abs(p)<1e-12:
            if q<0:return None
        elif p<0:l=max(l,q/p)
        else:h=min(h,q/p)
        if l>h:return None
    return ((x+dx*l,y+dy*l),(x+dx*h,y+dy*h))
def circle(cx,cy,r,n=8):return [(cx+r*math.cos(i*2*math.pi/n),cy+r*math.sin(i*2*math.pi/n)) for i in range(n)]
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--refresh',action='store_true',help='Download current data from OSM API');parser.add_argument('--ellipsoid-height',type=float,default=190.0,help='Approximate flat WGS84 ellipsoid altitude for optional 3D Tiles');args=parser.parse_args()
    src=P/'source.osm'
    if args.refresh:
        req=urllib.request.Request(URL,headers={'User-Agent':'SantaClausVillageGIS/1.0'})
        root=ET.fromstring(urllib.request.urlopen(req,timeout=60).read())
        # Do not keep editor account IDs, usernames or change metadata.
        for el in root.iter():
            for key in ['user','uid','changeset','version','timestamp','visible']:el.attrib.pop(key,None)
        ET.ElementTree(root).write(src,encoding='utf-8',xml_declaration=True)
    root=ET.parse(src).getroot();nodes={n.get('id'):(float(n.get('lon')),float(n.get('lat'))) for n in root.findall('node')}
    bld=[];roads=[];pois=[];trees=[];mesh=Mesh();skipped=[];counts=collections.Counter()
    (xmin,ymin),(xmax,ymax)=xy(W,S),xy(E,N);box=(xmin,ymin,xmax,ymax)
    for way in root.findall('way'):
        t=tags(way);wid=way.get('id');refs=[n.get('ref') for n in way.findall('nd')]
        if not refs or any(n not in nodes for n in refs):continue
        coords=[nodes[n] for n in refs];p=[xy(*z) for z in coords]
        if 'building' in t and refs[0]==refs[-1]:
            poly=clean(p)
            if len(poly)<3 or area(poly)<.1:skipped.append(wid);continue
            cx=sum(x for x,y in poly)/len(poly);cy=sum(y for x,y in poly)/len(poly)
            if not (xmin<=cx<=xmax and ymin<=cy<=ymax):continue
            try:triangulate(poly)
            except ValueError:skipped.append(wid);continue
            typ=t['building'];h=num(t.get('height'));lv=num(t.get('building:levels'))
            default={'cabin':4.7,'bungalow':3.8,'shed':3.0,'roof':3.0,'hotel':10.0,'commercial':6.5,'retail':6.5,'industrial':7.0,'office':7.5,'service':3.5}.get(typ,5.5)
            hsource='osm_height' if h and h>0 else ('estimated_from_levels' if lv and lv>0 else 'estimated_by_type')
            height=h if hsource=='osm_height' else (lv*3.2+1.2 if hsource=='estimated_from_levels' else default)
            name=t.get('name:en',t.get('name',t.get('addr:housename','')))
            if name=='Santa Claus Office' and hsource!='osm_height':height=7.5;hsource='estimated_landmark'
            if t.get('man_made')=='tower' and hsource!='osm_height':height=13;hsource='estimated_landmark'
            if name=="Santa Claus' Main Post Office" and hsource!='osm_height':height=7.0;hsource='estimated_landmark'
            roof=t.get('roof:shape','')
            if not roof:
                roof='gable' if len(poly)==4 and typ in ('cabin','bungalow','shed') and height>=3.5 else 'flat'
            roof='gable' if roof=='gabled' else roof
            if roof=='gable' and len(poly)!=4:roof='flat'
            if roof not in ('gable','pyramidal','flat'):roof='flat'
            base=num(t.get('min_height')) or 0.; base=max(0,min(base,height-.5))
            wall=mat_name(t)+':0';roofmat=mat_name(t)+':1'
            # Winter roof colours are a visualization choice, not measured materials.
            if name=='Santa Claus Office':
                # Two conical roof forms derived from the recognizable footprint and exterior photographs.
                # The roof geometry and its elevation are illustrative, not a survey of the building.
                mesh.prism(poly,base,height,wall,roofmat)
                mesh.cone(circle(40.4,-25.0,9.0,16),height,16.0,'santa:1')
                mesh.cone(circle(-7.2,-28.8,4.3,12),height,12.7,'santa:1')
            elif roof=='gable':
                eave=height-max(.5,min(1.7,height*.30));mesh.gable(poly,base,max(base+.1,eave),height,wall,roofmat)
            elif roof=='pyramidal':
                eave=max(base+.1,height-min(1.4,height*.3));mesh.prism(poly,base,eave,wall,wall);mesh.cone(poly,eave,height,roofmat)
            else:mesh.prism(poly,base,height,wall,roofmat)
            ring=[list(ll(*z)) for z in poly];ring.append(ring[0])
            prop={'osm_id':wid,'osm_url':f'https://www.openstreetmap.org/way/{wid}','name':name or ('Cabin / коттедж' if typ=='cabin' else 'Building / здание'),'building':typ,'height_m':round(height,2),'base_m':round(base,2),'height_source':hsource,'levels':lv,'roof_shape':roof,'roof_source':'osm_tag' if t.get('roof:shape') else 'visual_estimate','color':'#'+COLORS[mat_name(t)][0],'source':'OpenStreetMap contributors (ODbL 1.0)'}
            if name=='Santa Claus Office':
                prop['roof_shape']='illustrative_conical_towers';prop['roof_source']='visual_estimate';prop['max_height_m']=16.0
            if name:prop['name_fi']=t.get('name','')
            bld.append(feature({'type':'Polygon','coordinates':[ring]},prop,'way/'+wid));counts[hsource]+=1
            if name:pois.append(feature({'type':'Point','coordinates':list(ll(cx,cy))},{'name':name,'osm_id':wid,'category':'named_building','osm_url':prop['osm_url']},'way/'+wid))
        elif t.get('highway') and len(p)>1:
            typ=t['highway']
            if typ in ('steps','proposed','construction'):continue
            width={'trunk':9,'unclassified':5.2,'residential':5,'service':3.5,'living_street':4,'cycleway':2.0,'footway':1.7,'path':1.4,'pedestrian':3,'track':2.7,'raceway':3}.get(typ,2.2)
            mat='trunk:0' if typ=='trunk' else ('path:0' if typ in ('footway','path','pedestrian','cycleway','track') else 'road:0')
            parts=[]
            for a,b in zip(p,p[1:]):
                seg=clip(a,b,box)
                if not seg:continue
                a,b=seg
                if math.dist(a,b)<.1:continue
                mesh.strip(a,b,width,.07 if typ=='trunk' else .04,mat)
                if parts and math.dist(parts[-1][-1],a)<0.001:parts[-1].append(b)
                else:parts.append([a,b])
            if not parts:continue
            geom={'type':'MultiLineString','coordinates':[[ll(*z) for z in part] for part in parts]}
            roads.append(feature(geom,{'osm_id':wid,'name':t.get('name',''),'highway':typ,'width_m':width},'way/'+wid))
    for n in root.findall('node'):
        t=tags(n);x,y=xy(*nodes[n.get('id')]);nid=n.get('id')
        if not(xmin<=x<=xmax and ymin<=y<=ymax):continue
        if t.get('natural')=='tree':
            h=num(t.get('height')) or 7.0
            mesh.prism(circle(x,y,.19,6),0,h*.3,'bark:0','bark:0');mesh.cone(circle(x,y,h*.22,8),h*.18,h,'pine:0')
            trees.append(feature({'type':'Point','coordinates':list(ll(x,y))},{'osm_id':nid,'height_m':h,'height_source':'osm_height' if num(t.get('height')) else 'estimated'},'node/'+nid))
    geo(bld,P/'buildings.json');geo(roads,P/'roads.json');geo(pois,P/'landmarks.json');geo(trees,P/'trees.json')
    # MapLibre style with embedded data; useful for compatible clients accepting style JSON.
    style={'version':8,'name':'Santa Claus Village — 3D buildings','center':[LON,LAT],'zoom':16.7,'pitch':55,'bearing':-25,
      'sources':{'buildings':{'type':'geojson','data':{'type':'FeatureCollection','features':bld},'attribution':ATTR},'roads':{'type':'geojson','data':{'type':'FeatureCollection','features':roads},'attribution':ATTR},'trees':{'type':'geojson','data':{'type':'FeatureCollection','features':trees},'attribution':ATTR}},
      'layers':[{'id':'background','type':'background','paint':{'background-color':'#e7edf0'}},
         {'id':'roads','type':'line','source':'roads','paint':{'line-color':'#87929a','line-width':['interpolate',['linear'],['zoom'],12,0.6,18,4]}},
         {'id':'trees','type':'circle','source':'trees','paint':{'circle-color':'#3c675b','circle-radius':['interpolate',['linear'],['zoom'],13,1,18,4]}},
         {'id':'buildings-3d','type':'fill-extrusion','source':'buildings','paint':{'fill-extrusion-color':['get','color'],'fill-extrusion-height':['get','height_m'],'fill-extrusion-base':['get','base_m'],'fill-extrusion-opacity':1}}]}
    (P/'style.json').write_text(json.dumps(style,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    geo([feature({'type':'Point','coordinates':[LON,LAT]},{'name':'Santa Claus Village — model origin','scale':1,'rotation_deg':0,'reference_lat':LAT,'reference_lon':LON},'village-origin')],P/'model-anchor.json')
    mesh.glb(P/'village.glb')
    # OGC 3D Tiles 1.1: GLB content; tile axes X east,Y north,Z up; glTF recasts Y-up automatically.
    c,s=math.cos(lat0),math.sin(lat0);cl,sl=math.cos(lon0),math.sin(lon0);h=args.ellipsoid_height
    pos=((rn+h)*c*cl,(rn+h)*c*sl,(rn*(1-E2)+h)*s)
    trans=[-sl,cl,0,0,-s*cl,-s*sl,c,0,c*cl,c*sl,s,0,*pos,1]
    local_pts=[p for a,b,c,mat,n in mesh.preview for p in (a,b,c)]
    mins=[min(p[i] for p in local_pts) for i in range(3)];maxs=[max(p[i] for p in local_pts) for i in range(3)]
    center=[(a+b)/2 for a,b in zip(mins,maxs)];half=[max(.1,(b-a)/2+.2) for a,b in zip(mins,maxs)]
    tileset={'asset':{'version':'1.1','tilesetVersion':'1.0'},'geometricError':0,'root':{'boundingVolume':{'box':[*center,half[0],0,0,0,half[1],0,0,0,half[2]]},'geometricError':0,'refine':'ADD','transform':trans,'content':{'uri':'village.glb'}},'extras':{'attribution':ATTR,'origin':[LON,LAT,h],'heightNote':'Approximate flat ellipsoid altitude; no DEM. Adjust to match target terrain.'}}
    (P/'tileset.json').write_text(json.dumps(tileset,indent=2),encoding='utf-8')
    stats={'buildings':len(bld),'roads':len(roads),'landmarks':len(pois),'trees':len(trees),'height_sources':dict(counts),'skipped_building_ids':skipped,'bbox':[W,S,E,N],'anchor':[LON,LAT],'ellipsoid_height_approx_m':h,'source_url':URL,'attribution':ATTR,'triangles':len(mesh.preview),'glb_bytes':(P/'village.glb').stat().st_size}
    (P/'metadata.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(stats,indent=2,ensure_ascii=False))
    return mesh, bld, pois
if __name__=='__main__':main()

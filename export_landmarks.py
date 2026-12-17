"""Export two individual GLB models with geographical anchor points."""
import json, pathlib, detail, base
P=pathlib.Path(__file__).resolve().parent
features=json.loads((P/'buildings.json').read_text())['features'];byid={f['properties']['osm_id']:f for f in features}
groups=[('santa-office','Santa Claus Office',(-1.5,-28.1),['200198510','236881082','236881083']),('hotel-reception','Santa Claus Holiday Village Reception',(-108.3,-68.0),['638757507'])]
anchors=[]
for slug,name,(x,y),ids in groups:
 m=detail.DetailMesh()
 for id in ids:
  f=byid[id];p=f['properties'];poly=base.clean([base.xy(*q) for q in f['geometry']['coordinates'][0]])
  detail.building(m,poly,{'building':p['building']},p['name'],p['height_m'],p['base_m'],int(id))
 # glTF axes: X east, Y up, Z south. Translate to anchor origin, leaving UV coordinates unchanged.
 for mat,v in m.parts.items():
  m.parts[mat]=[(q[0]-x,q[1],q[2]+y,*q[3:]) for q in v]
 file=slug+'.glb';m.glb(P/file)
 anchors.append(base.feature({'type':'Point','coordinates':list(base.ll(x,y))},{'name':name,'model_file':file,'scale':1,'rotation_deg':0,'axis_convention':'X east, Y up, Z south','placements':'photo-informed approximate model geometry, mapped location','anchor_lat':base.ll(x,y)[1],'anchor_lon':base.ll(x,y)[0]},slug))
base.geo(anchors,P/'landmark-model-anchors.json')
print('Exported',len(anchors),'standalone GLBs')

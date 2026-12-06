"""Route bottom copper, add documented insulated links when planar routes close, verify geometry."""
import heapq
import json
import math
from pathlib import Path
from dataclasses import asdict
import numpy as np
import shapely as sh
from shapely.geometry import Point, LineString, Polygon, box
from shapely.ops import unary_union, nearest_points
from design import boards

OUT=Path(__file__).parent
GRID=.635
GAP=.60

def metal(b):
    pads=[(p['net'],Point(p['xy']).buffer(p['od']/2,quad_segs=24)) for p in b.pads]
    lines=[(r['net'],LineString(r['points']).buffer(r['width']/2,quad_segs=20)) for r in b.traces]
    return pads+lines

def pieces(items):
    shape=unary_union(items)
    return list(shape.geoms) if shape.geom_type=='MultiPolygon' else [shape]

def region(b):
    board=Polygon(b.outline).buffer(-.85)
    for m in b.mounts:
        board=board.difference(Point(m).buffer(3.4))
    return board

def groups(b,net):
    blobs=pieces([shape for n,shape in metal(b) if n==net])
    for link in b.links:
        if link['net']!=net:continue
        a,c=map(Point,link['ends'])
        ix=[i for i,g in enumerate(blobs) if g.distance(a)<.01 or g.distance(c)<.01]
        if len(ix)==2:
            g=unary_union([blobs[i] for i in ix])
            blobs=[v for i,v in enumerate(blobs) if i not in ix]+[g]
    return blobs

def mask(shape,X,Y):
    return sh.intersects_xy(shape,X,Y)

def pathfind(free,sources,targets):
    h,w=free.shape
    queue=[(0.,y,x) for y,x in sources]
    heapq.heapify(queue)
    previous={p:None for p in sources}
    costs={p:0. for p in sources}
    offsets=[(-1,0,1),(0,-1,1),(1,0,1),(0,1,1),(-1,-1,1.414),(-1,1,1.414),(1,-1,1.414),(1,1,1.414)]
    while queue:
        d,y,x=heapq.heappop(queue)
        if d>costs[(y,x)]:continue
        if targets[y,x]:
            path=[(y,x)]
            while previous[path[-1]] is not None:path.append(previous[path[-1]])
            return list(reversed(path))
        for dy,dx,step in offsets:
            yy,xx=y+dy,x+dx
            if not (0<=yy<h and 0<=xx<w and free[yy,xx]):continue
            nd=d+step
            if nd<costs.get((yy,xx),float('inf')):
                costs[(yy,xx)]=nd
                previous[(yy,xx)]=(y,x)
                heapq.heappush(queue,(nd,yy,xx))
    return []

def bridge(b,net,a,c,foreign,inside):
    # Dedicated eyelets avoid having to force a second lead into a component hole.
    def candidates(island,target):
        q=nearest_points(island,target)[0]
        xx,yy=island.bounds[:2]; xmax,ymax=island.bounds[2:]
        options=[]
        for x in np.arange(max(2,xx-7),xmax+7,.75):
            for y in np.arange(max(2,yy-7),ymax+7,.75):
                p=Point(round(x,2),round(y,2))
                if p.distance(island)>6 or p.distance(q)>30:continue
                if any(p.distance(Point(pad['xy']))<(pad['od']/2+1.65) for pad in b.pads):continue
                # Board-side component envelopes are kept free around link eyelets.
                if b.name=='RX' and (39<x<70 and 7<y<59):continue
                if any(p.distance(Point(pad['xy']))<4.4 for pad in b.pads
                       if b.parts[pad['ref']]['kind'] in ('terminal','cap','button')):continue
                point_on=nearest_points(island,p)[0]
                pad=p.buffer(1.18)
                stub=LineString([point_on,p]).buffer(.43)
                geom=pad.union(stub)
                if inside.covers(geom) and geom.distance(foreign)>.64:
                    options.append((p.distance(target)+p.distance(island)*1.5,p,point_on))
        if not options:
            available=[p for p in b.pads if p['net']==net and island.covers(Point(p['xy']))]
            pad=min(available,key=lambda p:Point(p['xy']).distance(target))
            return pad['xy'],None
        _,p,end=min(options,key=lambda t:t[0])
        return list(p.coords[0]),list(end.coords[0])
    u,ua=candidates(a,c);v,va=candidates(c,a)
    ref='W'+str(len(b.links)+1)
    for suffix,p,end in [('a',u,ua),('b',v,va)]:
        if end is not None:
            b.place(ref+suffix,net,net,p,od=2.36,drill=.85,kind='wire')
            if math.dist(p,end)>.01:b.copper(net,.86,[p,end])
    b.links.append(dict(ref=ref,net=net,ends=[u,v],side='top' if ua and va else 'bottom'))

def route(b,order=0):
    inside=region(b)
    if order>=13 and b.name=='RX':
        matrix=metal(b)
        short=[(dist,a,c) for i,a in enumerate(b.pads) for c in b.pads[i+1:]
               if a['net']==c['net'] and (dist:=math.dist(a['xy'],c['xy']))<14]
        for _,a,c in sorted(short,key=lambda v:v[0]):
            n=a['net'];p,q=Point(a['xy']),Point(c['xy'])
            if any(g.covers(p) and g.covers(q) for g in groups(b,n)):continue
            line=LineString([p,q]).buffer(.425)
            if inside.covers(line) and all(line.distance(other)>.67 for m,other in matrix if m!=n):
                b.copper(n,.85,[a['xy'],c['xy']]);matrix.append((n,line))
    y,x=np.mgrid[:int(b.size[1]/GRID)+1,:int(b.size[0]/GRID)+1]
    X,Y=x*GRID,y*GRID
    signals='PWM_B ARM B1 B2 INV PWM_IN S1_IN IR_IN BTN G25 G32 G33 VLOG VIN'.split()
    if order==0: priority=['GND','3V3','VB']+signals
    elif order==1: priority=signals+['VB','3V3','GND']
    else:
        import random
        priority=signals+['VB','3V3','GND']
        random.Random(order).shuffle(priority)
    for net in dict.fromkeys(['VS','GS','RAW','SAFE','RET','GATE']+priority+[p['net'] for p in b.pads]):
        if not any(p['net']==net for p in b.pads):continue
        islands=groups(b,net)
        if len(islands)<2:continue
        w=.85
        obs=unary_union([g for n,g in metal(b) if n!=net])
        allowed=inside.buffer(-w/2).difference(obs.buffer(GAP+w/2+.07))
        # Conservative discretization. Every final segment is checked against the continuous area.
        free=mask(allowed.buffer(-.13),X,Y)
        while len(islands)>1:
            islands.sort(key=lambda g:-g.area)
            path=[]
            for ix,first in enumerate(islands):
                fm=mask(first,X,Y)&free
                target=unary_union([g for j,g in enumerate(islands) if j!=ix])
                tm=mask(target,X,Y)&free
                path=pathfind(free,list(zip(*np.nonzero(fm))),tm)
                if path:break
            if path:
                coords=[(round(xx*GRID,4),round(yy*GRID,4)) for yy,xx in path]
                clean=[coords[0]]
                i=0
                while i<len(coords)-1:
                    j=len(coords)-1
                    while j>i+1 and not allowed.covers(LineString([coords[i],coords[j]])):j-=1
                    if not allowed.covers(LineString([coords[i],coords[j]])):
                        raise RuntimeError(f'{net}: grid segment leaves clearance')
                    clean.append(coords[j]); i=j
                b.copper(net,w,clean)
            else:
                pairs=[(a.distance(c),a,c) for i,a in enumerate(islands) for c in islands[i+1:]]
                _,a,c=min(pairs,key=lambda t:t[0])
                bridge(b,net,a,c,obs,inside)
            after=groups(b,net)
            if len(after)>=len(islands):raise RuntimeError(f'{net}: component count did not decrease')
            islands=after
    return b

def verify(b):
    items=metal(b)
    nets={n:unary_union([g for nn,g in items if nn==n]) for n,_ in items}
    pairs=[(a.distance(c),n,m) for i,(n,a) in enumerate(nets.items()) for m,c in list(nets.items())[i+1:]]
    minimum=min(pairs)
    assert minimum[0]>=GAP-1e-5,(b.name,minimum)
    assert all(len(groups(b,n))==1 for n in nets),b.name
    assert all(region(b).buffer(.001).covers(g) for _,g in items),'edge or mount'
    # Check finished drilled copper, before and after installing the insulated links.
    holes=unary_union([Point(p['xy']).buffer(p['drill']/2) for p in b.pads])
    bare=0
    for n,g in nets.items():
        polys=pieces([g.difference(holes)])
        bare+=len(polys)
        assert len(polys)==1+sum(link['net']==n for link in b.links),(n,'drilled open')
    return dict(pads=len(b.pads),bottom_paths=len(b.traces),wire_links=len(b.links),
                min_clear_mm=round(minimum[0],4),closest_nets=minimum[1:],logical_nets=len(nets),
                bare_groups=bare,shorts=0,opens_after_links=0)

def dress(b):
    """Guide insulated wires along the board and around the radio and accessible connectors."""
    y,x=np.mgrid[:int(b.size[1]/GRID)+1,:int(b.size[0]/GRID)+1]
    X,Y=x*GRID,y*GRID
    inside=region(b).buffer(-.35)
    top=inside
    if b.name=='RX':
        top=top.difference(box(39.4,0,69.8,59.4))
    for part in b.parts.values():
        if part['kind'] not in ('terminal','cap','button','bts','socket','pin'):continue
        pts=[b.pads[i]['xy'] for i in part['pads']]
        xs,ys=zip(*pts)
        space={'terminal':4.4,'cap':3.0,'button':2.7,'bts':1.6,'socket':1.5,'pin':1.5}[part['kind']]
        top=top.difference(box(min(xs)-space,min(ys)-space,max(xs)+space,max(ys)+space))
    for link in b.links:
        a,c=link['ends']
        for side,area in [('top',top),('bottom',inside)]:
            if side=='top' and link['side']=='bottom':continue
            if not all(area.covers(Point(p)) for p in (a,c)):continue
            if area.covers(LineString([a,c])):
                path=[a,c]
            else:
                free=mask(area.buffer(-.12),X,Y)
                def near(p):
                    rows,cols=np.nonzero(free & (((X-p[0])**2+(Y-p[1])**2)<3))
                    return min(zip(rows,cols),key=lambda z:(X[z]-p[0])**2+(Y[z]-p[1])**2,default=None)
                start,end=near(a),near(c)
                if start is None or end is None:continue
                targets=np.zeros_like(free);targets[end]=True
                points=pathfind(free,[start],targets)
                if not points:continue
                coords=[a]+[(xx*GRID,yy*GRID) for yy,xx in points]+[c]; path=[a];i=0
                while i<len(coords)-1:
                    j=len(coords)-1
                    while j>i+1 and not area.covers(LineString([coords[i],coords[j]])):j-=1
                    path.append(coords[j]);i=j
                if not area.buffer(.001).covers(LineString(path)):continue
            link.update(side=side,path=path)
            break
        else:raise RuntimeError(f"No insulated path for {link['ref']}")

if __name__=='__main__':
    import argparse
    cli=argparse.ArgumentParser()
    cli.add_argument('--order',type=int,default=16)
    cli.add_argument('--output',type=Path,default=OUT/'board.json')
    args=cli.parse_args()
    data=[]
    for board in boards():
        route(board,args.order)
        dress(board)
        result=verify(board)
        print(board.name,result,flush=True)
        data.append(dict(**asdict(board),order=args.order,verification=result))
    args.output.write_text(json.dumps(data,indent=1),encoding='utf8')

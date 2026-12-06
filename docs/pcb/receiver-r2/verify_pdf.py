"""Independent flood fill of toner rendered from the PDF. Runs with pypdfium2, numpy, scipy."""
from hashlib import sha256
from pathlib import Path
import json
import math
import numpy as np
import pypdfium2 as pdfium
from scipy.ndimage import label

ROOT=Path(__file__).parent
PDF=ROOT/'01_Dong_ui_A4.pdf'
data=json.loads((ROOT/'board.json').read_text(encoding='utf8'))
doc=pdfium.PdfDocument(str(PDF))
page=doc[0]
assert len(doc)==1 and all(abs(a-b)<.01 for a,b in zip(page.get_size(),(210*72/25.4,297*72/25.4)))
ppm=20
im=np.array(page.render(scale=ppm*25.4/72,grayscale=True).to_pil())
report={}
for b,origin in zip(data,[(35,80),(39,154.2)]):
    x0,y0=origin
    crop=im[round(y0*ppm):round((y0+b['size'][1])*ppm),round(x0*ppm):round((x0+b['size'][0])*ppm)]
    labels,n=label(crop<128,structure=np.ones((3,3),int))
    assert n==b['verification']['bare_groups'],(b['name'],'extra/open copper',n)
    def at(p):
        x,y=p
        groups={int(labels[round((y+.55*math.sin(t))*ppm),round((x+.55*math.cos(t))*ppm)]) for t in (0,1.57,3.14,4.71)}
        assert len(groups)==1 and 0 not in groups,(b['name'],p,groups)
        return groups.pop()
    padgroups={}; parent={i:i for i in range(1,n+1)}
    def find(i):
        while i!=parent[i]:i=parent[i]
        return i
    for p in b['pads']:
        v=at(p['xy']);padgroups.setdefault(v,set()).add(p['net'])
    assert len(padgroups)==n and all(len(group)==1 for group in padgroups.values())
    for w in b['links']:
        a,c=map(at,w['ends']);parent[find(a)]=find(c)
    ends={}
    for p in b['pads']:ends.setdefault(p['net'],set()).add(find(at(p['xy'])))
    assert all(len(v)==1 for v in ends.values())
    assert len({next(iter(v)) for v in ends.values()})==len(ends)==b['verification']['logical_nets']
    def pin(ref,n):return b['pads'][b['parts'][ref]['pads'][n-1]]['net']
    if b['name']=='RX':
        for ref,pin_no,other in [('J1',19,'VIN'),('J1',1,'3V3'),('J2',19,'CLK'),('J2',1,'GND'),
                            ('J2',9,'G18'),('J2',8,'G19'),('J2',3,'G22'),('J2',2,'G23')]:
            assert pin(ref,pin_no)==other
        for i in range(1,20):
            assert pin('J1',i)==pin('J3',i) and pin('J2',i)==pin('J4',i)
        assert [pin('BTS',i) for i in range(1,9)]==['PWM_B','GND','ARM','ARM','NC_R','NC_L','VB','GND']
        assert [pin('SEL',i) for i in (1,2,3)]==['3V3','VB','VLOG']
        assert [pin('R8',i) for i in (1,2)]==['PWM_B','GND']
        assert [pin('RUN',i) for i in (1,2)]==['VLOG','VIN']
        assert all(pin(s,2)=='VS' and pin(s,3)=='GS' for s in ('S1','S2'))
        assert [(pin(f'IR{i}',1),pin(f'IR{i}',2),pin(f'IR{i}',3)) for i in (1,2,3)]==[('3V3','GND',n) for n in ('IR_IN','G32','G33')]
        assert abs(math.dist(b['pads'][b['parts']['J1']['pads'][0]]['xy'],b['pads'][b['parts']['J2']['pads'][0]]['xy'])-25.4)<1e-8
    else:
        assert [pin('QP',i) for i in (1,2,3)]==['GATE','RAW','SAFE']
        assert [pin('DZ',i) for i in (1,2)]==['GATE','SAFE']
    report[b['name']]=dict(**b['verification'],rendered_bare_groups=n,rendered_nets_with_links=len(ends))
report['toner_sha256']=sha256(PDF.read_bytes()).hexdigest()
report['printed_scale_and_physical_tests']='NOT_RUN'
print(json.dumps(report,ensure_ascii=False,indent=2))
(ROOT/'verification.json').write_text(json.dumps(report,indent=2),encoding='utf8')

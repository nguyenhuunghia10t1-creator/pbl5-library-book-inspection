"""Build model input from the actual V2 artwork and KiCad through-hole packages."""
import argparse
import base64
import concurrent.futures
import hashlib
import io
import json
import re
import struct
from pathlib import Path

import pdfplumber
import pypdfium2
import requests
from PIL import Image, ImageDraw

KICAD = "https://raw.githubusercontent.com/KiCad/kicad-packages3D/master/"
CAD = {
    "res": "Resistor_THT.3dshapes/R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
    "diode": "Diode_THT.3dshapes/D_DO-201AD_P12.70mm_Horizontal",
    "bigcap": "Capacitor_THT.3dshapes/CP_Radial_D12.5mm_P5.00mm",
    "cap": "Capacitor_THT.3dshapes/CP_Radial_D10.0mm_P5.00mm",
    "disc": "Capacitor_THT.3dshapes/C_Disc_D5.0mm_W2.5mm_P5.00mm",
    "socket": "Connector_PinSocket_2.54mm.3dshapes/PinSocket_1x19_P2.54mm_Vertical",
    "fuse": "Fuse.3dshapes/Fuseholder_Cylinder-5x20mm_Stelvio-Kontek_PTF78_Horizontal_Open",
    "radio": "RF_Module.3dshapes/ESP32-WROOM-32",
}
for rows, pins in ((1, 2), (1, 3), (1, 4), (1, 19), (2, 4)):
    CAD[f"h{rows}x{pins}"] = f"Connector_PinHeader_2.54mm.3dshapes/PinHeader_{rows}x{pins:02}_P2.54mm_Vertical"

def packed(values, kind):
    return base64.b64encode(struct.pack(f"<{len(values)}{kind}", *values)).decode()

def cad_mesh(item):
    key, model = item
    path = args.cache / (key + ".wrl")
    if not path.exists():
        r = requests.get(KICAD + model + ".wrl", timeout=40)
        r.raise_for_status()
        path.write_bytes(r.content)
    raw = path.read_text(encoding="utf8", errors="replace")
    mats = {}
    for m in re.finditer(r"material\s+DEF\s+(\S+)\s+Material\s*\{([^}]+)", raw):
        color = re.search(r"diffuseColor\s+([\d.eE+ -]+)", m[2])
        if color:
            mats[m[1]] = list(map(float, color[1].split()[:3]))
    meshes = []
    for chunk in re.split(r"\bShape\s*\{", raw):
        if "IndexedFaceSet" not in chunk:
            continue
        def field(name):
            return re.search(r"\b" + name + r"\s*\[([^\]]+)\]", chunk, re.S)[1]
        positions = [float(v)*2.54 for v in re.findall(r"[-+]?[\d.]+(?:[eE][-+]?\d+)?", field("point"))]
        indices = []
        poly = []
        for ix in map(int, re.findall(r"-?\d+", field("coordIndex"))):
            if ix == -1:
                for j in range(1, len(poly)-1):
                    indices.extend((poly[0], poly[j], poly[j+1]))
                poly = []
            else:
                poly.append(ix)
        use = re.search(r"material\s+USE\s+([^\s}]+)", chunk)
        if use is None:
            raise ValueError("Missing CAD material in " + key)
        name = use[1]
        meshes.append([name, mats[name], packed(positions, "f"), packed(indices, "I")])
    assert meshes and "Transform {" not in raw, key
    return key, meshes

def extract(source):
    scale = 72/25.4
    with pdfplumber.open(source) as doc:
        p = doc.pages[2]
        outline = p.rects[0]
        x0,y0 = outline["x0"]/scale, outline["top"]/scale
        def holes_on(page, color, dy):
            return [[round((c["x0"]+c["x1"])/2/scale-x0, 2),
                     round((c["top"]+c["bottom"])/2/scale-dy, 2),
                     round((c["x1"]-c["x0"])/scale, 2)] for c in page.curves
                    if c["fill"] and c["non_stroking_color"] == color]
        pads = holes_on(p, (1.,1.,1.), y0)
        mounts = [[round((c["x0"]+c["x1"])/2/scale-x0,2),
                   round((c["top"]+c["bottom"])/2/scale-y0,2),3.2]
                  for c in p.curves if not c["fill"] and abs((c["x1"]-c["x0"])/scale-3.2)<.01]
        assert len(pads)==154 and len(mounts)==4
        assert abs((outline["x1"]-outline["x0"])/scale-142)<.01
        assert abs((outline["bottom"]-outline["top"])/scale-88)<.01
        assert pads[0][:2]==[48.3,72.] and pads[38][:2]==[73.7,72.]
    pdf = pypdfium2.PdfDocument(str(source))
    p = pdf[0]
    ppm = 18
    art = p.render(scale=ppm/scale, crop=(x0*scale,p.get_height()-(y0+88)*scale,
                    p.get_width()-(x0+142)*scale,y0*scale)).to_pil().convert("L")
    art = art.resize((142*ppm,88*ppm))
    draw = ImageDraw.Draw(art)
    # Cut lines and centering crosses in the white M3 keepouts are plotting aids.
    draw.rectangle((0,0,art.width-1,art.height-1),outline=255,width=round(.23*ppm))
    for x,y,_ in mounts:
        r=2.72*ppm
        draw.ellipse((x*ppm-r,y*ppm-r,x*ppm+r,y*ppm+r), fill=255)
    buf=io.BytesIO()
    art.save(buf,format="PNG",optimize=True)
    return pads,mounts,base64.b64encode(buf.getvalue()).decode()

parser=argparse.ArgumentParser()
parser.add_argument("pdf", type=Path)
parser.add_argument("cache", type=Path)
args=parser.parse_args()
args.cache.mkdir(exist_ok=True, parents=True)
digest=hashlib.sha256(args.pdf.read_bytes()).hexdigest()
if digest.lower()!="a9c911cb9ac6f55511bd4dab555bdeb46dcf8a139a4e05b58bb71cf94b647edd":
    raise ValueError("PDF revision differs. Check pad order before building.")
pads,mounts,copper=extract(args.pdf)
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
    models=dict(pool.map(cad_mesh,CAD.items()))
data=dict(pads=pads,mounts=mounts,copper=copper,models=models,sourceHash=digest)
(args.cache/"geometry.json").write_text(json.dumps(data,separators=(",",":")),encoding="utf8")
print("PDF pads",len(pads),"mounts",len(mounts),"CAD models",len(models))

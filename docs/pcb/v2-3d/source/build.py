"""Bundle view.js with Three.js 0.170 and the output of prepare.py into one offline HTML."""
import argparse
import os
import subprocess
from pathlib import Path

parser=argparse.ArgumentParser()
parser.add_argument("cache",type=Path)
args=parser.parse_args()
here=Path(__file__).resolve().parent
tools=args.cache/"node_modules"
esbuild=tools/(".bin/esbuild.cmd" if os.name=="nt" else ".bin/esbuild")
bundle=args.cache/"viewer.bundle.js"
subprocess.run([str(esbuild),str(here/"view.js"),"--bundle","--minify","--legal-comments=inline",
                "--format=iife","--outfile="+str(bundle)],env={**os.environ,"NODE_PATH":str(tools)},check=True)
template=(here/"view.html").read_text(encoding="utf8")
js=bundle.read_text(encoding="utf8").replace("</script","<\\/script")
html=template.replace("__DATA__",(args.cache/"geometry.json").read_text(encoding="utf8")).replace("__CODE__",js)
(here.parent/"Bo_V2_3D.html").write_text(html,encoding="utf8")

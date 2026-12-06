"""Export the assembled GLB and the two renders, exercising the offline viewer in Chrome."""
import argparse
import base64
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from websockets.sync.client import connect

root=Path(__file__).resolve().parent.parent
parser=argparse.ArgumentParser()
parser.add_argument("--chrome",default=r"C:\Program Files\Google\Chrome\Application\chrome.exe")
args=parser.parse_args()
profile=Path(tempfile.mkdtemp(prefix="pbl5-v2-3d-"))
cmd=[args.chrome,"--headless=new","--no-first-run","--disable-extensions","--no-default-browser-check",
     "--use-angle=swiftshader","--enable-unsafe-swiftshader","--disable-background-networking",
     "--remote-debugging-port=0","--user-data-dir="+str(profile),"about:blank"]
proc=subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                      creationflags=subprocess.CREATE_NO_WINDOW if os.name=="nt" else 0)
try:
    for _ in range(100):
        port_file=profile/"DevToolsActivePort"
        if port_file.exists():break
        time.sleep(.16)
    port=port_file.read_text().splitlines()[0]
    target=json.load(urlopen("http://127.0.0.1:"+port+"/json/list"))[0]
    with connect(target["webSocketDebuggerUrl"],max_size=80_000_000) as ws:
        seq=0
        def call(method,params=None):
            global seq
            seq+=1
            ws.send(json.dumps(dict(id=seq,method=method,params=params or {})))
            while True:
                ans=json.loads(ws.recv(timeout=160))
                if ans.get("id")==seq:
                    if "error" in ans:raise RuntimeError(ans["error"])
                    return ans.get("result")
                if ans.get("method")=="Runtime.exceptionThrown":print("Browser exception",ans["params"]["exceptionDetails"])
                if ans.get("method")=="Runtime.consoleAPICalled" and ans["params"]["type"]=="error":print("Browser error",ans["params"]["args"])
        def js(expr):
            reply=call("Runtime.evaluate",dict(expression=expr,awaitPromise=True,returnByValue=True))
            if "exceptionDetails" in reply:raise RuntimeError(reply["exceptionDetails"])
            return reply["result"].get("value")
        def frame():
            js("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(true))))")
        def render(name):
            frame()
            shot=call("Page.captureScreenshot",{"format":"png","fromSurface":True})
            (root/name).write_bytes(base64.b64decode(shot["data"]))
        call("Runtime.enable");call("Page.enable")
        call("Emulation.setDeviceMetricsOverride",dict(width=1512,height=920,deviceScaleFactor=1,mobile=False))
        call("Page.navigate",{"url":(root/"Bo_V2_3D.html").as_uri()})
        for _ in range(150):
            if js("Boolean(window.modelV2)"):break
            time.sleep(.25)
        assert js("Boolean(window.modelV2)"),js("document.getElementById('error').textContent")
        print("Model groups",len(js("modelV2.refs")))
        render("V2_mat_linh_kien.png")
        js("document.querySelector('[data-view=bottom]').click()");render("V2_mat_han.png")
        assert js("modelV2.camera()[1]<0")
        js("document.querySelector('[data-view=top]').click()");assert js("modelV2.camera()[1]>0")
        js("document.getElementById('esp').click()");assert not js("modelV2.visible('ESP32')")
        js("document.getElementById('wires').click()");assert not js("modelV2.visible('JMP1')")
        js("document.getElementById('labels').click()");assert not js("modelV2.visible('REP')")
        js("document.getElementById('shunts').click()");assert not js("modelV2.visible('SHUNTS')")
        js("document.getElementById('shunts').click()")
        js("document.getElementById('parts').value='DOM_SRV';document.getElementById('parts').dispatchEvent(new Event('change'))")
        assert 'GND' in js("document.getElementById('info').textContent")
        js("document.getElementById('esp').click();document.getElementById('wires').click();document.getElementById('labels').click();modelV2.select('PCB');modelV2.setView('iso')")
        original=js("modelV2.camera()")
        for event,x,y in [("mousePressed",560,420),("mouseMoved",665,460),("mouseReleased",665,460)]:
            call("Input.dispatchMouseEvent",dict(type=event,x=x,y=y,button="left",buttons=0 if event=="mouseReleased" else 1,clickCount=1))
        assert js("modelV2.camera()")!=original
        frame()
        out=base64.b64decode(js("modelV2.glb()"))
        assert out[:4]==b"glTF" and int.from_bytes(out[8:12],"little")==len(out)
        (root/"Bo_V2.glb").write_bytes(out)
        print("GLB bytes",len(out))
        call("Emulation.setDeviceMetricsOverride",dict(width=390,height=844,deviceScaleFactor=1,mobile=False))
        frame();assert js("document.documentElement.scrollWidth<=innerWidth")
        assert js("document.querySelector('#view').getBoundingClientRect().height")>300
        print("PASS · four views, toggles, selection, mouse orbit, narrow viewport")
finally:
    proc.terminate()
    proc.wait(timeout=15)

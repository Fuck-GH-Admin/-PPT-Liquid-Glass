"""Local authenticated render bridge for the WPS desktop add-in."""
import argparse, base64, binascii, io, json, secrets, tempfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from PIL import Image
from glass import render, PRESETS
from materials import PRESETS as OPTICAL_PRESETS, render_material

MAX_BODY=22*1024*1024
MAX_PIXELS=4_000_000
ROOT=Path(__file__).resolve().parents[1]

def render_request(data):
    if not isinstance(data,dict) or data.get("mode") not in ("static","flow"):
        raise ValueError("Invalid mode.")
    rect=data.get("rect")
    if not isinstance(rect,list) or len(rect)!=4 or any(type(x)!=int for x in rect):
        raise ValueError("Invalid rectangle.")
    preset=data.get("preset","clear")
    optical=preset in OPTICAL_PRESETS
    if not optical and preset not in PRESETS:raise ValueError("Invalid preset.")
    def png_data(value):
        raw=base64.b64decode(value,validate=True)
        if len(raw)>16*1024*1024:raise ValueError("PNG too large.")
        with Image.open(io.BytesIO(raw)) as im:
            if im.format!="PNG" or im.width*im.height>MAX_PIXELS:raise ValueError("Expected a bounded PNG.")
            im.load()
        return raw
    raw=png_data(data["background"])
    mask=None
    if data.get("mask") is not None:
        if not optical:raise ValueError("Masks require a material-library preset.")
        mask=png_data(data["mask"])
        if len(raw)+len(mask)>16*1024*1024:raise ValueError("Combined images too large.")
    opt=data.get("options",{})
    if not isinstance(opt,dict):raise ValueError("Invalid options.")
    if not optical:
        for k in opt:
            if k not in ("strength","radius","blur","tint","frames","fps"):raise ValueError("Unknown option.")
            if type(opt[k]) not in (int,float):raise ValueError("Invalid numeric option.")
    suffix=".gif" if data["mode"]=="flow" else ".png"
    with tempfile.TemporaryDirectory(prefix="liquidglass-") as d:
        bg=Path(d)/"background.png";out=Path(d)/("glass"+suffix)
        bg.write_bytes(raw)
        if optical:
            args=opt.copy();frames=args.pop("frames",24);fps=args.pop("fps",12)
            maskfile=None
            if mask is not None:
                maskfile=Path(d)/"mask.png";maskfile.write_bytes(mask)
            render_material(bg,out,rect,preset,args,maskfile,frames,fps,wps_export=True)
        else:render(bg,out,rect,preset=preset,**opt)
        return {"asset":base64.b64encode(out.read_bytes()).decode("ascii"),"suffix":suffix}

def local_origin(origin):
    try:
        u=urlsplit(origin)
        return u.scheme=="http" and u.hostname in ("localhost","127.0.0.1","::1") and u.port is not None and not u.username and not u.password and u.path=="" and not u.query and not u.fragment
    except (TypeError,ValueError):return False

def handler(token):
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(30)
        def response(self,status,obj):
            self.send_response(status)
            origin=self.headers.get("Origin","")
            if local_origin(origin):
                self.send_header("Access-Control-Allow-Origin",origin)
                self.send_header("Vary","Origin")
            self.send_header("Content-Type","application/json")
            self.send_header("Cache-Control","no-store")
            body=json.dumps(obj).encode()
            self.send_header("Content-Length",str(len(body)))
            self.end_headers();self.wfile.write(body)
        def do_OPTIONS(self):
            if not local_origin(self.headers.get("Origin","")) or self.path!="/render":
                self.response(403,{"error":"Local origin required."});return
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin",self.headers["Origin"])
            self.send_header("Vary","Origin")
            self.send_header("Access-Control-Allow-Methods","POST")
            self.send_header("Access-Control-Allow-Headers","Content-Type, X-Glass-Token")
            self.end_headers()
        def do_POST(self):
            if self.path!="/render":self.response(404,{"error":"Unknown endpoint."});return
            if not local_origin(self.headers.get("Origin","")) or not secrets.compare_digest(self.headers.get("X-Glass-Token",""),token):
                self.response(403,{"error":"Local origin and token required."});return
            try:
                if self.headers.get("Content-Type","").split(";")[0]!="application/json":raise ValueError("Expected JSON.")
                n=int(self.headers["Content-Length"])
                if not 0<n<=MAX_BODY:raise ValueError("Request too large.")
                data=json.loads(self.rfile.read(n))
                self.response(200,render_request(data))
            except Exception as e:
                self.response(400,{"error":str(e)[:200]})
    return Handler

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port",type=int,default=38961)
    p.add_argument("--config",type=Path,default=ROOT/"wps"/"liquidglass-local.js")
    a=p.parse_args()
    token=secrets.token_hex(32)
    server=HTTPServer(("127.0.0.1",a.port),handler(token))
    # Config is local, ephemeral and excluded from version control.
    a.config.parent.mkdir(parents=True,exist_ok=True)
    # Refuse to replace an unrelated existing file. A hard-killed old service may leave a stale config.
    import os
    fd=os.open(a.config,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w",encoding="utf8") as f:
        f.write("window.LG_CONFIG = "+json.dumps({"url":f"http://127.0.0.1:{a.port}/render","token":token})+";\n")
    try:a.config.chmod(0o600)
    except OSError:pass
    print(f"WPS renderer: http://127.0.0.1:{a.port}; configuration: {a.config}",flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:
        server.server_close()
        a.config.unlink(missing_ok=True)
if __name__=="__main__":main()

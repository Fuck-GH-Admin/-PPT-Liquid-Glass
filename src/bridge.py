"""Local authenticated render bridge for the WPS desktop add-in."""
import argparse, base64, binascii, io, json, secrets, tempfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import os, shutil, subprocess, time
from collections import OrderedDict
from hashlib import sha256
from PIL import Image
from pose import angle
from animation import render_fusion
from studio import Editor, LIFETIME
from glass import render, PRESETS
from materials import PRESETS as OPTICAL_PRESETS, render_material

MAX_BODY=22*1024*1024
MAX_PIXELS=4_000_000
ROOT=Path(__file__).resolve().parents[1]

class RenderState:
    """Bounded, process-local state. Only the single-threaded host bridge mutates it."""
    def __init__(self, launch=True):
        self.launch=launch
        self.editor=None
        self.cache=OrderedDict()

    def close(self):
        if self.editor:
            self.editor.finish()
            self.editor=None
        self.cache.clear()

    def poll(self,data):
        e=self.editor
        if not e or data.get("editor")!=e.id:
            return {"status":"cancelled"}
        if data["mode"]=="cancel" or time.monotonic()-e.created >= LIFETIME:
            e.finish()
            self.editor=None
            return {"status":"cancelled"}
        if not e.done.is_set():
            return {"status":"waiting"}
        self.editor=None
        return e.result or {"status":"cancelled"}

    @staticmethod
    def digest(bg,bounds):
        with Image.open(io.BytesIO(bg)) as src:
            return sha256(src.convert("RGB").crop(bounds).tobytes()).digest()

    def lookup(self,key,bg):
        if key in self.cache:
            digest,result=self.cache[key]
            if self.digest(bg,result["bounds"])==digest:
                self.cache.move_to_end(key)
                return dict(result,cached=True)
        return None

    def remember(self,key,bg,result):
        self.cache[key]=(self.digest(bg,result["bounds"]),result)
        self.cache.move_to_end(key)
        while len(self.cache)>8 or sum(len(r["asset"]) for _,r in self.cache.values())>32*1024*1024:
            self.cache.popitem(last=False)


def render_request(data,state=None):
    if isinstance(data,dict) and data.get("mode") in ("poll","cancel") and state is not None:
        return state.poll(data)
    if not isinstance(data,dict) or data.get("mode") not in ("static","flow","editor","fusion","pair"):
        raise ValueError("Invalid mode.")
    rotation=data.get("rotation",0)
    if angle(rotation) and data["mode"] not in ("static","editor"):
        raise ValueError("Only static groups support rotation")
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
    if data["mode"] in ("editor","fusion","pair") and not optical:
        raise ValueError("This mode needs a LIULI material.")
    if data["mode"]=="editor":
        if state is None:raise ValueError("Editor needs a running bridge")
        with Image.open(io.BytesIO(raw)) as image:
            mask_image=Image.open(io.BytesIO(mask)) if mask else None
            try:
                session=Editor(image,rect,preset,opt,mask_image,wps_export=True,
                               initial_mode=data.get("initialMode","static"),loop=data.get("loop",2),rotation=rotation)
            finally:
                if mask_image:mask_image.close()
        if state.editor:state.editor.finish()
        state.editor=session
        return {"editor":session.id,"url":session.start(launch=state.launch),"rotation":rotation}
    key=None
    if optical and data["mode"]=="static" and state is not None:
        with Image.open(io.BytesIO(raw)) as image:
            key=(preset,tuple(rect),angle(rotation),image.size,sha256(mask or b"").digest(),
                 sha256(json.dumps(opt,sort_keys=True).encode()).digest())
        hit=state.lookup(key,raw)
        if hit:return dict(hit,rotation=rotation)
    if not optical:
        for k in opt:
            if k not in ("strength","radius","blur","tint","frames","fps"):raise ValueError("Unknown option.")
            if type(opt[k]) not in (int,float):raise ValueError("Invalid numeric option.")
    suffix=".gif" if data["mode"] in ("flow","fusion","pair") else ".png"
    bounds=None
    with tempfile.TemporaryDirectory(prefix="liquidglass-") as d:
        bg=Path(d)/"background.png";out=Path(d)/("glass"+suffix)
        bg.write_bytes(raw)
        if optical:
            args=opt.copy();frames=args.pop("frames",None if data["mode"]=="fusion" and "period" in args else 24);fps=args.pop("fps",12)
            maskfile=None
            if mask is not None:
                maskfile=Path(d)/"mask.png";maskfile.write_bytes(mask)
            if data["mode"]=="pair":
                from pair import render_pair
                second=data.get("second")
                if mask is not None or not isinstance(second,list) or len(second)!=4 or any(type(x)!=int for x in second):
                    raise ValueError("Expected a second text rectangle")
                render_pair(bg,out,rect,second,preset,args)
            elif data["mode"]=="fusion":
                render_fusion(bg,out,rect,preset,args,maskfile,frames,fps,
                              wps_export=True,keys=data.get("keys"),fit_period=True)
            else:
                bounds=render_material(bg,out,rect,preset,args,maskfile,frames,fps,wps_export=True,rotation=rotation)
        else:render(bg,out,rect,preset=preset,rotation=rotation,**opt)
        result={"asset":base64.b64encode(out.read_bytes()).decode("ascii"),"suffix":suffix}
        if data["mode"]=="static":result.update(rotation=rotation)
        if bounds:
            result.update(bounds=list(bounds),cached=False)
            if key is not None:state.remember(key,raw,result)
        return result

def local_origin(origin):
    try:
        u=urlsplit(origin)
        return u.scheme=="http" and u.hostname in ("localhost","127.0.0.1","::1") and u.port is not None and not u.username and not u.password and u.path=="" and not u.query and not u.fragment
    except (TypeError,ValueError):return False

def handler(token,state=None):
    if state is None:state=RenderState()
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
                self.response(200,render_request(data,state))
            except Exception as e:
                self.response(400,{"error":str(e)[:200]})
    return Handler

PROFILE=Path.home()/".liuli"/"wps-launch.json"


def wps_settings(project,config=None):
    """Remember only the user's two local directories, never a running session."""
    if project=="":
        if not PROFILE.is_file():
            raise ValueError("首次启动请加上已配置好的 WPS 脚手架目录，例如 --wps ~/liquid-glass-wpp")
        previous=json.loads(PROFILE.read_text(encoding="utf-8"))
        project=previous["project"]
        if config is None:
            config=Path(previous["config"])
    root=Path(project).expanduser().resolve()
    if not (root/"package.json").is_file():
        raise ValueError("请指定已有 WPS JS 项目的根目录，目录中应当有 package.json")
    file=config.expanduser().absolute() if config else root/"liquidglass-local.js"
    executable=shutil.which("wpsjs")
    if executable is None:
        raise ValueError("未找到 wpsjs。请安装 WPS JS 开发工具，或继续使用 --config 单独启动渲染服务。")
    return root,file,executable


def remember_project(root,config):
    data=json.dumps({"project":str(root),"config":str(config)},ensure_ascii=False,indent=2)
    PROFILE.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=PROFILE.parent,delete=False) as f:
        tmp=Path(f.name)
        f.write(data)
    try:
        os.replace(tmp,PROFILE)
    finally:
        tmp.unlink(missing_ok=True)


def serve(port,config,project=None,executable=None):
    token=secrets.token_hex(32)
    state=RenderState()
    child=None
    created=False
    server=HTTPServer(("127.0.0.1",port),handler(token,state))
    url=f"http://127.0.0.1:{server.server_port}/render"
    setup=("window.LG_CONFIG = "+json.dumps({"url":url,"token":token})+";\n").encode()
    try:
        config.parent.mkdir(parents=True,exist_ok=True)
        fd=os.open(config,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"wb") as stream:
            created=True
            stream.write(setup)
        print(f"WPS renderer: {url} | {config}",flush=True)
        if project is not None:
            child=subprocess.Popen([executable,"debug"],cwd=project)
            print("WPS 调试与渲染服务已启动。按 Ctrl+C 退出。",flush=True)
        server.timeout=.3
        saved=False
        start=time.monotonic()
        while True:
            server.handle_request()
            if child is not None:
                code=child.poll()
                if code is not None and code!=0:
                    raise RuntimeError(f"wpsjs debug 退出，状态码 {code}")
                if not saved and (code==0 or time.monotonic()-start>2):
                    try:
                        remember_project(project,config)
                    except OSError:
                        print("无法保存启动目录，下次仍需指定路径。",flush=True)
                    saved=True
                if code==0:
                    child=None
    except KeyboardInterrupt:
        pass
    finally:
        state.close()
        server.server_close()
        if child is not None and child.poll() is None:
            child.terminate()
            try:child.wait(timeout=3)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        if created and config.is_file() and config.read_bytes()==setup:
            config.unlink(missing_ok=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port",type=int,default=38961,help="Renderer port, 0 chooses an available port")
    p.add_argument("--config",type=Path,help="Path to liquidglass-local.js in the WPS project")
    p.add_argument("--wps",nargs="?",const="",metavar="PROJECT",help="Also start wpsjs debug. Omit PROJECT to reuse the previous location")
    a=p.parse_args()
    try:
        if a.wps is not None:
            root,file,executable=wps_settings(a.wps,a.config)
            serve(a.port,file,root,executable)
        else:
            serve(a.port,a.config or ROOT/"wps"/"liquidglass-local.js")
    except FileExistsError as exc:
        p.error("已存在配置文件，未覆盖。请先确认旧服务是否仍在运行。"+str(exc))
    except (OSError,ValueError,RuntimeError,KeyError,TypeError) as exc:
        p.error(str(exc))


if __name__=="__main__":main()

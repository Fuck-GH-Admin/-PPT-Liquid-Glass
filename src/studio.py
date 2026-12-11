"""LIULI local material studio, shared by the WPS bridge and PowerPoint CLI."""
import base64
import io
import json
import os
import secrets
import tempfile
import threading
import time
import webbrowser
from dataclasses import asdict
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image, ImageDraw
from pose import Pose
from animation import host_parser, host_options
from materials import PRESETS, RANGES, Surface, material, slide_mask

PAGE = Path(__file__).with_name("studio.html")
LIBRARY = Path.home() / ".liuli" / "styles-v1.json"
LIFETIME = 900


def encode(im):
    b=io.BytesIO()
    im.save(b,format="PNG")
    return base64.b64encode(b.getvalue()).decode("ascii")


def validate_style(style):
    if not isinstance(style,dict) or not isinstance(style.get("preset"),str):
        raise ValueError("缺少材质名称")
    opts=style.get("options",{})
    if not isinstance(opts,dict):
        raise ValueError("参数格式有误")
    name=style["preset"]
    material(name,opts)
    # Both hosts use the same ASCII tag contract. Keep only explicit overrides.
    clean={k:(v.lower() if isinstance(v,str) else round(v,8)) for k,v in opts.items()}
    material(name,clean)
    if len(tag(clean))>240:
        raise ValueError("参数过长，请重置部分设置")
    return {"preset":name,"options":clean}


def tag(opts):
    def val(v):
        return v if isinstance(v,str) else f"{v:.8f}".rstrip("0").rstrip(".")
    return ";".join(k+"="+val(v) for k,v in opts.items()) or "preset"


def validate_library(obj):
    if not isinstance(obj,dict) or obj.get("version")!=1:
        raise ValueError("需要版本 1 的 LIULI 样式库")
    rows=obj.get("styles")
    if not isinstance(rows,list) or len(rows)>80:
        raise ValueError("最多保存 80 个样式")
    clean={}
    for row in rows:
        name=row.get("name") if isinstance(row,dict) else None
        if not isinstance(name,str) or not 1<=len(name.strip())<=40 or name.strip() in clean:
            raise ValueError("样式名称需要 1 至 40 个字符且不重复")
        style=validate_style(row)
        if row.get("mode","static") not in ("static","fusion"):
            raise ValueError("未知样式类型")
        if row.get("mode")=="fusion":
            style["mode"]="fusion"
        clean[name.strip()]=style
    return {"version":1,"styles":[dict(name=n,**v) for n,v in clean.items()]}


def bundled_styles():
    # Repository checkout and installed PPAM share the exact same JSON.
    path=PAGE.with_name("styles.json")
    if not path.is_file():
        path=PAGE.parents[1]/"demo"/"v04"/"styles.json"
    try:
        return validate_library(json.loads(path.read_text(encoding="utf-8")))["styles"]
    except (OSError,ValueError):
        # A partial upgrade should still allow manual editing.
        return []


def saved_library():
    if not LIBRARY.is_file():
        return {"version":1,"styles":[]}
    return validate_library(json.loads(LIBRARY.read_text(encoding="utf-8")))


def store_library(obj):
    obj=validate_library(obj)
    LIBRARY.parent.mkdir(exist_ok=True,parents=True)
    tmp=None
    try:
        with tempfile.NamedTemporaryFile(dir=LIBRARY.parent,mode="w",encoding="utf-8",
                                         delete=False) as fp:
            tmp=Path(fp.name)
            json.dump(obj,fp,ensure_ascii=False,indent=2)
        os.replace(tmp,LIBRARY)
    finally:
        if tmp:tmp.unlink(missing_ok=True)
    return obj


@lru_cache(maxsize=1)
def thumbnails():
    bg=Image.new("RGB",(120,70),"#172c55")
    d=ImageDraw.Draw(bg)
    d.polygon([(0,70),(30,0),(73,0),(43,70)],fill="#b2e7ff")
    d.ellipse((55,-10,117,52),fill="#4671ef")
    d.line((12,70,87,0),width=4,fill="#ffffff")
    result={}
    for name in PRESETS:
        out=bg.copy()
        layer=Surface(bg,(11,8,98,54),material(name)).frame()
        out.paste(layer,(11,8),layer)
        result[name]=encode(out)
    return result


class Editor:
    """One bounded, in-memory document snapshot. No arbitrary file paths via HTTP."""
    def __init__(self,bg,rect,preset,options,mask=None,*,wps_export=False,initial_mode="static",loop=2,rotation=0):
        if (len(rect)!=4 or any(type(k)!=int for k in rect) or
                bg.width*bg.height>4_000_000):
            raise ValueError("无效的预览区域")
        x,y,w,h=rect
        if min(x,y)<0 or min(w,h)<8 or x+w>bg.width or y+h>bg.height or w*h>1_600_000:
            raise ValueError("选区超出可预览范围")
        self.initial=validate_style({"preset":preset,"options":options})
        if initial_mode not in ("static","fusion") or type(loop) not in (int,float) or not 1<=loop<=4:
            raise ValueError("无效的动效参数")
        self.rotation=Pose(rect,bg.size,rotation).degrees
        if self.rotation and initial_mode!="static":
            raise ValueError("旋转组仅支持静态玻璃")
        self.loop=loop
        self.initial["mode"]=initial_mode
        self.bg=bg.convert("RGB")
        self.rect=tuple(rect)
        self.mask=slide_mask(mask,rect,bg.size,wps_export=wps_export) if mask is not None else None
        self.view=self._view()
        self.id=secrets.token_hex(24)
        self.created=time.monotonic()
        self.done=threading.Event()
        self.acknowledged=threading.Event()
        self.lock=threading.Lock()
        self.render_lock=threading.Lock()
        self.result=None
        self.server=None

    def _view(self,max_w=820,max_h=500,pixels=250000):
        x,y,w,h=self.rect
        scale=max(8/min(w,h), min(1,max_w/w,max_h/h, (pixels/(w*h))**.5))
        scale=min(1,scale)
        # Scale page and shape endpoints consistently and retain actual mask coverage.
        if scale==1:
            return self.bg,self.rect,self.mask,1.
        pg=self.bg.resize((round(self.bg.width*scale),round(self.bg.height*scale)),Image.Resampling.LANCZOS)
        a,b=round(x*scale),round(y*scale)
        c,d=round((x+w)*scale)-a,round((y+h)*scale)-b
        mask=self.mask.resize((c,d),Image.Resampling.LANCZOS) if self.mask is not None else None
        return pg,(a,b,c,d),mask,scale

    def metadata(self):
        try:
            library=saved_library()
            notice=""
        except (ValueError, OSError):
            library={"version":1,"styles":[]}
            notice="本地样式库无法读取，请先检查 styles-v1.json。"
        return {"initial":self.initial,"rotation":self.rotation,"loop":self.loop,"presets":{k:asdict(v) for k,v in PRESETS.items()},
                "ranges":RANGES,"library":library,"thumbs":thumbnails(),"quick":bundled_styles(),
                "masked":self.mask is not None,"size":self.rect[2:],"notice":notice}

    def image(self,style,preview=False):
        s=validate_style(style)
        opts=s["options"].copy()
        bg,rect,alpha,scale=self.view if preview else (self.bg,self.rect,self.mask,1.)
        if opts.get("rimpx",0)>0:
            opts["rimpx"]*=scale
        surface=Surface(bg,rect,material(s["preset"],opts),alpha,rotation=self.rotation)
        frame=surface.frame()
        if not preview:
            return frame
        if self.rotation:
            before,after=surface.pose.composite(bg,frame)
            return {"asset":encode(after),"before":encode(before),"scale":scale}
        x,y,w,h=rect
        pad=max(8,round(.16*min(w,h)))
        x0,y0=max(0,x-pad),max(0,y-pad)
        crop=bg.crop((x0,y0,min(bg.width,x+w+pad),min(bg.height,y+h+pad)))
        before=encode(crop)
        crop.paste(frame,(x-x0,y-y0),frame)
        return {"asset":encode(crop),"before":before,"scale":scale}

    def motion(self,style):
        from animation import Fusion, motion_keys, at
        s=validate_style(style)
        options=s["options"].copy()
        bg,rect,alpha,scale=self._view(400,260,54000)
        if options.get("rimpx",0)>0:
            options["rimpx"]*=scale
        options.setdefault("period",self.loop)
        m=material(s["preset"],options)
        scene=Fusion(bg,rect,m,alpha)
        keys=motion_keys(m)
        x,y,w,h=rect
        pad=max(8,round(.16*min(w,h)))
        x0,y0=max(0,x-pad),max(0,y-pad)
        crop=bg.crop((x0,y0,min(bg.width,x+w+pad),min(bg.height,y+h+pad)))
        count=int(m.period*12+.5)
        assets=[]
        # Paused keyframes and symmetric branches share the same exact image.
        memo={}
        for i in range(count):
            if self.done.is_set():
                raise ValueError("预览已取消")
            k=tuple(round(v,8) for v in at(keys,i/count))
            if k not in memo:
                layer=scene.frame(*k)
                view=crop.copy()
                view.paste(layer,(x-x0,y-y0),layer)
                memo[k]=encode(view)
            assets.append(memo[k])
        return {"frames":assets,"period":round(100*m.period)/100,"before":encode(crop),"scale":scale}

    def finish(self,result=None):
        with self.lock:
            if self.done.is_set():return False
            self.result=result
            self.done.set()
            return True

    def action(self,op,payload):
        if self.done.is_set():raise ValueError("本次编辑已结束")
        if op=="cancel":
            self.finish()
            return {"status":"cancelled"}
        with self.render_lock:
            if self.done.is_set():raise ValueError("本次编辑已结束")
            if op=="init":return self.metadata()
            if op=="save":return store_library(payload)
            if op=="compare":
                # Both sides use this editor's original backdrop, mask and pose.
                # Never write comparison previews to the selection or the style library.
                return {name:self.image({"preset":name},preview=True)["asset"]
                        for name in ("crystal","liquid")}
            if op in ("preview","apply"):
                s=validate_style(payload)
                mode=payload.get("mode","static")
                if mode not in ("static","fusion"):
                    raise ValueError("无效的预览模式")
                if mode=="fusion":
                    if self.rotation:
                        raise ValueError("旋转组仅支持静态玻璃，请先将组旋转恢复为 0°")
                    s["options"].setdefault("period",self.loop)
                    s=validate_style(s)
                if op=="preview":
                    return self.motion(s) if mode=="fusion" else self.image(s,True)
                # The host recaptures the slide at its animation-specific resolution.
                result=dict(s,status="applied",mode=mode)
                if mode=="static":
                    result.update(asset=encode(self.image(s)),suffix=".png")
                if not self.finish(result):
                    raise ValueError("本次编辑已取消")
                return {"status":"applied"}
        raise ValueError("未知操作")

    def start(self,launch=True,timeout=LIFETIME):
        owner=self
        path="/"+self.id+"/"

        class Handler(BaseHTTPRequestHandler):
            def setup(self):
                super().setup()
                self.connection.settimeout(15)

            def log_message(self,*args):
                pass

            def send(self,code,obj,html=False):
                data=obj if html else json.dumps(obj,ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type",("text/html" if html else "application/json")+"; charset=utf-8")
                self.send_header("Cache-Control","no-store")
                self.send_header("Referrer-Policy","no-referrer")
                self.send_header("Content-Security-Policy","default-src 'self'; img-src 'self' data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'none'")
                self.send_header("Content-Length",str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                if self.path!=path or self.headers.get("Host")!=owner.host:
                    self.send(404,{})
                    return
                self.send(200,PAGE.read_bytes(),True)

            def do_POST(self):
                if (not self.path.startswith(path) or self.headers.get("Host")!=owner.host or
                        self.headers.get("Origin")!="http://"+owner.host or
                        self.headers.get_content_type()!="application/json"):
                    self.send(403,{})
                    return
                try:
                    n=int(self.headers["Content-Length"])
                    if not 0<n<=131072:raise ValueError("输入过大")
                    data=json.loads(self.rfile.read(n))
                    answer=owner.action(self.path[len(path):],data)
                except (TypeError,ValueError,OSError,KeyError,OverflowError) as exc:
                    self.send(400,{"error":str(exc)[:200]})
                    return
                try:
                    self.send(200,answer)
                finally:
                    if answer.get("status") in ("applied","cancelled"):
                        owner.acknowledged.set()

        self.server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        self.host="127.0.0.1:"+str(self.server.server_port)
        self.url="http://"+self.host+path
        self.server.timeout=.2
        def serve():
            try:
                while not self.done.is_set() and time.monotonic()-self.created<timeout:
                    self.server.handle_request()
            finally:
                self.finish()
                self.server.server_close()
        threading.Thread(target=serve,daemon=True).start()
        if launch:
            threading.Thread(target=webbrowser.open,args=(self.url,),daemon=True).start()
        return self.url


def main():
    parser=host_parser(__doc__)
    parser.set_defaults(preset="liquid")
    parser.add_argument("--no-browser",action="store_true",help="Print the local URL without launching a browser")
    parser.add_argument("--initial-mode",choices=["static","fusion"],default="static")
    parser.add_argument("--rotation",type=float,default=0)
    parser.add_argument("--loop",type=float,default=2)
    args=parser.parse_args()
    if args.output.exists() or Path(str(args.output)+".txt").exists():
        parser.error("Choose a new output filename")
    with Image.open(args.background) as src:
        bg=src.convert("RGB")
    alpha=None
    if args.mask:
        with Image.open(args.mask) as src:
            alpha=src.copy()
    editor=Editor(bg,args.rect,args.preset,host_options(args),alpha,initial_mode=args.initial_mode,loop=args.loop,rotation=args.rotation)
    # PowerPoint waits synchronously. If no browser can open under Windows,
    # exit instead of leaving the host waiting for the full 15 minutes.
    synchronous=os.name=="nt" and not args.no_browser
    print(editor.start(launch=not (args.no_browser or synchronous)),flush=True)
    if synchronous:
        try:
            os.startfile(editor.url)
        except OSError:
            editor.finish()
            parser.error("Unable to launch the default browser")
    editor.done.wait()
    if editor.result:
        s=editor.result
        fields=[s["preset"],tag(s["options"])]
        if s["mode"]=="fusion":
            fields.append("fusion")
        else:
            args.output.write_bytes(base64.b64decode(s["asset"]))
        Path(str(args.output)+".txt").write_bytes(("\r\n".join(fields)+"\r\n").encode("ascii"))
    # Keep the CLI alive until the browser receives the reply on either path.
    editor.acknowledged.wait(1)


if __name__=="__main__":
    main()

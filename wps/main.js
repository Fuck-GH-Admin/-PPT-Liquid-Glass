/* Liquid Glass for WPS Presentation. Local-only renderer, native editable text. */
(function(root){
"use strict";
const OWNER="LG_OWNER", MODE="LG_MODE", PRESET="LG_PRESET", FILL="LG_ORIGINAL_FILL_VISIBLE", LINE="LG_ORIGINAL_LINE_VISIBLE";
let busy=false, options={strength:1, radius:null, blur:null, tint:null, duration:.65, loop:2};
function getApp(){
    const app=root.Application || root.wps;
    if(!app || !app.ActivePresentation || !app.ActiveWindow) throw Error("请打开 WPS 演示并选中一个文本框。");
    return app;
}
function tag(sh,key){return String(sh.Tags.Item(key)||"")}
function selection(){
    const app=getApp(), win=app.ActiveWindow, sel=win.Selection, pres=app.ActivePresentation;
    if(!sel || !sel.ShapeRange || sel.ShapeRange.Count!==1)throw Error("请选中单个未分组的文本框。");
    const sh=sel.ShapeRange.Item(1), slide=win.View.Slide, z=Number(sh.ZOrderPosition);
    if(![1,17].includes(Number(sh.Type)) || (Number(sh.Type)===1 && ![1,5].includes(Number(sh.AutoShapeType))))throw Error("仅支持文本框、矩形、圆角矩形。");
    if(Number(sh.HasTextFrame)!==-1 || (Math.abs(Number(sh.Rotation))>.01 && Math.abs(Number(sh.Rotation)-360)>.01) || slide.Shapes.Item(z).Id!==sh.Id)throw Error("请选中未旋转、未分组的文本框。");
    return {app,win,pres,slide,sh,z,key:String(sh.Id)};
}
function owned(slide,key){
    const pics=[];
    for(let i=1;i<=slide.Shapes.Count;i++){const s=slide.Shapes.Item(i);if(tag(s,OWNER)===key)pics.push(s)}
    return pics;
}
function geometry(c,flow){
    const W=Number(c.pres.PageSetup.SlideWidth),H=Number(c.pres.PageSetup.SlideHeight);
    const {Left:x,Top:y,Width:w,Height:h}=c.sh;
    if(x<0||y<0||x+w>W+.01||y+h>H+.01)throw Error("文本框必须完整位于幻灯片内。");
    const scale=Math.min(2.5,2400/W,1600/H,flow?Math.sqrt(600000/(w*h)):Infinity);
    const iw=Math.round(W*scale),ih=Math.round(H*scale);
    const a=Math.round(x*iw/W),b=Math.round(y*ih/H);
    const rect=[a,b,Math.round((x+w)*iw/W)-a,Math.round((y+h)*ih/H)-b];
    if(rect[2]<8||rect[3]<8)throw Error("文本框过小。");
    return {iw,ih,rect};
}
function report(e){(root.alert||console.error)(String(e && e.message || e))}
function best(fn){try{return fn()}catch(e){console.warn("Liquid Glass cleanup:",e)}}
function startUndo(c){if(typeof c.app.StartNewUndoEntry==="function")c.app.StartNewUndoEntry()}
function restoreView(c){best(()=>c.win.View.GotoSlide(c.slide.SlideIndex));best(()=>c.sh.Select())}
function remove(c,pic){for(const old of owned(c.slide,c.key))if(!pic||old.Id!==pic.Id)old.Delete()}
async function config(){
    if(!root.LG_CONFIG)await new Promise((resolve,reject)=>{
        const script=document.createElement("script");script.src="liquidglass-local.js";
        script.onload=resolve;script.onerror=()=>reject(Error("请先启动本地 Python 渲染服务：python src/bridge.py"));
        document.head.appendChild(script);
    });
    if(!root.LG_CONFIG)throw Error("本地渲染配置不可用。");
    const url=new URL(root.LG_CONFIG.url);
    if(url.protocol!=="http:"||url.hostname!=="127.0.0.1"||url.pathname!=="/render")throw Error("仅支持本机渲染服务。");
    return root.LG_CONFIG;
}
function temporary(c){
    const fs=c.app.FileSystem;
    const base=String(c.app.Env.GetTempPath()).replace(/[\\/]+$/,"");
    const sep=base.includes("\\")?"\\":"/";
    const dir=base+sep+"liquidglass-"+Date.now()+"-"+Math.random().toString(36).slice(2);
    fs.Mkdir(dir);
    if(!fs.Exists(dir))throw Error("不能创建临时目录。");
    return {fs,dir,sep};
}
async function apply(preset,flow){
    if(busy)throw Error("正在渲染，请稍候。");
    busy=true;
    let c,t,clone,pic,initial,mutated=false,committed=false,viewRestored=false;
    try{
        const cfg=await config();
        c=selection();
        const g=geometry(c,flow);
        const docKey=String(c.pres.FullName||c.pres.Name||"");
        initial={fill:c.sh.Fill.Visible,line:c.sh.Line.Visible,tags:Object.fromEntries([MODE,PRESET,FILL,LINE].map(k=>[k,tag(c.sh,k)]))};
        t=temporary(c);
        const bg=t.dir+t.sep+"background.png";
        startUndo(c);
        clone=c.pres.Slides.Range(c.slide.SlideIndex).Duplicate().Item(1);
        for(let i=clone.Shapes.Count;i>=c.z;i--)clone.Shapes.Item(i).Delete();
        for(const old of owned(clone,c.key))old.Delete();
        clone.Export(bg,"PNG",g.iw,g.ih);
        clone.Delete();clone=null;
        restoreView(c);viewRestored=true;
        const opts={strength:options.strength};
        for(const k of ["radius","blur","tint"])if(options[k]!==null)opts[k]=options[k];
        if(flow){opts.fps=12;opts.frames=Math.max(8,Math.min(Math.round(options.loop*12),Math.floor(24000000/(g.rect[2]*g.rect[3]))))}
        const res=await fetch(cfg.url,{method:"POST",headers:{"Content-Type":"application/json","X-Glass-Token":cfg.token},body:JSON.stringify({mode:flow?"flow":"static",preset,rect:g.rect,background:btoa(t.fs.readAsBinaryString(bg)),options:opts})});
        const result=await res.json();
        if(!res.ok||!result.asset)throw Error(result.error||"渲染失败。");
        if(result.suffix!==(flow?".gif":".png"))throw Error("输出格式不匹配。");
        // Do not attach a stale snapshot if the user changed selection or geometry during rendering.
        const current=selection();
        if(String(current.pres.FullName||current.pres.Name||"")!==docKey||current.slide.SlideID!==c.slide.SlideID||current.sh.Id!==c.sh.Id||JSON.stringify(geometry(current,flow))!==JSON.stringify(g))throw Error("渲染时选区或位置已改变，请重试。");
        const output=t.dir+t.sep+"glass"+result.suffix;
        t.fs.writeAsBinaryString(output,atob(result.asset));
        if(!t.fs.Exists(output))throw Error("生成图片未写入。");
        pic=c.slide.Shapes.AddPicture(output,0,-1,c.sh.Left,c.sh.Top,c.sh.Width,c.sh.Height);
        pic.Tags.Add(OWNER,c.key);
        let n=c.slide.Shapes.Count+1;
        while(pic.ZOrderPosition>c.sh.ZOrderPosition&&n-->0)pic.ZOrder(3); // msoSendBackward
        if(pic.ZOrderPosition!==c.sh.ZOrderPosition-1)throw Error("无法将玻璃放置于文本下层。");
        mutated=true;
        if(!initial.tags[MODE]){
            c.sh.Tags.Add(FILL,String(initial.fill));c.sh.Tags.Add(LINE,String(initial.line));
        }
        c.sh.Fill.Visible=0;c.sh.Line.Visible=0;
        c.sh.Tags.Add(PRESET,preset);c.sh.Tags.Add(MODE,flow?"flow":"static");
        committed=true;
        remove(c,pic);
    }finally{
        if(clone)best(()=>clone.Delete());
        if(!committed){
            if(pic)best(()=>pic.Delete());
            if(c&&mutated&&initial){
                best(()=>{c.sh.Fill.Visible=initial.fill;c.sh.Line.Visible=initial.line});
                for(const k of Object.keys(initial.tags))best(()=>initial.tags[k]?c.sh.Tags.Add(k,initial.tags[k]):c.sh.Tags.Delete(k));
            }
        }
        if(c&&!viewRestored)restoreView(c);
        if(t)best(()=>t.fs.Remove(t.dir));
        busy=false;
    }
}
function native(kind){
    if(busy)throw Error("正在渲染，请稍候。");
    const c=selection(), p=owned(c.slide,c.key)[0];
    if(!p)throw Error("请先应用玻璃材质。");
    const seq=c.slide.TimeLine.MainSequence;
    let a,b;
    startUndo(c);
    try{
        a=seq.AddEffect(p,kind,0,1,-1);a.Timing.Duration=options.duration;
        b=seq.AddEffect(c.sh,kind,0,2,-1);b.Timing.Duration=options.duration;
        if(kind===59){
            for(const e of [a,b]){
                e.Timing.AutoReverse=-1;
                for(let i=1;i<=e.Behaviors.Count;i++){
                    const behavior=e.Behaviors.Item(i);
                    if(Number(behavior.Type)===3){
                        behavior.ScaleEffect.FromX=100;behavior.ScaleEffect.FromY=100;
                        behavior.ScaleEffect.ToX=106;behavior.ScaleEffect.ToY=106;
                    }
                }
            }
        }
    }catch(e){if(b)best(()=>b.Delete());if(a)best(()=>a.Delete());throw e}
}
function run(fn){try{return Promise.resolve(fn()).catch(report)}catch(e){report(e)}}
root.LGClear=()=>run(()=>apply("clear",false));
root.LGFrost=()=>run(()=>apply("frost",false));
root.LGBlue=()=>run(()=>apply("blue",false));
root.LGFlow=()=>run(()=>apply("clear",true));
root.LGRefresh=()=>run(()=>{const c=selection(),p=tag(c.sh,PRESET).toLowerCase();if(!["clear","frost","blue"].includes(p))throw Error("请先应用玻璃。");return apply(p,tag(c.sh,MODE).toLowerCase()==="flow")});
root.LGRemove=()=>run(()=>{if(busy)throw Error("正在渲染，请稍候。");const c=selection();if(!tag(c.sh,MODE))return;startUndo(c);c.sh.Fill.Visible=Number(tag(c.sh,FILL));c.sh.Line.Visible=Number(tag(c.sh,LINE));remove(c);for(const k of [MODE,PRESET,FILL,LINE])c.sh.Tags.Delete(k)});
root.LGFade=()=>run(()=>native(10));
root.LGZoom=()=>run(()=>native(48));
root.LGShimmer=()=>run(()=>native(59));
root.LGSettings=()=>run(()=>{
    const c=selection();
    const cfg=root.prompt("输入 JSON 参数；radius/blur/tint 为 null 时采用预设。\nstrength 0–2；radius 0–0.5；blur 0–24；tint 0–0.65；duration 0.1–10；loop 1–4",JSON.stringify(options));
    if(cfg===null)return;
    const next=JSON.parse(cfg), ranges={strength:[0,2],radius:[0,.5],blur:[0,24],tint:[0,.65],duration:[.1,10],loop:[1,4]};
    if(!next||typeof next!=="object"||Array.isArray(next))throw Error("参数必须是 JSON 对象。");
    for(const k of Object.keys(next)){
        const r=ranges[k],v=next[k];if(!r||(!(v===null&&["radius","blur","tint"].includes(k))&&(!Number.isFinite(v)||v<r[0]||v>r[1])))throw Error("无效参数："+k);
    }
    options=Object.assign({},options,next);
    report("参数已更新，请刷新材质。");
});
if(typeof module!=="undefined")module.exports={geometry,owned,selection,apply,native};
})(typeof window!=="undefined"?window:globalThis);

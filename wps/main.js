/* Liquid Glass for WPS Presentation. Local-only renderer, native editable text. */
(function(root){
"use strict";
const OWNER="LG_OWNER", MODE="LG_MODE", PRESET="LG_PRESET", FILL="LG_ORIGINAL_FILL_VISIBLE", LINE="LG_ORIGINAL_LINE_VISIBLE", MATOPT="LG_MATERIAL_OPTIONS";
const MATERIALS=["crystal","thin","thick","diamond","amber","jade","amethyst","aquamarine","rose","aurora","smoke","satin"];
let busy=false, options={strength:1, radius:null, blur:null, tint:null, duration:.65, loop:2};
function getApp(){
    const app=root.Application || root.wps;
    if(!app || !app.ActivePresentation || !app.ActiveWindow) throw Error("请打开 WPS 演示并选中一个文本框。");
    return app;
}
function tag(sh,key){return String(sh.Tags.Item(key)||"")}
// Shared host-independent shape-tag format: key=value;key=value, "preset" for defaults.
const MAT_RANGES={thickness:[.05,3],ior:[1,2.4],bevel:[.035,.5],roughness:[0,1],density:[0,2],dispersion:[0,.04],reflection:[0,1.5],radius:[0,.5]};
function serializeMaterial(o){
    if(!o||typeof o!=="object"||Array.isArray(o))throw Error("Invalid material options");
    const entries=[];
    for(const [k,v] of Object.entries(o)){
        if(k==="color"||k==="color2"){if(typeof v!=="string"||!/^#[0-9a-f]{6}$/i.test(v))throw Error("Invalid color");}
        else {const r=Object.prototype.hasOwnProperty.call(MAT_RANGES,k)?MAT_RANGES[k]:null;if(!r||typeof v!=="number"||!Number.isFinite(v)||v<r[0]||v>r[1])throw Error("Invalid property "+k);}
        entries.push(k+"="+(typeof v==="number"?v.toFixed(8).replace(/0+$/,"").replace(/\.$/,""):v.toLowerCase()));
    }
    const result=entries.join(";")||"preset";
    if(result.length>240)throw Error("Too many material options");
    return result;
}
function readMaterial(v){
    if(!v||v.toLowerCase()==="preset")return {};
    const o={};
    for(const pair of v.toLowerCase().split(";")){
        const parts=pair.split("=");if(parts.length!==2)throw Error("Invalid material metadata");
        const [k,x]=parts;
        if(k!=="color"&&k!=="color2"&&!Object.prototype.hasOwnProperty.call(MAT_RANGES,k))throw Error("Unknown material property");
        if(k!=="color"&&k!=="color2"&&!/^(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)$/.test(x))throw Error("Invalid numeric material metadata");
        o[k]=k==="color"||k==="color2"?x:Number(x);
    }
    serializeMaterial(o);return o;
}

function selection(){
    const app=getApp(), win=app.ActiveWindow, sel=win.Selection, pres=app.ActivePresentation;
    if(!sel || !sel.ShapeRange || sel.ShapeRange.Count!==1)throw Error("请选中单个未分组的文本框。");
    const sh=sel.ShapeRange.Item(1), slide=win.View.Slide, z=Number(sh.ZOrderPosition);
    if(![1,5,17].includes(Number(sh.Type)))throw Error("仅支持单个封闭形状、自由曲线或文本框。");
    if((Math.abs(Number(sh.Rotation))>.01 && Math.abs(Number(sh.Rotation)-360)>.01) || slide.Shapes.Item(z).Id!==sh.Id)throw Error("请选中未旋转、未分组的文本框。");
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
    const scale=Math.min(2.5,2400/W,1600/H,Math.sqrt((flow?600000:1500000)/(w*h)));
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
function duplicateSlide(c){
    const slides=c.pres.Slides, index=c.slide.SlideIndex, count=slides.Count;
    const range=typeof c.slide.Duplicate==="function"
        ? c.slide.Duplicate()
        : slides.Range(index).Duplicate();
    const copy=range?.Item(1);
    if(copy)return copy;
    // Some hosts return no range even after inserting the duplicate.
    if(slides.Count===count+1)return slides.Item(index+1);
    throw Error("无法复制幻灯片以导出玻璃素材。");
}
function readPng(fs,path){
    let buffer;
    if(typeof fs.ReadFileAsArrayBuffer==="function"){
        try{buffer=fs.ReadFileAsArrayBuffer(path)}catch(e){console.warn("Liquid Glass PNG read:",e)}
    }
    if(buffer?.byteLength){
        const bytes=new Uint8Array(buffer), chunks=[];
        for(let offset=0;offset<bytes.length;offset+=8192){
            chunks.push(String.fromCharCode(...bytes.subarray(offset,offset+8192)));
        }
        return btoa(chunks.join(""));
    }
    // Older WPS builds may sign-extend bytes when returning a binary string.
    const binary=fs.readAsBinaryString(path);
    return btoa(binary.replace(/[\uff80-\uffff]/g,byte=>String.fromCharCode(byte.charCodeAt(0)&0xff)));
}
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
function cleanTemporary({fs,dir,sep}){
    // WPS exposes a separate operation for removing an empty directory.
    for(const name of ["background.png","mask.png","glass.png","glass.gif"]){
        const path=dir+sep+name;
        best(()=>{if(fs.Exists(path))fs.Remove(path)});
    }
    if(typeof fs.rmdirSync==="function")best(()=>fs.rmdirSync(dir));
    best(()=>{if(fs.Exists(dir))fs.Remove(dir)});
}
async function apply(preset,flow,materialOptions={}){
    if(busy)throw Error("正在渲染，请稍候。");
    busy=true;
    let c,t,clone,pic,initial,mutated=false,committed=false,viewRestored=false;
    try{
        const cfg=await config();
        c=selection();
        const optical=MATERIALS.includes(preset);
        if(optical)serializeMaterial(materialOptions);
        if(!optical&&(Number(c.sh.Type)===5||(Number(c.sh.Type)===1&&![1,5].includes(Number(c.sh.AutoShapeType)))))throw Error("请使用材质库为该轮廓渲染玻璃。");
        const g=geometry(c,flow);
        const docKey=String(c.pres.FullName||c.pres.Name||"");
        initial={fill:c.sh.Fill.Visible,line:c.sh.Line.Visible,tags:Object.fromEntries([MODE,PRESET,FILL,LINE,MATOPT].map(k=>[k,tag(c.sh,k)]))};
        t=temporary(c);
        const bg=t.dir+t.sep+"background.png";
        startUndo(c);
        clone=duplicateSlide(c);
        for(let i=clone.Shapes.Count;i>=c.z;i--)clone.Shapes.Item(i).Delete();
        for(const old of owned(clone,c.key))old.Delete();
        clone.Export(bg,"PNG",g.iw,g.ih);
        clone.Delete();clone=null;
        let maskPath;
        if(optical&&Number(c.sh.Type)!==17){
            // Isolate and recolor only the duplicate, never the original shape.
            clone=duplicateSlide(c);
            for(let i=clone.Shapes.Count;i>=1;i--)if(i!==c.z)clone.Shapes.Item(i).Delete();
            const sh=clone.Shapes.Item(1);
            clone.FollowMasterBackground=0;clone.DisplayMasterShapes=0;
            clone.Background.Fill.Solid();clone.Background.Fill.ForeColor.RGB=0;clone.Background.Fill.Transparency=0;
            sh.Fill.Visible=-1;sh.Fill.Solid();sh.Fill.ForeColor.RGB=16777215;sh.Fill.Transparency=0;
            sh.Line.Visible=0;
            if(Number(sh.HasTextFrame)===-1)sh.TextFrame.TextRange.Text="";
            best(()=>{sh.Shadow.Visible=0});best(()=>{sh.ThreeD.Visible=0});
            best(()=>{sh.Glow.Radius=0});best(()=>{sh.SoftEdge.Radius=0});best(()=>{sh.Reflection.Type=0});
            maskPath=t.dir+t.sep+"mask.png";
            clone.Export(maskPath,"PNG",g.iw,g.ih);
            clone.Delete();clone=null;
        }
        restoreView(c);viewRestored=true;
        const opts=optical?{...materialOptions}:{strength:options.strength};
        if(!optical)for(const k of ["radius","blur","tint"])if(options[k]!==null)opts[k]=options[k];
        if(flow){opts.fps=12;opts.frames=Math.max(8,Math.min(Math.round(options.loop*12),Math.floor(24000000/(g.rect[2]*g.rect[3]))))}
        const res=await fetch(cfg.url,{method:"POST",headers:{"Content-Type":"application/json","X-Glass-Token":cfg.token},body:JSON.stringify({mode:flow?"flow":"static",preset,rect:g.rect,background:readPng(t.fs,bg),options:opts,...(maskPath?{mask:readPng(t.fs,maskPath)}:{})})});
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
        if(optical)c.sh.Tags.Add(MATOPT,serializeMaterial(materialOptions));else if(tag(c.sh,MATOPT))c.sh.Tags.Delete(MATOPT);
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
        if(t)cleanTemporary(t);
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
root.LGCrystal=()=>run(()=>apply("crystal",false));
root.LGMaterial=()=>run(()=>{
    const c=selection();
    const preset=root.prompt("材质：crystal 水晶 / thin 薄玻璃 / thick 厚玻璃 / diamond 高折射 / amber 琥珀 / jade 翡翠 / amethyst 紫晶 / aquamarine 海蓝 / rose 玫瑰 / aurora 极光 / smoke 烟晶 / satin 磨砂",MATERIALS.includes(tag(c.sh,PRESET).toLowerCase())?tag(c.sh,PRESET).toLowerCase():"crystal");
    if(preset===null)return;
    if(!MATERIALS.includes(preset))throw Error("未知材质。");
    const prior=tag(c.sh,PRESET).toLowerCase()===preset?JSON.stringify(readMaterial(tag(c.sh,MATOPT))):"";
    const value=root.prompt("输入 JSON 参数（留 {} 使用预设）：thickness 厚度 0.05–3，ior 折射率 1–2.4，bevel 倒角 0.035–0.5，roughness 粗糙度 0–1，color/color2 色彩 #RRGGBB，density 吸收 0–2，dispersion 色散 0–0.04，reflection 反射 0–1.5，radius 文本框圆角 0–0.5。",prior||"{}");
    if(value===null)return;
    const opts=JSON.parse(value);
    if(!opts||typeof opts!=="object"||Array.isArray(opts))throw Error("请输入 JSON 对象。");
    return apply(preset,false,opts);
});
root.LGRefresh=()=>run(()=>{const c=selection(),p=tag(c.sh,PRESET).toLowerCase();if(!["clear","frost","blue",...MATERIALS].includes(p))throw Error("请先应用玻璃。");return apply(p,tag(c.sh,MODE).toLowerCase()==="flow",readMaterial(tag(c.sh,MATOPT)))});
root.LGRemove=()=>run(()=>{if(busy)throw Error("正在渲染，请稍候。");const c=selection();if(!tag(c.sh,MODE))return;startUndo(c);c.sh.Fill.Visible=Number(tag(c.sh,FILL));c.sh.Line.Visible=Number(tag(c.sh,LINE));remove(c);for(const k of [MODE,PRESET,FILL,LINE,MATOPT])if(tag(c.sh,k))c.sh.Tags.Delete(k)});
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
if(typeof module!=="undefined")module.exports={geometry,owned,selection,apply,native,serializeMaterial,readMaterial};
})(typeof window!=="undefined"?window:globalThis);

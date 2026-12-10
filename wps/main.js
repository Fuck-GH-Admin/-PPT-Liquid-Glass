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
const MAT_RANGES={thickness:[.05,3],ior:[1,2.4],bevel:[.035,.5],roughness:[0,1],density:[0,2],dispersion:[0,.04],reflection:[0,1.5],radius:[0,.5],localbevel:[0,1],smooth:[0,1],profile:[0,1],light:[0,360],rimpx:[0,512],readable:[0,2],rest:[0,.25],apart:[0,.35],bridge:[0,.5],gap:[.02,.4],period:[1,4]};
function serializeMaterial(o){
    if(!o||typeof o!=="object"||Array.isArray(o))throw Error("Invalid material options");
    const entries=[];
    for(const [k,v] of Object.entries(o)){
        if(k==="color"||k==="color2"){if(typeof v!=="string"||!/^#[0-9a-f]{6}$/i.test(v))throw Error("Invalid color");}
        else {const r=Object.prototype.hasOwnProperty.call(MAT_RANGES,k)?MAT_RANGES[k]:null;if(!r||typeof v!=="number"||!Number.isFinite(v)||v<r[0]||v>r[1])throw Error("Invalid property "+k);}
        if(k==="readable"&&!Number.isInteger(v))throw Error("文字衬底必须为 0、1 或 2。");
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

function report(e){(root.alert||console.error)(String(e && e.message || e))}
function best(fn){try{return fn()}catch(e){console.warn("Liquid Glass cleanup:",e)}}
function startUndo(c){if(typeof c.app.StartNewUndoEntry==="function")c.app.StartNewUndoEntry()}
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
        // The generated script belongs beside the add-in HTML entry, even
        // when wpsjs puts main.js in js/. A restart creates a different token.
        const file=new URL("liquidglass-local.js",document.baseURI);
        if(file.protocol!=="http:"||!["127.0.0.1","localhost","[::1]"].includes(file.hostname))
            throw Error("请通过本机 wpsjs 调试地址打开加载项。");
        file.searchParams.set("v",String(Date.now()));
        const script=document.createElement("script");
        script.src=file.href;
        script.onload=()=>{script.remove();resolve()};
        script.onerror=()=>{script.remove();reject(Error("找不到加载项入口旁的 liquidglass-local.js，请检查渲染服务及 --config 路径。"))};
        document.head.appendChild(script);
    });
    if(!root.LG_CONFIG||!root.LG_CONFIG.token)throw Error("本地渲染配置不可用，请重载插件。");
    const url=new URL(root.LG_CONFIG.url);
    if(url.protocol!=="http:"||url.hostname!=="127.0.0.1"||url.pathname!=="/render"||
       url.username||url.password||url.search||url.hash)throw Error("仅支持本机渲染服务。");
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

const ROLE="LG_ROLE", INSTANCE="LG_INSTANCE", VERSION="LG_VERSION", HOME="LG_HOME";
const IDENT=[ROLE,INSTANCE,VERSION], SOURCE_TAGS=[...IDENT,MODE,PRESET,MATOPT,FILL,LINE];
const PRESETS=["clear","frost","blue",...MATERIALS];
const damaged="组件已拆散、嵌套或图层标记不完整。请撤销拆组或恢复原组件。";
const stale="渲染时选区、组件或下层内容已改变，请重试。";
let clipboard=null,editor=null;

function list(collection){
    const result=[], count=Number(collection.Count);
    for(let i=1;i<=count;i++)result.push(collection.Item(i));
    return result;
}
function maybe(fn,fallback=null){try{return fn()??fallback}catch(_){return fallback}}
function byId(slide,id){return list(slide.Shapes).find(s=>s.Id===id)}
function uuid(){
    const b=new Uint8Array(16);
    if(root.crypto?.getRandomValues)root.crypto.getRandomValues(b);
    else for(let i=0;i<b.length;i++)b[i]=Math.floor(Math.random()*256);
    b[6]=(b[6]&15)|64;b[8]=(b[8]&63)|128;
    return Array.from(b,n=>n.toString(16).padStart(2,"0")).join("").toUpperCase();
}
function role(sh){return tag(sh,ROLE).toUpperCase()}
function instance(sh){return tag(sh,INSTANCE).toUpperCase()}
function saveTags(sh,keys){return Object.fromEntries(keys.map(k=>[k,tag(sh,k)]))}
function writeTags(sh,values){
    for(const [key,v] of Object.entries(values)){
        const old=tag(sh,key), value=String(v);
        if(old===value)continue;
        if(value)sh.Tags.Add(key,value);
        else if(old)sh.Tags.Delete(key);
        if(tag(sh,key).toUpperCase()!==value.toUpperCase())throw Error("无法保存形状元数据 "+key);
    }
}
function identify(sh,name,uid){writeTags(sh,{[INSTANCE]:uid,[VERSION]:"1",[ROLE]:name})}
function matching(a,b){
    return ["Left","Top","Width","Height"].every(k=>Math.abs(a[k]-b[k])<.1);
}
function groupMembers(group){
    const uid=instance(group);
    if(Number(group.Type)!==6||role(group)!=="GROUP"||!/^[0-9A-F]{32}$/.test(uid)||tag(group,VERSION)!=="1")throw Error(damaged);
    const members=list(group.GroupItems);
    if(members.length!==2||members.some(sh=>instance(sh)!==uid||tag(sh,VERSION)!=="1"))throw Error(damaged);
    const [mat,sh]=members;
    if(role(mat)!=="MATERIAL"||role(sh)!=="SOURCE"||![1,5,17].includes(Number(sh.Type))||
       ![1,13].includes(Number(mat.Type))||!matching(sh,mat))throw Error(damaged);
    const mode=tag(sh,MODE).toLowerCase();
    if(!["static","flow","fusion"].includes(mode)||
       Number(mat.Type)!==(mode==="static"?1:13)||
       (mode==="fusion"&&!MATERIALS.includes(tag(sh,PRESET).toLowerCase()))||
       !PRESETS.includes(tag(sh,PRESET).toLowerCase())||
       ![FILL,LINE].every(k=>["0","-1"].includes(tag(sh,k))))throw Error(damaged);
    return {mat,sh,uid};
}
function page(){
    const app=getApp(), win=app.ActiveWindow,pres=app.ActivePresentation,slide=win.View.Slide;
    if(!slide)throw Error("请先切换到幻灯片编辑视图。");
    return {app,win,pres,slide,doc:String(pres.FullName||pres.Name||"")};
}
function owned(slide,key){
    // Only top-level pictures from the legacy adapter can be LG_OWNER layers.
    return list(slide.Shapes).filter(s=>Number(s.Type)===13&&!role(s)&&tag(s,OWNER)===key);
}
function context(p,selected){
    const top=list(p.slide.Shapes);
    let target=top.find(sh=>sh.Id===selected.Id);
    if(!target&&role(selected)){
        target=top.find(sh=>Number(sh.Type)===6&&role(sh)==="GROUP"&&
            list(sh.GroupItems).some(item=>item.Id===selected.Id));
    }
    if(!target)throw Error(damaged);
    const z=Number(target.ZOrderPosition);
    if(top[z-1]?.Id!==target.Id)throw Error("图层顺序异常，无法安全定位对象。");
    const c={...p,target,z,id:target.Id};
    if(Number(target.Type)===6){
        const parts=groupMembers(target);
        return {...c,...parts,group:target,key:String(parts.sh.Id)};
    }
    if(role(target)||instance(target)||tag(target,VERSION)||tag(target,OWNER))throw Error(damaged);
    if(![1,5,17].includes(Number(target.Type)))throw Error("仅支持闭合形状、文本框或完整玻璃组件。");
    const key=String(target.Id), old=top.filter(s=>tag(s,OWNER)===key);
    if(tag(target,MODE)){
        if(old.length!==1||Number(old[0].Type)!==13||role(old[0])||instance(old[0])||
           tag(old[0],VERSION)||Number(old[0].ZOrderPosition)>=z||
           ![FILL,LINE].every(k=>["0","-1"].includes(tag(target,k))))
            throw Error("旧版玻璃图层缺失或归属异常，未更改原对象。");
    }else if(old.length)throw Error("选区与旧版材质的归属不明确。");
    return {...c,sh:target,key,legacy:old[0]};
}
function selectedShapes(p){
    const range=p.win.Selection?.ShapeRange;
    if(!range||!range.Count)throw Error("请选中形状、文本框或玻璃组件。");
    return list(range);
}
function selection(){
    const p=page(), range=selectedShapes(p);
    if(range.length!==1)throw Error("请选中单个形状、文本框或玻璃组件。");
    return context(p,range[0]);
}
function prepareId(c){
    if(!c.group)return uuid();
    // A pasted copy has inherited the home marker of the original group.
    const here=c.slide.SlideID+":"+c.group.Id;
    if(tag(c.group,HOME)===here)return c.uid;
    for(const s of list(c.pres.Slides)){
        for(const g of list(s.Shapes)){
            if(s.SlideID===c.slide.SlideID&&g.Id===c.id)continue;
            if(role(g)==="GROUP"&&instance(g)===c.uid)return uuid();
        }
    }
    return c.uid;
}
function geometry(c,moving,frames=24){
    const W=Number(c.pres.PageSetup.SlideWidth),H=Number(c.pres.PageSetup.SlideHeight);
    const s=c.target||c.sh;
    for(const shape of [s,c.sh,c.mat].filter(Boolean)){
        const angle=Number(shape.Rotation||0);
        if((Math.abs(angle)>.01 && Math.abs(angle-360)>.01)||
           Number(shape.HorizontalFlip)===-1||Number(shape.VerticalFlip)===-1)
            throw Error("请先将旋转和翻转复原再刷新。当前画面保留。");
    }
    const x=Number(s.Left),y=Number(s.Top),w=Number(s.Width),h=Number(s.Height);
    if(![W,H,x,y,w,h].every(Number.isFinite)||Math.min(W,H,w,h)<=0||x<0||y<0||x+w>W+.01||y+h>H+.01)throw Error("形状必须完整位于幻灯片内。");
    // Keep the requested duration even for a four-second loop on a large
    // component. Leave room for rounding the four edges to whole pixels.
    const pixels=moving?Math.min(600000,23600000/frames):1500000;
    const scale=Math.min(2.5,2400/W,1600/H,Math.sqrt(pixels/(w*h)));
    const iw=Math.round(W*scale),ih=Math.round(H*scale);
    const a=Math.round(x*iw/W),b=Math.round(y*ih/H);
    const rect=[a,b,Math.round((x+w)*iw/W)-a,Math.round((y+h)*ih/H)-b];
    if(rect[2]<8||rect[3]<8)throw Error("形状过小。");
    return {iw,ih,rect};
}
function style(c){
    const preset=tag(c.sh,PRESET).toLowerCase(),mode=tag(c.sh,MODE).toLowerCase();
    if(!PRESETS.includes(preset)||!["static","flow","fusion"].includes(mode))throw Error("请先应用玻璃。");
    return {preset,mode,options:readMaterial(tag(c.sh,MATOPT))};
}
function opticalStyle(c){
    const preset=tag(c.sh,PRESET).toLowerCase();
    return MATERIALS.includes(preset)?style(c):{preset:"crystal",options:{}};
}

// Stamps are page-local. Include lower objects and every tracked glass member,
// so changing the backdrop while the renderer works invalidates stale output.
function stamp(s){
    const data=[s.Id,s.Type,s.Left,s.Top,s.Width,s.Height,s.Rotation,s.Visible,
        maybe(()=>s.AutoShapeType),maybe(()=>s.Fill.ForeColor.RGB),maybe(()=>s.Fill.Transparency),
        maybe(()=>s.Fill.Visible),maybe(()=>s.Line.ForeColor.RGB),maybe(()=>s.Line.Visible),
        maybe(()=>s.TextFrame.TextRange.Text),maybe(()=>s.TextFrame.TextRange.Font.Color.RGB),
        maybe(()=>s.TextFrame.TextRange.Font.Size),tag(s,PRESET),tag(s,MODE),tag(s,MATOPT),role(s),instance(s)];
    const handles=maybe(()=>s.Adjustments);
    if(handles)data.push(maybe(()=>list(handles)));
    if(Number(s.Type)===6)data.push(list(s.GroupItems).map(stamp));
    return data;
}
function signature(c){
    return JSON.stringify([c.doc,c.slide.SlideID,c.pres.PageSetup.SlideWidth,c.pres.PageSetup.SlideHeight,
        maybe(()=>c.slide.Background.Fill.ForeColor.RGB),maybe(()=>c.slide.FollowMasterBackground),
        maybe(()=>c.slide.DisplayMasterShapes),list(c.slide.Shapes).slice(0,c.z).map(stamp)]);
}
function resolveLive(c,checkSelection){
    const p=page();
    if(p.doc!==c.doc||p.slide.SlideID!==c.slide.SlideID)throw Error(stale);
    const live=checkSelection?selection():context(p,byId(p.slide,c.id)||{});
    if(live.id!==c.id||live.sh.Id!==c.sh.Id||live.uid!==c.uid)throw Error(stale);
    return live;
}
function restoreSelection(p,items){
    if(!items.length)return;
    for(let i=0;i<items.length;i++)best(()=>items[i].Select(i===0?-1:0));
}
function capture(c,t,g,needsMask){
    const bg=t.dir+t.sep+"background.png",mask=t.dir+t.sep+"mask.png";
    const chosen=maybe(()=>selectedShapes(c),[]);
    let clone;
    try{
        clone=duplicateSlide(c);
        if(c.legacy){
            // Clone IDs can change, so use the original z position and validate the old tag.
            const old=clone.Shapes.Item(c.legacy.ZOrderPosition);
            if(tag(old,OWNER)!==c.key||Number(old.Type)!==13)throw Error(damaged);
        }
        for(let i=clone.Shapes.Count;i>=c.z;i--)clone.Shapes.Item(i).Delete();
        if(c.legacy)clone.Shapes.Item(c.legacy.ZOrderPosition).Delete();
        clone.Export(bg,"PNG",g.iw,g.ih);
        clone.Delete();clone=null;
        if(needsMask){
            clone=duplicateSlide(c);
            for(let i=clone.Shapes.Count;i>=1;i--)if(i!==c.z)clone.Shapes.Item(i).Delete();
            let sh=clone.Shapes.Item(1);
            if(c.group){
                const members=groupMembers(sh);
                members.mat.Visible=0;
                sh=members.sh;
            }
            clone.FollowMasterBackground=0;clone.DisplayMasterShapes=0;
            clone.Background.Fill.Solid();clone.Background.Fill.ForeColor.RGB=0;clone.Background.Fill.Transparency=0;
            sh.Fill.Visible=-1;sh.Fill.Solid();sh.Fill.ForeColor.RGB=16777215;sh.Fill.Transparency=0;
            sh.Line.Visible=0;
            if(Number(sh.HasTextFrame)===-1)sh.TextFrame.TextRange.Text="";
            best(()=>{sh.Shadow.Visible=0});best(()=>{sh.ThreeD.Visible=0});
            best(()=>{sh.Glow.Radius=0});best(()=>{sh.SoftEdge.Radius=0});best(()=>{sh.Reflection.Type=0});
            clone.Export(mask,"PNG",g.iw,g.ih);
        }
        return {background:readPng(t.fs,bg),...(needsMask?{mask:readPng(t.fs,mask)}:{})};
    }finally{
        if(clone)best(()=>clone.Delete());
        if(maybe(()=>c.win.View.Slide.SlideID)!==c.slide.SlideID)best(()=>c.win.View.GotoSlide(c.slide.SlideIndex));
        restoreSelection(c,chosen);
    }
}

// A long editor session can span an in-place photo replacement or a change
// to a path. Compare fresh exports, ignoring ancillary PNG metadata (e.g. time).
function sameRaster(a,b){
    if(a===b)return true;
    if(!a||!b)return false;
    function chunks(str){
        const s=atob(str), rows=[];
        if(s.slice(0,8)!=="\x89PNG\r\n\x1a\n")return null;
        for(let i=8;i+12<=s.length;){
            const n=((s.charCodeAt(i)*256+s.charCodeAt(i+1))*256+s.charCodeAt(i+2))*256+s.charCodeAt(i+3);
            const type=s.slice(i+4,i+8);
            if(i+12+n>s.length)return null;
            if(["IHDR","PLTE","tRNS","IDAT"].includes(type))rows.push(s.slice(i+4,i+8+n));
            if(type==="IEND")return rows;
            i+=n+12;
        }
        return null;
    }
    const x=chunks(a),y=chunks(b);
    return !!x&&!!y&&x.length===y.length&&x.every((chunk,i)=>chunk===y[i]);
}
function ensureCanRegroup(c){
    // Group/Ungroup can invalidate an existing timeline target. A static refill
    // never calls this path and never drops an animation to perform a refresh.
    const ids=new Set([c.id,c.sh.Id,c.mat?.Id,c.legacy?.Id].filter(x=>x!=null));
    const timeline=c.slide.TimeLine;
    const sequences=[timeline.MainSequence];
    const extra=timeline.InteractiveSequences;
    if(extra)sequences.push(...list(extra));
    for(const seq of sequences){
        if(!Number.isInteger(Number(seq.Count)))throw Error("无法核验动画目标，已保留原对象。");
        for(const fx of list(seq)){
            if(ids.has(fx.Shape.Id)||ids.has(maybe(()=>fx.Timing.TriggerShape.Id)))
                throw Error("组合或拆组会影响已有动画，请先在动画窗格处理相关效果。静态换图无需拆组。");
        }
    }
}
function home(c,group){return c.slide.SlideID+":"+group.Id}
function markGroup(c,group,uid){
    identify(group,"GROUP",uid);
    writeTags(group,{[HOME]:home(c,group)});
}
function publishSource(source,initial,uid,meta){
    identify(source,"SOURCE",uid);
    if(!initial.tags[MODE])writeTags(source,{[FILL]:initial.fill,[LINE]:initial.line});
    writeTags(source,{[PRESET]:meta.preset,[MODE]:meta.mode,
        [MATOPT]:MATERIALS.includes(meta.preset)?serializeMaterial(meta.options):""});
    source.Fill.Visible=0;source.Line.Visible=0;
}
function sourceBackup(sh){
    return {fill:sh.Fill.Visible,line:sh.Line.Visible,tags:saveTags(sh,SOURCE_TAGS)};
}
function restoreSource(sh,initial){
    sh.Fill.Visible=initial.fill;
    sh.Line.Visible=initial.line;
    writeTags(sh,initial.tags);
}
function inPlace(c,path,uid,meta){
    const old=sourceBackup(c.sh), material=saveTags(c.mat,IDENT), group=saveTags(c.group,[...IDENT,HOME]);
    try{
        publishSource(c.sh,old,uid,meta);
        identify(c.mat,"MATERIAL",uid);
        markGroup(c,c.group,uid);
        groupMembers(c.group);
        // Write the new fill last. No ungrouping, ID replacement or animation changes.
        c.mat.Fill.UserPicture(path);
    }catch(e){
        best(()=>restoreSource(c.sh,old));
        best(()=>writeTags(c.mat,material));
        best(()=>writeTags(c.group,group));
        throw e;
    }
    return c.group;
}
function createLayer(c,path,still,uid){
    const {Left:x,Top:y,Width:w,Height:h}=c.target;
    const shapes=c.slide.Shapes;
    const mat=still?shapes.AddShape(1,x,y,w,h):shapes.AddPicture(path,0,-1,x,y,w,h);
    try{
        if(still){
            mat.Line.Visible=0;mat.Fill.Visible=-1;mat.Fill.Transparency=0;
            mat.Fill.UserPicture(path);
        }
        identify(mat,"MATERIAL",uid);
        best(()=>{mat.Name="琉璃 · 材质 "+uid.slice(0,8)});
        return mat;
    }catch(e){best(()=>mat.Delete());throw e}
}
function placeBehind(c,upper,lower){
    let steps=Number(c.slide.Shapes.Count)+1;
    while(lower.ZOrderPosition>upper.ZOrderPosition&&steps-->0)lower.ZOrder(3);
    if(Number(upper.ZOrderPosition)-Number(lower.ZOrderPosition)!==1)throw Error("无法将材质放在内容下方。");
}
function pack(c,sh,mat,uid){
    const shapes=c.slide.Shapes, z=Number(mat.ZOrderPosition), count=shapes.Count;
    if(z+1!==Number(sh.ZOrderPosition)||shapes.Item(z).Id!==mat.Id||shapes.Item(z+1).Id!==sh.Id)
        throw Error("形状层序已变化。");
    const range=shapes.Range([z,z+1]);
    if(Number(range.Count)!==2||!list(range).every(s=>s.Id===sh.Id||s.Id===mat.Id))throw Error("无法定位组合成员。");
    // Some host builds omit the returned Shape even after a mutation. The
    // postcondition is a new top-level group at the exact requested position.
    let returned, failure;
    try{returned=range.Group()}catch(e){failure=e}
    if(shapes.Count!==count-1)throw failure||Error("该版本未成功创建原生组合。");
    const group=shapes.Item(z);
    if(Number(group.Type)!==6)throw Error("组合结果异常，请立即撤销。");
    try{
        if(failure)throw failure;
        if(returned&&returned.Id!==group.Id)throw Error("组合返回对象不一致。");
        markGroup(c,group,uid);
        const check=groupMembers(group);
        if(check.uid!==uid||Number(group.ZOrderPosition)!==z)throw Error("组合后层序异常。");
        best(()=>{group.Name="琉璃 · "+uid.slice(0,8)});
        return group;
    }catch(e){
        // A failed tag write must not leave an unrecognised finished group.
        unpack(c,group);
        throw e;
    }
}
function unpack(c,group){
    const shapes=c.slide.Shapes, count=Number(shapes.Count), z=Number(group.ZOrderPosition);
    if(shapes.Item(z).Id!==group.Id)throw Error(damaged);
    const uid=instance(group.GroupItems.Item(1));
    let failure;
    try{
        if(typeof group.Ungroup==="function")group.Ungroup();
        else shapes.Range([z]).Ungroup();
    }catch(e){failure=e}
    // Reread the slide. An empty return value and a no-op must be distinguished
    // before removing any object, especially if a stale range was returned.
    if(Number(shapes.Count)!==count+1)throw failure||Error("宿主没有完成拆组，已保留原对象。");
    const mat=shapes.Item(z),sh=shapes.Item(z+1);
    if(role(sh)!=="SOURCE"||role(mat)!=="MATERIAL"||instance(sh)!==uid||instance(mat)!==uid)
        throw Error("拆组后图层异常，请立即撤销。");
    return {sh,mat};
}
function rebuild(c,path,uid,meta){
    ensureCanRegroup(c);
    const old=sourceBackup(c.sh);
    const prevName=c.group?.Name;
    const newMat=createLayer(c,path,meta.mode==="static",uid);
    let source=c.sh,oldMat=c.legacy,group;
    try{
        // Create and validate the incoming layer before touching the existing group.
        if(c.group)({sh:source,mat:oldMat}=unpack(c,c.group));
        placeBehind(c,source,newMat);
        publishSource(source,old,uid,meta);
        group=pack(c,source,newMat,uid);
        if(prevName)best(()=>{group.Name=prevName});
        // Only a fully validated replacement may take ownership of the old layer.
        if(oldMat)oldMat.Delete();
        return group;
    }catch(e){
        let discard=newMat;
        if(group)({sh:source,mat:discard}=unpack(c,group));
        best(()=>discard.Delete());
        best(()=>restoreSource(source,old));
        if(c.group&&oldMat){
            try{
                const restored=pack(c,source,oldMat,c.uid);
                if(prevName)best(()=>{restored.Name=prevName});
                best(()=>restored.Select());
            }catch(rollback){
                throw Error("宿主未能恢复原组合，请立即撤销。"+rollback.message);
            }
        }else best(()=>source.Select());
        throw e;
    }
}
function removeGlass(){
    const c=selection();
    if(!tag(c.sh,MODE))return;
    const old=sourceBackup(c.sh), original=[old.tags[FILL],old.tags[LINE]];
    if(!original.every(v=>["0","-1"].includes(v)))throw Error("无法核对原始外观，请先保留当前对象。");
    const prevName=c.group?.Name;
    if(c.group||c.legacy)ensureCanRegroup(c);
    startUndo(c);
    const {sh,mat}=c.group?unpack(c,c.group):{sh:c.sh,mat:c.legacy};
    try{
        sh.Fill.Visible=Number(original[0]);sh.Line.Visible=Number(original[1]);
        writeTags(sh,Object.fromEntries(SOURCE_TAGS.map(k=>[k,""])));
        if(mat)mat.Delete();
    }catch(e){
        best(()=>restoreSource(sh,old));
        if(c.group){
            const restored=pack(c,sh,mat,c.uid);
            if(prevName)best(()=>{restored.Name=prevName});
            best(()=>restored.Select());
        }
        throw e;
    }
    best(()=>sh.Select());
}

async function post(cfg,data){
    const result=await fetch(cfg.url,{method:"POST",
        headers:{"Content-Type":"application/json","X-Glass-Token":cfg.token},body:JSON.stringify(data)});
    const value=await result.json();
    if(!result.ok)throw Error(value.error||"渲染失败。");
    return value;
}
async function cancelStudio(){
    const session=editor;
    if(!session)return;
    session.cancelled=true;
    if(session.wake)session.wake();
    await post(session.cfg,{mode:"cancel",editor:session.id});
}
async function edit(cfg,data){
    const start=await post(cfg,data);
    if(!start.editor)throw Error("材质面板启动失败，请核对渲染服务版本。");
    const session=editor={cfg,id:start.editor,url:start.url,cancelled:false};
    try{
        const deadline=Date.now()+900000;
        while(Date.now()<deadline){
            await new Promise(resolve=>{
                const id=root.setTimeout(resolve,600);
                session.wake=()=>{root.clearTimeout(id);resolve()};
            });
            if(session.cancelled)return null;
            if(Date.now()>=deadline)break;
            const reply=await post(cfg,{mode:"poll",editor:session.id});
            if(session.cancelled||reply.status==="cancelled")return null;
            if(Date.now()>=deadline)break;
            if(reply.status==="waiting")continue;
            if(reply.status!=="applied"||!MATERIALS.includes(reply.preset)||
                ![undefined,"static","fusion"].includes(reply.mode))throw Error("材质面板响应异常。");
            serializeMaterial(reply.options);
            return reply;
        }
        await cancelStudio();
        throw Error("材质面板已超时，请重新打开。");
    }finally{editor=null}
}
async function renderOne(c,meta,cfg,{single=true,focus=true,watcher=null,recheck=false}={}){
    const {preset,mode}=meta, optical=MATERIALS.includes(preset);
    const moving=mode==="flow"||mode==="fusion", studio=mode==="editor";
    if(!["static","flow","fusion","editor"].includes(mode)||!PRESETS.includes(preset)||(!optical&&(studio||mode==="fusion")))throw Error("无效材质。");
    if(optical)serializeMaterial(meta.options);
    if(!optical&&(Number(c.sh.Type)===5||(Number(c.sh.Type)===1&&![1,5].includes(Number(c.sh.AutoShapeType)))))
        throw Error("请使用琉璃材质库渲染该轮廓。");
    const frames=moving?Math.round((meta.options.period??options.loop)*12):0;
    const g=geometry(c,moving,frames), before=signature(c), t=temporary(c);
    try{
        const snapshot=capture(c,t,g,optical&&Number(c.sh.Type)!==17);
        const opt=optical?{...meta.options}:{strength:options.strength};
        if(!optical)for(const key of ["radius","blur","tint"])if(options[key]!==null)opt[key]=options[key];
        if(moving){
            opt.fps=12;
            opt.frames=Math.max(8,Math.min(frames,Math.floor(24000000/(g.rect[2]*g.rect[3]))));
        }
        const req={mode,preset,rect:g.rect,options:opt,...snapshot};
        if(studio){
            req.loop=options.loop;
            req.initialMode=tag(c.sh,MODE).toLowerCase()==="fusion"?"fusion":"static";
        }
        const result=studio?await edit(cfg,req):await post(cfg,req);
        if(!result||(watcher!==null&&autoTimer!==watcher))return null;
        const live=resolveLive(c,single);
        if(signature(live)!==before||JSON.stringify(geometry(live,moving,frames))!==JSON.stringify(g))throw Error(stale);
        if(studio||recheck){
            const check=temporary(live);
            try{
                const current=capture(live,check,g,!!snapshot.mask);
                if(!sameRaster(snapshot.background,current.background)||!sameRaster(snapshot.mask,current.mask))
                    throw Error(stale);
            }finally{cleanTemporary(check)}
        }
        if(studio){
            meta={preset:result.preset,options:result.options,mode:result.mode||"static"};
            if(meta.mode==="fusion"){
                // The panel returns settings only. Re-export at GIF resolution,
                // then commit only after the normal render checks succeed.
                return renderOne(live,meta,cfg,{single,focus,watcher,recheck:true});
            }
        }
        if(!result.asset||result.suffix!==(moving?".gif":".png"))throw Error("未收到有效渲染结果。");
        const path=t.dir+t.sep+"glass"+result.suffix;
        t.fs.writeAsBinaryString(path,atob(result.asset));
        if(!t.fs.Exists(path))throw Error("生成图片未写入。");
        const uid=prepareId(live);
        startUndo(live);
        const refill=live.group&&!moving&&Number(live.mat.Type)===1;
        const group=refill?inPlace(live,path,uid,meta):rebuild(live,path,uid,meta);
        if(focus)best(()=>group.Select());
        best(()=>remember(live,group,result.bounds,g));
        return group;
    }finally{cleanTemporary(t)}
}
async function lock(fn){
    if(busy)throw Error("正在渲染，如需退出编辑器请点击“取消编辑”。");
    busy=true;
    try{return await fn()}finally{busy=false}
}
function apply(preset,flow,materialOptions={}){
    const settings={preset,options:materialOptions,mode:flow?"flow":"static"};
    if(maybe(()=>selectedShapes(page()).length,0)>1)return batch(false,false,settings);
    return applyMeta(settings);
}
function applyMeta(meta){
    return lock(async()=>{
        const c=selection();
        const cfg=await config();
        return renderOne(resolveLive(c,true),meta,cfg);
    });
}

// Refresh and style batches are ordered bottom-to-top. Resolve the ID again
// before each capture, because migration from two loose shapes changes indexes.
function pageTargets(p){
    return list(p.slide.Shapes).filter(s=>role(s)==="GROUP"||(!role(s)&&tag(s,MODE)));
}
function batch(paste=false,wholePage=true,fixed=null){
    return lock(async()=>{
        if(paste&&!clipboard)throw Error("请先选中一块玻璃并复制样式。");
        const p=page(), chosen=maybe(()=>selectedShapes(p),[]);
        const unique=new Map();
        for(const sh of wholePage?pageTargets(p):chosen){
            const target=context(p,sh);
            unique.set(target.id,target);
        }
        const targets=[...unique.values()].sort((a,b)=>a.z-b.z);
        // Reject an invalid refresh selection before changing any component.
        if(!fixed&&!paste)for(const target of targets)style(target);
        if(!targets.length)throw Error(wholePage?"本页没有可操作的玻璃组件。":"请先选择要套用样式的形状或组件。");
        const cfg=await config(), results=new Map();
        for(const target of targets){
            try{
                const live=resolveLive(target,false);
                const group=await renderOne(live,fixed??(paste?clipboard:style(live)),cfg,{single:false,focus:false});
                results.set(target.id,group);
            }catch(e){
                throw Error("已完成 "+results.size+"/"+targets.length+" 个组件。"+e.message+" 已暂停后续上层更新。");
            }
        }
        if(!wholePage)restoreSelection(p,[...results.values()]);
        return results.size;
    });
}

// Keep only lightweight in-memory observations for the current page. A stamp
// cannot identify all same-size image edits, so explicit refresh always rerenders.
let autoTimer=null, watchPage="", revision=0;
const observed=new Map(), painted=new Map();
function watchKey(p){return p.doc+"|"+p.slide.SlideID}
function watch(p){
    const key=watchKey(p);
    if(key!==watchPage){observed.clear();painted.clear();watchPage=key}
}
function remember(c,group,bounds,g){
    watch(c);
    const key=group.Id;
    const limits=Array.isArray(bounds)&&bounds.length===4&&bounds.every(Number.isFinite)
        &&bounds[0]<bounds[2]&&bounds[1]<bounds[3]
        ?bounds.map((v,i)=>v*(i%2?c.pres.PageSetup.SlideHeight/g.ih:c.pres.PageSetup.SlideWidth/g.iw)):null;
    painted.set(key,{bounds:limits,rev:++revision});
    if(autoTimer!==null){
        const live=context(c,group);
        observed.set(key,{saved:observation(live)});
    }
}
function touches(sh,b){
    if(!b||Number(sh.Rotation)||maybe(()=>sh.Shadow.Visible)||maybe(()=>sh.Glow.Radius)||
        maybe(()=>sh.SoftEdge.Radius)||maybe(()=>sh.Reflection.Type))return true;
    const x=Number(sh.Left),y=Number(sh.Top),w=Number(sh.Width),h=Number(sh.Height);
    const margin=2+Number(maybe(()=>sh.Line.Weight,0));
    return !(x+w+margin<b[0]||x-margin>b[2]||y+h+margin<b[1]||y-margin>b[3]);
}
function observation(c,rows=null){
    const bounds=painted.get(c.id)?.bounds;
    const lower=rows||list(c.slide.Shapes).map(s=>({shape:s,stamp:stamp(s)}));
    const inputs=lower.slice(0,c.z-1).filter(r=>touches(r.shape,bounds)).map(r=>[r.stamp,painted.get(r.shape.Id)?.rev]);
    return JSON.stringify([stamp(c.target),c.z,c.pres.PageSetup.SlideWidth,c.pres.PageSetup.SlideHeight,
        maybe(()=>c.slide.Background.Fill.ForeColor.RGB),maybe(()=>c.slide.FollowMasterBackground),
        maybe(()=>c.slide.DisplayMasterShapes),inputs]);
}
async function autoTick(){
    if(busy||autoTimer===null)return;
    const p=maybe(()=>page());
    if(!p||maybe(()=>p.app.SlideShowWindows.Count,0)>0||Number(maybe(()=>p.win.Selection.Type))===3)return;
    watch(p);
    const rows=list(p.slide.Shapes).map(shape=>({shape,stamp:stamp(shape)}));
    const ids=new Set(rows.map(r=>r.shape.Id));
    for(const map of [observed,painted])for(const id of map.keys())if(!ids.has(id))map.delete(id);
    for(const row of rows){
        const group=row.shape;
        if(role(group)!=="GROUP"||Number(group.Type)!==6)continue;
        const c=maybe(()=>context(p,group));
        if(!c||tag(c.sh,MODE).toLowerCase()!=="static"||Number(c.mat.Type)!==1)continue;
        const now=observation(c,rows), state=observed.get(c.id);
        if(!state){observed.set(c.id,{saved:now});continue}
        if(now===state.saved){state.pending=null;state.failed=null;continue}
        // Do not let an upper sheet capture an out-of-date lower sheet.
        if(now===state.failed)return;
        if(now!==state.pending){state.pending=now;return}
        const generation=autoTimer;
        await lock(async()=>{
            try{
                const cfg=await config(), live=resolveLive(c,false);
                if(autoTimer!==generation||observation(live)!==now)return;
                await renderOne(live,style(live),cfg,{single:false,focus:false,watcher:generation});
            }catch(e){
                state.failed=now;
                if(autoTimer===generation)report("已保留旧材质。"+e.message+" 请手动刷新本页。");
            }
        });
        return;
    }
}
function toggleAuto(){
    if(autoTimer!==null){
        root.clearInterval(autoTimer);autoTimer=null;observed.clear();
        report("已关闭自动刷新。");
        return;
    }
    watch(page());observed.clear();
    autoTimer=root.setInterval(()=>autoTick().catch(e=>{root.clearInterval(autoTimer);autoTimer=null;report(e)}),600);
    report("已开启当前编辑页静态玻璃的停稳刷新。替换同尺寸图片、改母版后请使用刷新本页。");
    return autoTick();
}
function readable(){
    const c=selection(), meta=opticalStyle(c), opts={...meta.options};
    if(opts.readable)opts.readable=0;
    else{
        const text=maybe(()=>c.sh.TextFrame.TextRange);
        if(!text||!String(text.Text||"").trim())throw Error("请选中带文字的形状或玻璃组件。");
        const first=String(text.Text).search(/\S/)+1;
        const rgb=Number(maybe(()=>text.Characters(first,1).Font.Color.RGB,maybe(()=>text.Font.Color.RGB,-1)));
        if(rgb<0||!Number.isFinite(rgb)){
            const value=root.prompt("首字颜色不可用。输入 1 为深色字加浅衬，2 为浅色字加深衬。","1");
            if(value===null)return;
            if(value!=="1"&&value!=="2")throw Error("请输入 1 或 2。");
            opts.readable=Number(value);
        }else{
            const luma=.2126*(rgb&255)+.7152*((rgb>>8)&255)+.0722*((rgb>>16)&255);
            opts.readable=luma<128?1:2;
        }
    }
    return applyMeta({...meta,options:opts,mode:meta.mode||"static"});
}
function native(kind){
    if(busy)throw Error("正在渲染，请稍候。");
    const c=selection();
    if(!c.group&&!c.legacy)throw Error("请先应用玻璃材质。");
    const seq=c.slide.TimeLine.MainSequence, effects=[];
    startUndo(c);
    try{
        for(const sh of c.group?[c.group]:[c.legacy,c.sh]){
            const effect=seq.AddEffect(sh,kind,0,effects.length?2:1,-1);
            effects.push(effect);
            effect.Timing.Duration=options.duration;
            if(kind===59){
                effect.Timing.AutoReverse=-1;
                for(const b of list(effect.Behaviors)){
                    if(Number(b.Type)===3){
                        b.ScaleEffect.FromX=100;b.ScaleEffect.FromY=100;
                        b.ScaleEffect.ToX=106;b.ScaleEffect.ToY=106;
                    }
                }
            }
        }
    }catch(e){for(const fx of effects.reverse())best(()=>fx.Delete());throw e}
}
function run(fn){try{return Promise.resolve(fn()).catch(report)}catch(e){report(e)}}
root.LGClear=()=>run(()=>apply("clear",false));
root.LGFrost=()=>run(()=>apply("frost",false));
root.LGBlue=()=>run(()=>apply("blue",false));
root.LGFlow=()=>run(()=>apply("clear",true));
root.LGCrystal=()=>run(()=>apply("crystal",false));
for(const preset of MATERIALS){
    const code=preset[0].toUpperCase()+preset.slice(1);
    root["LGQuick"+code]=()=>run(()=>apply(preset,false));
}
root.LGMaterial=()=>run(()=>{
    const c=selection();
    const preset=root.prompt("材质：crystal 水晶 / thin 薄玻璃 / thick 厚玻璃 / diamond 高折射 / amber 琥珀 / jade 翡翠 / amethyst 紫晶 / aquamarine 海蓝 / rose 玫瑰 / aurora 极光 / smoke 烟晶 / satin 磨砂",MATERIALS.includes(tag(c.sh,PRESET).toLowerCase())?tag(c.sh,PRESET).toLowerCase():"crystal");
    if(preset===null)return;
    if(!MATERIALS.includes(preset))throw Error("未知材质。");
    const prior=tag(c.sh,PRESET).toLowerCase()===preset?JSON.stringify(readMaterial(tag(c.sh,MATOPT))):"";
    const value=root.prompt("输入 JSON 参数（留 {} 使用预设）：thickness 厚度 0.05–3，ior 折射率 1–2.4，bevel 倒角 0.035–0.5，roughness 粗糙度 0–1，color/color2 色彩 #RRGGBB，density 吸收 0–2，dispersion 色散 0–0.04，reflection 反射 0–1.5，radius 文本框圆角 0–0.5，localbevel 局部倒角、smooth 平滑和 profile 折射曲线均为 0–1，light 光向 0–360，rimpx 边缘像素 0–512，readable 衬底 0/1/2。动画 rest 首尾停留 0–0.25、apart 分开停留 0–0.35、bridge 融合桥宽 0–0.5、gap 分离间隙 0.02–0.4、period 周期 1–4 秒。",prior||"{}");
    if(value===null)return;
    const opts=JSON.parse(value);
    if(!opts||typeof opts!=="object"||Array.isArray(opts))throw Error("请输入 JSON 对象。");
    return apply(preset,false,opts);
});

root.LGStudio=()=>run(()=>{
    if(editor){
        const url=new URL(editor.url);
        if(url.protocol!=="http:"||url.hostname!=="127.0.0.1"||url.username||url.password)
            throw Error("本机编辑器地址无效，请取消后重试。");
        root.prompt("编辑器已在运行。如浏览器未自动打开，请复制此地址在本机浏览器打开。",url.href);
        return;
    }
    return applyMeta({...opticalStyle(selection()),mode:"editor"});
});
root.LGCancelStudio=()=>run(cancelStudio);
root.LGFusion=()=>run(()=>applyMeta({...opticalStyle(selection()),mode:"fusion"}));
root.LGReadable=()=>run(readable);
root.LGRefresh=()=>run(()=>selectedShapes(page()).length>1
    ?batch(false,false):applyMeta(style(selection())));
root.LGRefreshPage=()=>run(()=>batch());
root.LGAutoRefresh=()=>run(toggleAuto);
root.LGCopyStyle=()=>run(()=>{clipboard=style(selection());report("已复制 "+clipboard.preset+" 样式。")});
root.LGPasteStyle=()=>run(()=>batch(true,false));
root.LGStylePage=()=>run(()=>batch(true,true));
root.LGRemove=()=>run(()=>lock(removeGlass));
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

if(typeof module!=="undefined")module.exports={
    geometry,owned,selection,apply,native,serializeMaterial,readMaterial,
    context,groupMembers,signature,autoTick,applyMeta,batch,removeGlass
};
})(typeof window!=="undefined"?window:globalThis);

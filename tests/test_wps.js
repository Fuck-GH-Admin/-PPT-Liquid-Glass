/* Real adapter logic with a simulated WPS host. No installed desktop required. */
"use strict";
const assert=require("node:assert/strict");
const fs=require("node:fs");
const {mock}=require("./wps_mock");
const {apply,native,selection,serializeMaterial,readMaterial,groupMembers,autoTick,batch,removeGlass}=require("../wps/main.js");
const ok=data=>({ok:true,json:async()=>data});
const clean=m=>{assert.equal(m.clones,0);assert.equal(m.files.size,0)};
const props={thickness:1.2,ior:1.55,color:"#54BB9A"};
const value=(s,k)=>s.Tags.Item("LG_"+k);
const opts=s=>readMaterial(value(s,"MATERIAL_OPTIONS"));
function checkGroup(g,source,moving=false){
    const {mat,sh,uid}=groupMembers(g);
    assert.equal(sh,source);
    assert.match(uid,/^[0-9A-F]{32}$/);
    assert.equal(mat.Type,moving?13:1);
    assert.equal(g.Type,6);assert.equal(g.GroupItems.Count,2);
    assert.equal(g.GroupItems.Item(1),mat);assert.equal(g.GroupItems.Item(2),sh);
    assert.deepEqual([g,mat,sh].map(s=>value(s,"ROLE")),["GROUP","MATERIAL","SOURCE"]);
    for(const obj of [g,mat,sh]){
        assert.equal(value(obj,"INSTANCE"),uid);
        assert.equal(value(obj,"VERSION"),"1");
    }
    assert.equal(sh.Fill.Visible,0);assert.equal(sh.Line.Visible,0);
    return mat;
}
async function staticLifecycle(){
    const m=mock(),{sh,s}=m;
    const top=s.add(17,200,30,150,40);
    sh.Line.Visible=0;
    const g=await apply("clear",false), mat=checkGroup(g,sh);
    assert.equal(s.Shapes.Count,3);assert.equal(s.Shapes.Item(3),top);
    assert.equal(s.Shapes.Item(2),g);assert.equal(m.selected[0],g);
    sh.TextFrame.TextRange.Text="editable";sh.Select();
    assert.equal(selection().target,g);
    assert.equal(await apply("amber",false,props),g);
    assert.equal(value(sh,"MATERIAL_OPTIONS"),"thickness=1.2;ior=1.55;color=#54bb9a");
    assert.equal(checkGroup(g,sh),mat);assert.equal(mat.file,"asset 2");
    mat.Select();g.Left+=40;g.Width+=30;
    await LGRefresh();
    assert.equal(mat.file,"asset 3");assert.equal(m.calls[2].rect[0],350);
    assert.equal(m.calls[2].rect[2],825);
    assert.equal(sh.TextFrame.TextRange.Text,"editable");
    await LGRemove();assert.equal(s.Shapes.Count,3);assert.equal(s.Shapes.Item(2),sh);
    assert.equal(sh.Fill.Visible,-1);assert.equal(sh.Line.Visible,0);assert.equal(sh.Tags.map.size,0);
    assert.deepEqual(m.alerts,[]);clean(m);
}
async function liquidPreset(){
    const m=mock(),{s,sh,calls,alerts}=m;
    await LGLiquid();
    const g=s.Shapes.Item(2),mat=checkGroup(g,sh);
    assert.equal(value(sh,"PRESET"),"liquid");
    assert.deepEqual(opts(sh),{});
    g.Rotation=18;await LGRefresh();
    assert.equal(calls.at(-1).preset,"liquid");assert.equal(calls.at(-1).rotation,18);
    assert.equal(checkGroup(g,sh),mat);
    g.Rotation=0;
    await LGQuickCrystal();await LGRefresh();await LGReadable();
    assert.equal(value(sh,"PRESET"),"crystal");
    assert.equal(opts(sh).readable,1);
    await LGQuickLiquid();await LGCopyStyle();
    assert.match(alerts.pop(),/已复制“液态玻璃”样式/);
    const other=s.add(17,436,100,300,150);
    other.Select();await LGPasteStyle();
    assert.equal(value(other,"PRESET"),"liquid");
    assert.deepEqual(opts(other),{});
    assert.equal(sh.TextFrame.TextRange.Text,"original");
    assert.deepEqual(alerts,[]);clean(m);
}
async function opticalDefaults(){
    const m=mock(),{s,sh,calls,alerts,faults}=m;
    faults.fetch=d=>d.mode==="editor"?ok({editor:"123",url:"http://127.0.0.1/"}):ok({status:"cancelled"});
    await LGStudio();
    assert.equal(calls[0].preset,"liquid");assert.equal(s.Shapes.Item(2),sh);
    delete faults.fetch;
    const prompt=global.prompt,defaults=[];
    try{
        global.prompt=(_,value)=>{defaults.push(value);return value};
        await LGMaterial();
    }finally{global.prompt=prompt}
    assert.deepEqual(defaults,["liquid","{}"]);assert.equal(value(sh,"PRESET"),"liquid");
    await LGClear();await LGReadable();
    assert.equal(value(sh,"PRESET"),"liquid");assert.equal(opts(sh).readable,1);
    await LGRemove();sh.Select();await LGFusion();
    assert.equal(value(sh,"PRESET"),"liquid");assert.equal(value(sh,"MODE"),"fusion");
    checkGroup(s.Shapes.Item(2),sh,true);
    assert.deepEqual(alerts,[]);clean(m);
}
async function animation(){
    const m=mock(),{s,sh}=m;
    const flow=await apply("blue",true);
    checkGroup(flow,sh,true);assert.equal(value(sh,"MODE"),"flow");
    const g=await apply("crystal",false);
    const mat=checkGroup(g,sh);
    mat.Select();
    native(48);
    assert.deepEqual(m.effects.map(e=>[e.Shape.Id,e.kind,e.trigger]),[[g.Id,48,1]]);
    assert.equal(await apply("amber",false),g);assert.equal(checkGroup(g,sh),mat);
    await assert.rejects(()=>apply("blue",true),/动画/);
    assert.throws(()=>removeGlass(),/动画/);
    assert.equal(s.Shapes.Item(2),g);checkGroup(g,sh);
    m.effects[0].Delete();
    await LGRemove();sh.Type=5;
    await apply("aurora",false,{color:"#c7a0e5",smooth:.6});
    assert.equal(m.maskExports,1);assert.equal(sh.TextFrame.TextRange.Text,"original");
    await LGFusion();
    const fused=s.Shapes.Item(2);checkGroup(fused,sh,true);
    assert.equal(value(sh,"MODE"),"fusion");
    assert.equal(m.calls.at(-1).mode,"fusion");
    assert.equal(m.calls.at(-1).mask,btoa("\x89test MASK"));
    assert.equal(m.calls.at(-1).options.smooth,.6);
    assert.equal(m.calls.at(-1).options.fps,12);
    await LGRefresh();
    assert.equal(m.calls.at(-1).mode,"fusion");assert.equal(m.maskExports,3);
    assert.equal(sh.Fill.ForeColor.RGB,1);assert.equal(sh.TextFrame.TextRange.Text,"original");
    await LGCrystal();checkGroup(s.Shapes.Item(2),sh);
    assert.equal(s.Shapes.Count,2);assert.deepEqual(m.alerts,[]);clean(m);
}
async function legacy(){
    const m=mock({arrayBuffer:false,returnsSlideRange:false}),{s,sh}=m;
    const layer=s.add(13,100,100,300,150);layer.ZOrder(3);
    layer.Tags.Add("LG_OWNER",String(sh.Id));
    sh.Tags.Add("LG_MODE","STATIC");sh.Tags.Add("LG_PRESET","BLUE");
    sh.Tags.Add("LG_ORIGINAL_FILL_VISIBLE","-1");sh.Tags.Add("LG_ORIGINAL_LINE_VISIBLE","-1");
    sh.Fill.Visible=0;sh.Line.Visible=0;
    layer.Tags.Delete("LG_OWNER");
    assert.throws(selection,/归属/);
    layer.Tags.Add("LG_OWNER",String(sh.Id));
    await LGRefresh();
    assert.equal(m.calls[0].preset,"blue");assert.deepEqual(m.snapshots[0],[13]);
    assert.equal(s.Shapes.Count,2);checkGroup(s.Shapes.Item(2),sh);
    await LGRemove();assert.equal(sh.Fill.Visible,-1);assert.equal(sh.Line.Visible,-1);
    assert.deepEqual(m.alerts,[]);clean(m);
}
async function damage(){
    const m=mock(),{s,sh}=m;
    const g=await apply("clear",false),mat=checkGroup(g,sh);
    const copy=s.paste(g);copy.Select();
    const uid=value(g,"INSTANCE");assert.equal(value(copy,"INSTANCE"),uid);
    await LGRefresh();
    assert.notEqual(groupMembers(copy).uid,uid);assert.equal(groupMembers(g).uid,uid);
    assert.equal(mat.file,"asset 1");assert.equal(copy.GroupItems.Item(1).file,"asset 2");
    const child=copy.members.pop();
    assert.throws(selection,/拆散/);assert.throws(removeGlass,/拆散/);
    copy.members.push(child);
    copy.members.reverse();assert.throws(selection,/拆散/);copy.members.reverse();
    child.Tags.Add("LG_INSTANCE","BAD");assert.throws(selection,/拆散/);
    g.Ungroup();sh.Select();
    await assert.rejects(()=>apply("clear",false),/拆散/);
    mat.Select();assert.throws(removeGlass,/拆散/);
    assert.equal(s.Shapes.Count,4);assert.equal(m.calls.length,2);clean(m);
}
async function failures(){
    const m=mock(),{s,sh,faults}=m;
    faults.fetch=()=>({ok:false,json:async()=>({error:"mock render failed"})});
    await assert.rejects(()=>apply("clear",false),/mock render failed/);
    delete faults.fetch;
    for(const key of ["group","fakeGroup","fill"]){
        faults[key]=1;
        await assert.rejects(()=>apply("crystal",false));
        delete faults[key];
        assert.equal(s.Shapes.Count,2);assert.equal(sh.Tags.map.size,0);
        assert.equal(sh.Fill.Visible,-1);clean(m);
    }
    faults.missingResult=true;
    const g=await apply("jade",false),mat=checkGroup(g,sh);
    const asset=mat.file;
    faults.fill=1;
    await assert.rejects(()=>apply("rose",false),/fill failed/);
    assert.equal(value(sh,"PRESET"),"jade");assert.equal(mat.file,asset);
    delete faults.fill;
    faults.noUnpack=true;
    assert.throws(removeGlass,/没有完成拆组/);
    assert.equal(checkGroup(g,sh),mat);assert.equal(s.Shapes.Count,2);
    delete faults.noUnpack;
    faults.ungroup=1;
    await assert.rejects(()=>apply("blue",true),/ungroup failed/);
    assert.equal(checkGroup(g,sh),mat);assert.equal(s.Shapes.Count,2);
    delete faults.ungroup;
    faults.group=1;
    await assert.rejects(()=>apply("blue",true),/group failed/);
    assert.equal(s.Shapes.Count,2);assert.equal(checkGroup(s.Shapes.Item(2),sh),mat);
    assert.equal(value(sh,"PRESET"),"jade");assert.equal(mat.file,asset);
    faults.delete=mat;
    assert.throws(removeGlass,/delete failed/);assert.equal(s.Shapes.Count,2);
    assert.equal(checkGroup(s.Shapes.Item(2),sh),mat);
    delete faults.delete;
    faults.fetch=d=>{m.bg.Left++;return ok({asset:btoa("stale"),suffix:".png"})};
    await assert.rejects(()=>apply("clear",false),/改变/);
    assert.equal(mat.file,asset);clean(m);
}
async function multiPreset(){
    const m=mock(),{s,sh}=m;
    const b=s.add(17,310,100,220,300);
    b.Select();sh.Select(0);
    await LGQuickJade();
    assert.deepEqual(m.alerts,[]);
    assert.deepEqual(m.calls.map(d=>d.rect[0]),[250,775]);
    assert.equal(s.Shapes.Count,3);
    const g=s.Shapes.Item(2),h=s.Shapes.Item(3);
    const aMat=checkGroup(g,sh), bMat=checkGroup(h,b);
    assert.notEqual(value(g,"INSTANCE"),value(h,"INSTANCE"));
    assert.equal(value(sh,"PRESET"),"jade");
    assert.equal(value(b,"PRESET"),"jade");
    assert.deepEqual(m.selected,[g,h]);
    h.Select();g.Select(0);
    await LGRefresh();
    assert.deepEqual(m.snapshots[3],[13,"asset 3"]);
    assert.equal(checkGroup(g,sh),aMat);assert.equal(checkGroup(h,b),bMat);
    // Two selected members still represent one glass component.
    sh.Select();aMat.Select(0);
    await LGQuickAmber();assert.equal(m.calls.length,5);
    assert.equal(value(sh,"PRESET"),"amber");assert.equal(value(b,"PRESET"),"jade");
    const other=s.add(17,360,190,220,100);
    g.Select();other.Select(0);
    await LGRefresh();assert.equal(m.calls.length,5);
    assert.equal(m.alerts.length,1);clean(m);
}
async function styles(){
    const m=mock(),{s,sh}=m;
    const g=await apply("amber",false,props);
    const a=s.add(17,230,170,300,110), b=s.add(17,310,100,220,300);
    await LGCopyStyle();b.Select();a.Select(0);
    await LGPasteStyle();
    assert.equal(s.Shapes.Count,4);
    assert.deepEqual(m.calls.map(d=>d.rect[0]),[250,575,775]);
    assert.deepEqual(m.selected.map(s=>s.Id),[s.Shapes.Item(3).Id,s.Shapes.Item(4).Id]);
    for(const src of [a,b])assert.deepEqual(opts(src),opts(sh));
    assert.deepEqual(m.snapshots[2],[13,"asset 1","asset 2"]);
    await LGRefreshPage();
    assert.deepEqual(m.snapshots[5],[13,"asset 4","asset 5"]);
    b.Select();await LGCrystal();await LGCopyStyle();await LGStylePage();
    for(const src of [sh,a,b])assert.equal(value(src,"PRESET"),"crystal");
    g.Select();await LGReadable();assert.equal(opts(sh).readable,1);
    await LGReadable();assert.equal(opts(sh).readable,0);
    sh.TextFrame.TextRange.Text="  白色标题";
    sh.TextFrame.TextRange.Characters=i=>({Font:{Color:{RGB:i===3?0xffffff:0}}});
    await LGReadable();assert.equal(opts(sh).readable,2);
    sh.TextFrame.TextRange.Text="";
    await LGReadable();assert.equal(opts(sh).readable,0);
    await LGReadable();assert.match(m.alerts.at(-1),/带文字/);
    m.faults.fill=true;
    const n=m.calls.length;
    await assert.rejects(()=>batch(),/0\/3/);assert.equal(m.calls.length,n+1);
    assert.equal(s.Shapes.Count,4);clean(m);
}
async function studio(){
    const m=mock(),{s,sh,faults}=m;
    const g=await apply("amber",false,{ior:1.8}),mat=checkGroup(g,sh);
    let waiting=true;
    faults.fetch=d=>{
        if(d.mode==="editor"){
            assert.equal(d.options.frames,undefined);return ok({editor:"123",url:"http://127.0.0.1/"});
        }
        assert.equal(d.editor,"123");
        if(waiting){waiting=false;return ok({status:"waiting"})}
        return ok({status:"applied",asset:btoa("edited"),suffix:".png",preset:"jade",options:{profile:.3,localbevel:.6}});
    };
    const timeout=global.setTimeout;
    try{
        global.setTimeout=(fn,ms)=>{assert.equal(ms,600);return timeout(fn,0)};
        await LGStudio();
        assert.equal(mat.file,"edited");assert.equal(value(sh,"PRESET"),"jade");
        assert.equal(opts(sh).profile,.3);assert.equal(opts(sh).localbevel,.6);
        assert.deepEqual(m.calls.slice(1).map(r=>r.mode),["editor","poll","poll"]);
        const responder=faults.fetch;
        faults.fetch=d=>{if(d.mode==="poll")g.Left++;return responder(d)};
        await LGStudio();assert.match(m.alerts.at(-1),/改变/);
        faults.fetch=d=>{if(d.mode==="poll")faults.background="same size, different pixels";return responder(d)};
        await LGStudio();assert.equal(m.alerts.length,2);assert.match(m.alerts.at(-1),/改变/);
        delete faults.background;
        faults.fetch=d=>d.mode==="poll"?ok({status:"cancelled"}):responder(d);
        await LGStudio();assert.equal(m.alerts.length,2);
    }finally{global.setTimeout=timeout}
    const job=LGStudio();
    await new Promise(resolve=>setImmediate(resolve));
    let fallback;
    global.prompt=(_,address)=>{fallback=address;return null};
    await LGStudio();assert.equal(fallback,"http://127.0.0.1/");
    await LGCancelStudio();await job;
    assert.equal(m.calls.at(-1).mode,"cancel");assert.equal(s.Shapes.Item(2),g);
    assert.equal(m.alerts.length,2);clean(m);
}
async function studioFusion(){
    const m=mock(),{s,sh,faults,calls}=m;
    sh.Width=800;sh.Height=400;sh.Type=5;
    const original=await apply("crystal",false), old=checkGroup(original,sh);
    const settings={rest:.08,apart:.14,bridge:.3,gap:.2,period:4,light:72};
    let fault="preview",preview;
    faults.fetch=d=>{
        if(d.mode==="editor"){
            preview=d;
            return ok({editor:"456",url:"http://127.0.0.1/"});
        }
        if(d.mode==="poll"){
            if(fault==="preview")faults.background="replaced while editing";
            if(fault==="cancel")return ok({status:"cancelled"});
            return ok({status:"applied",mode:"fusion",preset:"amber",options:settings});
        }
        if(fault==="render")return {ok:false,json:async()=>({error:"fusion failed"})};
        if(fault==="stale")faults.background="replaced while rendering";
        return ok({asset:btoa("fusion result"),suffix:".gif"});
    };
    const timeout=global.setTimeout;
    try{
        global.setTimeout=(fn,ms)=>{assert.equal(ms,600);return timeout(fn,0)};
        for(const issue of ["preview","render","stale"]){
            fault=issue;await LGStudio();
            assert.match(m.alerts.at(-1),issue==="render"?/fusion failed/:/改变/);
            assert.equal(calls.at(-1).mode,issue==="preview"?"poll":"fusion");
            assert.equal(s.Shapes.Item(2),original);assert.equal(checkGroup(original,sh),old);
            assert.equal(value(sh,"PRESET"),"crystal");assert.equal(old.file,"asset 1");
            delete faults.background;clean(m);
        }
        fault=null;await LGStudio();
        assert.equal(m.alerts.length,3);
        assert.equal(preview.initialMode,"static");assert.equal(preview.loop,2);
        assert.equal(preview.options.frames,undefined);assert.equal(preview.options.loop,undefined);
        const request=calls.at(-1),[, ,w,h]=request.rect;
        assert.equal(request.mode,"fusion");assert.equal(request.mask,btoa("\x89test MASK"));
        assert.ok(w<preview.rect[2]);assert.ok(w*h*request.options.frames<=24000000);
        assert.deepEqual(request.options,{...settings,fps:12,frames:48});
        assert.equal(checkGroup(s.Shapes.Item(2),sh,true).file,"fusion result");
        assert.equal(value(sh,"MODE"),"fusion");assert.deepEqual(opts(sh),settings);
        fault="cancel";await LGStudio();
        assert.equal(preview.initialMode,"fusion");assert.deepEqual(preview.options,settings);
        await LGRefresh();assert.equal(calls.at(-1).options.frames,48);
        assert.equal(m.alerts.length,3);clean(m);
    }finally{global.setTimeout=timeout}
}
async function automatic(){
    const m=mock(),{s,sh}=m;
    const g=await apply("crystal",false);
    const a=s.add(17,240,120,180,150),b=s.add(17,690,30,100,100);
    a.Select();const upper=await apply("jade",false);
    b.Select();const far=await apply("rose",false);
    await LGAutoRefresh();
    try{
        g.Left+=20;await autoTick();g.Left+=20;await autoTick();
        assert.equal(m.calls.length,3);
        await autoTick();assert.equal(m.calls.length,4);assert.equal(m.calls.at(-1).preset,"crystal");
        await autoTick();await autoTick();assert.equal(m.calls.at(-1).preset,"jade");
        await autoTick();await autoTick();assert.equal(m.calls.length,5);
        assert.equal(m.selected[0],far);
        assert.equal(checkGroup(g,sh).file,"asset 4");assert.equal(checkGroup(upper,a).file,"asset 5");
        g.Left++;await autoTick();
        m.faults.fetch=async()=>{await LGAutoRefresh();return ok({asset:btoa("late"),suffix:".png"})};
        await autoTick();assert.equal(checkGroup(g,sh).file,"asset 4");
        assert.match(m.alerts.at(-1),/关闭/);
    }finally{if(!m.alerts.some(x=>x.includes("关闭")))await LGAutoRefresh()}
    clean(m);
}
async function nativePresets(){
    const m=mock(),{s,sh,effects,alerts,faults}=m;
    const g=await apply("crystal",false),mat=checkGroup(g,sh);
    const existing={Shape:g,EffectType:22,Timing:{TriggerType:4,TriggerShape:m.bg}};
    effects.push(existing);
    mat.Select();
    for(const [button,kind] of [[LGFade,10],[LGZoom,48],[LGAscend,39],[LGWipe,22],[LGExpand,50],[LGShimmer,59]]){
        await button();
        const fx=effects.at(-1);
        assert.equal(fx.EffectType,kind);assert.equal(fx.Shape,g);
        assert.equal(fx.Timing.Duration,.65);assert.equal(fx.Timing.TriggerDelayTime,0);
        assert.equal(fx.Timing.TriggerType,1);
        if(kind===22)assert.equal(fx.EffectParameters.Direction,2);
        if(kind===59){
            assert.equal(fx.Timing.AutoReverse,-1);
            assert.deepEqual(fx.Behaviors.Item(1).ScaleEffect,{FromX:100,FromY:100,ToX:104,ToY:104});
        }
    }
    assert.deepEqual(alerts,[]);assert.equal(effects.length,7);
    assert.equal(effects[0],existing);assert.equal(existing.Timing.TriggerShape,m.bg);
    await LGRefresh();assert.equal(s.Shapes.Item(2),g);assert.equal(checkGroup(g,sh),mat);
    const saved=effects.slice();
    const ignore=(object,key,value)=>Object.defineProperty(object,key,{get:()=>value,set(){}});
    for(const [button,simulate] of [
        [LGShimmer,e=>{e.Behaviors={Count:0}}],
        [LGShimmer,e=>ignore(e.Behaviors.Item(1).ScaleEffect,"ToY",150)],
        [LGShimmer,e=>ignore(e.Timing,"AutoReverse",0)],
        [LGWipe,e=>ignore(e.EffectParameters,"Direction",1)],
        [LGExpand,e=>{e.EffectType=10}],
        [LGZoom,e=>{e.Shape=mat}],
        [LGAscend,e=>{e.Timing.TriggerType=2}],
        [LGAscend,e=>ignore(e.Timing,"Duration",2)],
        [LGAscend,()=>{throw Error("host threw after append")}]
    ]){
        faults.animation=e=>{simulate(e);return e};
        const n=alerts.length;await button();
        assert.equal(alerts.length,n+1);assert.match(alerts.at(-1),/淡入/);
        assert.deepEqual(effects,saved);
    }
    faults.animation=()=>existing;await LGWipe();
    assert.deepEqual(effects,saved);assert.equal(existing.EffectParameters,undefined);
    assert.equal(existing.Timing.TriggerType,4);assert.equal(existing.Timing.TriggerShape,m.bg);
    clean(m);
}
async function outOfOrderHost(){
    // Simulate an old host that reports no Index on a preexisting effect
    // and inserts a new effect at the head despite an explicit append request.
    const m=mock(),{effects,alerts,faults}=m;
    const g=await apply("crystal",false);
    const old={Shape:g,EffectType:10,Timing:{TriggerType:1,Duration:1.2},
        Delete(){effects.splice(effects.indexOf(this),1)}};
    effects.push(old);
    faults.animation=(fx,all)=>{all.unshift(all.pop());return fx};
    await LGWipe();
    assert.match(alerts.at(-1),/撤销/);
    assert.equal(effects.at(-1),old);
    assert.equal(old.Timing.Duration,1.2);
    assert.equal(old.EffectParameters,undefined);
    clean(m);
}
async function cascade(){
    const m=mock(),{s,sh,effects,alerts,faults}=m;
    sh.Width=60;sh.Height=40;
    const first=await apply("crystal",false);
    await LGCascade();assert.match(alerts.at(-1),/至少两个/);assert.equal(effects.length,0);
    const cards=[first];
    for(const [x,y] of [[100,50],[100,50],[30,50],[240,95],[680,100],[310,80],
                         [540,80],[840,40],[225,80],[720,60],[610,80]]){
        const box=s.add(17,x,y,60,40);box.Select();
        if(x===840){await LGFusion();cards.push(s.Shapes.Item(s.Shapes.Count))}
        else cards.push(await apply("jade",false));
    }
    const existing={Shape:first,EffectType:10,Timing:{TriggerType:4,TriggerShape:m.bg}};
    effects.push(existing);
    const input=cards.slice().reverse();input[0].Select();
    for(const g of input.slice(1))g.Select(0);
    sh.Select(0); // Duplicate member of the first selected group.
    faults.animation=(fx,all)=>{
        if(all.length===5)Object.defineProperty(fx.Timing,"TriggerDelayTime",{get:()=>0,set(){}});
        return fx;
    };
    await LGCascade();assert.match(alerts.at(-1),/触发/);assert.deepEqual(effects,[existing]);
    delete faults.animation;
    await LGCascade();assert.equal(alerts.length,2);
    const indices=[3,1,2,0,9,4,6,7,11,5,10,8];
    assert.equal(effects.length,cards.length+1);
    for(let i=0;i<indices.length;i++){
        const fx=effects[i+1];
        assert.equal(fx.Shape,cards[indices[i]]);assert.equal(fx.EffectType,39);
        assert.equal(fx.Timing.TriggerType,i?2:1);
        assert.equal(fx.Timing.TriggerDelayTime,Math.min(.12*i,1.2));
        assert.equal(fx.Timing.Duration,.65);
    }
    assert.equal(effects[0],existing);assert.equal(existing.Timing.TriggerShape,m.bg);
    clean(m);
}
async function rotation(){
    const m=mock(),{sh,calls,faults}=m;
    sh.Type=5;sh.Rotation=25;
    await assert.rejects(()=>apply("crystal",false),/旋转/);
    sh.Rotation=0;
    const g=await apply("crystal",false), mat=checkGroup(g,sh);
    g.Rotation=30;
    await LGRefresh();
    assert.equal(calls.at(-1).rotation,30);assert.deepEqual(calls.at(-1).rect,calls[0].rect);
    assert.equal(calls.at(-1).mask,btoa("\x89test MASK"));
    assert.equal(g.Rotation,30);assert.equal(checkGroup(g,sh),mat);
    assert.equal(mat.file,"asset 2");assert.deepEqual(m.alerts,[]);
    await LGAutoRefresh();
    try{
        g.Rotation=-40;await autoTick();await autoTick();
        assert.equal(calls.at(-1).rotation,320);assert.equal(mat.file,"asset 3");
    }finally{await LGAutoRefresh()}
    g.Top=1;
    await assert.rejects(()=>apply("rose",false),/超出/);g.Top=100;
    sh.Rotation=10;await assert.rejects(()=>apply("jade",false),/旋转/);sh.Rotation=0;
    sh.Rotation=g.Rotation;
    await assert.rejects(()=>apply("jade",false),/子层已有单独旋转/);
    sh.Rotation=0;
    g.HorizontalFlip=-1;await assert.rejects(()=>apply("jade",false),/翻转/);g.HorizontalFlip=0;
    await LGFusion();assert.match(m.alerts.at(-1),/旋转/);
    assert.equal(calls.length,3);
    faults.fetch=()=>ok({asset:btoa("obsolete"),suffix:".png"});
    await assert.rejects(()=>apply("rose",false),/服务/);
    assert.equal(mat.file,"asset 3");
    delete faults.fetch;
    sh.Type=17;
    await apply("blue",false);assert.equal(calls.at(-1).rotation,320);
    assert.equal(checkGroup(g,sh),mat);
    await assert.rejects(()=>apply("blue",true),/旋转/);
    clean(m);
}
async function linked(){
    const m=mock(),{s,sh,win,alerts,calls}=m;
    const g=await apply("jade",false,{readable:2});
    const other=s.add(17,400,100,300,150);other.Select();
    const h=await apply("rose",false,{readable:1});
    g.Select();h.Select(0);await LGLinkStyle();
    const link=value(sh,"STYLE_ID");
    assert.match(link,/^[A-F0-9]{32}$/);
    assert.equal(value(other,"STYLE_ID"),link);assert.equal(value(other,"PRESET"),"rose");
    assert.equal(value(g,"STYLE_ID"),"");assert.equal(calls.length,2);
    g.Select();await LGCopyStyle();
    const otherSlide=m.addSlide(), remote=otherSlide.add(17,70,100,180,90);
    win.View.GotoSlide(2);remote.Select();await LGPasteStyle();
    assert.equal(value(remote,"STYLE_ID"),link);assert.equal(value(remote,"PRESET"),"jade");
    await LGQuickRose();assert.equal(opts(remote).readable,undefined);
    const far=otherSlide.Shapes.Item(1);far.Rotation=15;
    win.View.GotoSlide(1);g.Select();await apply("amber",false,{ior:1.7,readable:2});
    await LGSyncStyle();
    assert.match(alerts.at(-1),/已同步 3/);
    assert.equal(win.View.Slide,s);assert.equal(m.selected[0],g);
    for(const src of [sh,other,remote]){
        assert.equal(value(src,"PRESET"),"amber");assert.equal(opts(src).ior,1.7);
    }
    assert.deepEqual([sh,other,remote].map(src=>opts(src).readable),[2,1,undefined]);
    assert.equal(calls.at(-1).rotation,15);assert.equal(far.Rotation,15);
    await LGClear();const n=calls.length;
    await LGSyncStyle();assert.match(alerts.at(-1),/衬底/);
    assert.equal(calls.length,n);
    await LGQuickThin();h.Select();await LGUnlinkStyle();assert.equal(value(other,"STYLE_ID"),"");
    await LGLinkStyle();const separate=value(other,"STYLE_ID");
    g.Select(0);await LGLinkStyle();assert.match(alerts.at(-1),/多个/);
    assert.notEqual(separate,link);assert.equal(value(other,"STYLE_ID"),separate);
    g.Select();await LGSyncStyle();
    assert.match(alerts.at(-1),/已同步 2/);assert.equal(value(remote,"PRESET"),"thin");
    assert.equal(value(other,"PRESET"),"amber");
    const previous=groupMembers(g).mat.file;
    m.faults.fetch=()=>{win.View.GotoSlide(2);return ok({asset:btoa("wrong"),suffix:".png"})};
    await LGSyncStyle();
    assert.match(alerts.at(-1),/0\/2/);assert.equal(groupMembers(g).mat.file,previous);
    assert.equal(win.View.Slide,otherSlide);clean(m);
}
async function pair(){
    const m=mock({returnsSlideRange:false}),{s,sh,alerts,win,faults,calls}=m;
    const a=await apply("jade",false,{ior:1.7,period:1.5});
    const upper=s.add(17,436,100,300,150);
    upper.TextFrame.TextRange.Text="second";upper.Select();
    const b=await apply("amber",false);
    const front=s.add(17,200,100,10,20);front.Name="front";
    b.Select();a.Select(0);await LGLinkStyle();
    const link=value(sh,"STYLE_ID");
    upper.Visible=0;await LGPair();assert.match(alerts.at(-1),/可见/);upper.Visible=-1;
    upper.Fill.Visible=-1;await LGPair();assert.match(alerts.at(-1),/底色/);upper.Fill.Visible=0;
    b.Rotation=10;await LGPair();assert.match(alerts.at(-1),/未旋转/);b.Rotation=0;
    b.Left=390;await LGPair();assert.match(alerts.at(-1),/间隙/);b.Left=436;
    m.effects.push({Shape:b});await LGPair();assert.match(alerts.at(-1),/动画/);m.effects.pop();
    assert.equal(calls.length,2);
    faults.group=1;await LGPair();assert.match(alerts.at(-1),/group failed/);
    clean(m);assert.equal(m.pages.length,1);assert.equal(win.View.Slide,s);
    faults.fetch=()=>{faults.background="changed";return ok({asset:btoa("GIF89a"),suffix:".gif"})};
    await LGPair();assert.match(alerts.at(-1),/改变/);clean(m);
    delete faults.background;delete faults.fetch;
    faults.missingResult=true;
    await LGPair();
    assert.equal(m.clones,1,alerts.at(-1));assert.equal(m.files.size,0);
    const req=calls.at(-1);
    assert.equal(req.mode,"pair");assert.equal(req.preset,"jade");
    assert.deepEqual(req.options,{ior:1.7,period:1.5});
    assert.ok(req.second[0]>req.rect[0]+req.rect[2]);assert.deepEqual(m.snapshots.at(-1),[13]);
    assert.equal(m.pages.length,2);assert.equal(win.View.Slide,m.pages[1]);
    const shapes=m.pages[1].Shapes, joined=shapes.Item(2);
    assert.equal(shapes.Count,3);assert.equal(shapes.Item(3).Name,"front");
    assert.equal(m.selected[0],joined);assert.match(joined.Name,/^LIULI Pair/);
    assert.deepEqual(joined.members.map(x=>x.Type),[13,17,17]);
    const [pic,lo,hi]=joined.members;
    assert.equal(pic.file.slice(0,6),"GIF89a");
    assert.deepEqual([pic.Left,pic.Top,pic.Width,pic.Height],[100,100,636,150]);
    assert.equal(hi.TextFrame.TextRange.Text,"second");assert.equal(hi.Left,436);
    assert.equal(lo.Tags.map.size+hi.Tags.map.size,0);
    assert.equal(s.Shapes.Count,4);assert.equal(s.Shapes.Item(2),a);assert.equal(s.Shapes.Item(3),b);
    assert.equal(value(sh,"STYLE_ID"),link);checkGroup(a,sh);checkGroup(b,upper);
    const derived=m.pages[1], seq=derived.TimeLine.MainSequence;
    await LGAscend();
    assert.equal(seq.Count,1);assert.equal(seq.Item(1).Shape,joined);assert.equal(seq.Item(1).EffectType,39);
    const count=calls.length;
    await LGRefresh();assert.match(alerts.at(-1),/拆散/);
    await LGLinkStyle();assert.match(alerts.at(-1),/拆散/);
    assert.equal(calls.length,count);assert.equal(lo.Tags.map.size+hi.Tags.map.size,0);
    hi.Select();await LGFade();assert.equal(seq.Count,1);
    joined.Select();joined.Name="LIULI Pair draft";await LGFade();assert.equal(seq.Count,1);
    joined.Name="LIULI Pair";
    for(const item of [joined,pic,lo,hi]){
        item.Tags.Add("LG_INSTANCE",link);await LGFade();
        assert.equal(seq.Count,1);assert.match(alerts.at(-1),/标记/);
        item.Tags.Delete("LG_INSTANCE");
    }
    joined.members.reverse();await LGFade();assert.equal(seq.Count,1);joined.members.reverse();
    const newCard=derived.add(17,15,50,56,100);newCard.Select();
    const other=await apply("thin",false);joined.Select(0);
    await LGCascade();
    assert.equal(seq.Count,3);assert.equal(seq.Item(2).Shape,other);assert.equal(seq.Item(3).Shape,joined);
    assert.equal(seq.Item(3).Timing.TriggerDelayTime,.12);
    assert.equal(m.clones,1);assert.equal(m.files.size,0);
}
(async()=>{
    const xml=fs.readFileSync(require.resolve("../wps/ribbon.xml"),"utf8");
    const callbacks=[...xml.matchAll(/onAction="(\w+)"/g)].map(m=>m[1]);
    for(const name of callbacks)assert.equal(typeof global[name],"function",name);
    for(const name of ["LGLiquid","LGCrystal","LGPair","LGLinkStyle","LGSyncStyle","LGUnlinkStyle","LGAscend","LGCascade",
                       "LGFade","LGZoom","LGWipe","LGExpand","LGShimmer"])
        assert.ok(callbacks.includes(name),name);
    const ids=[...xml.matchAll(/ id="(\w+)"/g)].map(m=>m[1]);
    assert.equal(new Set(ids).size,ids.length);
    const extended={...props,localbevel:.6,smooth:.4,profile:.6,light:360,rimpx:512,readable:1};
    assert.deepEqual(readMaterial(serializeMaterial(extended).toUpperCase()),{...extended,color:"#54bb9a"});
    for(const invalid of [{ior:100},{light:-1},{readable:.5},{smooth:1.5},{rimpx:513},
        {rest:.26},{apart:.36},{gap:0},{gap:.41},{bridge:.51},{period:.9},{period:4.1}]){
        assert.throws(()=>serializeMaterial(invalid));
    }
    assert.throws(()=>readMaterial("__proto__=1"));
    for(const test of [staticLifecycle,liquidPreset,opticalDefaults,animation,legacy,damage,failures,multiPreset,styles,studio,studioFusion,automatic,rotation,linked,pair,nativePresets,cascade,outOfOrderHost]){
        await test();console.log("WPS mock passed - "+test.name);
    }
})().catch(e=>{console.error(e);process.exitCode=1});

/* node tests/test_wps_bridge.js (set LG_PYTHON if necessary).
 * Simulated slide, real Python HTTP services, generated PNG/GIF, no GUI.
 */
"use strict";
const assert=require("node:assert/strict");
const {spawn}=require("node:child_process");
const {once}=require("node:events");
const readline=require("node:readline");
const request=global.fetch;
const {mock}=require("./wps_mock");
const {groupMembers,readMaterial}=require("../wps/main");
const service=String.raw`
from bridge import HTTPServer, RenderState, handler
from studio import encode
from PIL import Image,ImageDraw
import secrets,json
bg=Image.new("RGB",(400,240),"#719acd")
ImageDraw.Draw(bg).rectangle((80,0,140,240),"#e76085")
mask=Image.new("L",bg.size,0)
ImageDraw.Draw(mask).ellipse((40,50,159,109),fill=255)
token=secrets.token_hex(24)
state=RenderState(launch=False)
server=HTTPServer(("127.0.0.1",0),handler(token,state))
print(json.dumps(dict(url=f"http://127.0.0.1:{server.server_port}/render",token=token,
                     bg=encode(bg),mask=encode(mask))),flush=True)
try:server.serve_forever()
finally:state.close();server.server_close()
`;
async function exercise({url,token,bg,mask}){
    const {s,sh,files,alerts,win,pages}=mock();
    sh.Type=5;sh.Left=16;sh.Top=20;sh.Width=48;sh.Height=24;
    global.Application.ActivePresentation.PageSetup={SlideWidth:160,SlideHeight:96};
    const duplicate=s.Duplicate;
    s.Duplicate=()=>{
        const copy=duplicate();
        copy.Item(1).Export=(p,fmt,w,h)=>{
            assert.deepEqual([fmt,w,h],["PNG",400,240]);
            files.set(p,atob(p.endsWith("mask.png")?mask:bg));
        };
        return copy;
    };
    // Mimic the add-in script loader with the same window.LG_CONFIG assignment
    // written by src/bridge.py. Do not pre-inject configuration via mock().
    delete global.LG_CONFIG;
    let scripts=0;
    global.document={
        baseURI:"http://127.0.0.1:39001/addin/index.html",
        createElement(type){assert.equal(type,"script");return {remove(){}}},
        head:{appendChild(el){
            const location=new URL(el.src);
            assert.equal(location.pathname,"/addin/liquidglass-local.js");
            assert.ok(location.searchParams.has("v"));
            scripts++;
            global.LG_CONFIG={url,token};el.onload();
        }}
    };
    const replies=[],requests=[];
    let fusion=false;
    global.fetch=async(path,opts)=>{
        requests.push(JSON.parse(opts.body));
        const response=await request(path,{...opts,headers:{...opts.headers,Origin:"http://127.0.0.1:39001"}});
        const result=await response.json();
        assert.equal(response.ok,true,result.error);
        replies.push(result);
        if(result.editor){
            const controls=fusion?
                {mode:"fusion",preset:"jade",options:{period:1.5,rest:.1,apart:.2,bridge:.25,gap:.15}}:
                {preset:"rose",options:{smooth:.4,rimpx:7,profile:.5,light:105}};
            async function editorAction(action){
                const reply=await request(result.url+action,{method:"POST",
                    headers:{Origin:new URL(result.url).origin,"Content-Type":"application/json"},
                    body:JSON.stringify(controls)});
                const data=await reply.json();
                assert.equal(reply.ok,true,data.error);return data;
            }
            const preview=await editorAction("preview");
            if(fusion){
                assert.equal(preview.frames.length,18);assert.equal(preview.period,1.5);
                assert.ok(new Set(preview.frames).size>2);
            }else assert.equal(atob(preview.asset).slice(1,4),"PNG");
            assert.equal((await editorAction("apply")).status,"applied");
        }
        return {ok:response.ok,json:async()=>result};
    };
    await LGQuickAmber();
    assert.deepEqual(alerts,[]);
    const group=s.Shapes.Item(2),mat=groupMembers(group).mat;
    assert.equal(mat.file.slice(1,4),"PNG");
    const amber=mat.file;
    await LGLiquid();
    assert.equal(requests.at(-1).preset,"liquid");
    assert.equal(sh.Tags.Item("LG_PRESET"),"liquid");
    assert.equal(groupMembers(group).mat,mat);
    assert.equal(mat.file.slice(1,4),"PNG");assert.notEqual(mat.file,amber);
    await LGRefresh();
    assert.equal(replies.at(-1).cached,true);
    const unrotated=mat.file;
    group.Rotation=30;
    await LGRefresh();
    assert.equal(requests.at(-1).rotation,30);assert.equal(replies.at(-1).rotation,30);
    assert.equal(replies.at(-1).cached,false);assert.ok(unrotated!==mat.file);
    await LGStudio();
    assert.equal(requests.at(-2).preset,"liquid");
    assert.equal(requests.at(-2).rotation,30);assert.equal(group.Rotation,30);
    assert.equal(sh.Tags.Item("LG_PRESET"),"rose");
    assert.equal(readMaterial(sh.Tags.Item("LG_MATERIAL_OPTIONS")).light,105);
    await LGReadable();
    assert.equal(groupMembers(group).mat,mat);
    assert.equal(readMaterial(sh.Tags.Item("LG_MATERIAL_OPTIONS")).readable,1);
    group.Rotation=0;
    await LGFusion();
    assert.equal(groupMembers(s.Shapes.Item(2)).mat.file.slice(0,3),"GIF");
    assert.equal(sh.Tags.Item("LG_MODE"),"fusion");
    fusion=true;
    await LGStudio();
    assert.deepEqual(alerts,[]);
    assert.equal(requests.at(-3).initialMode,"fusion");
    assert.equal(requests.at(-2).mode,"poll");
    assert.equal(replies.at(-2).mode,"fusion");assert.equal(replies.at(-2).asset,undefined);
    assert.equal(requests.at(-1).mode,"fusion");assert.equal(requests.at(-1).options.frames,18);
    assert.equal(readMaterial(sh.Tags.Item("LG_MATERIAL_OPTIONS")).period,1.5);
    assert.equal(sh.Tags.Item("LG_PRESET"),"jade");
    assert.equal(groupMembers(s.Shapes.Item(2)).mat.file.slice(0,3),"GIF");
    await LGRemove();
    assert.equal(s.Shapes.Item(2),sh);assert.equal(files.size,0);assert.deepEqual(alerts,[]);
    sh.Type=17;sh.Left=12;sh.Top=32;sh.Width=50;sh.Height=24;
    sh.Select();await LGFusion();
    assert.equal(requests.at(-1).preset,"liquid");
    assert.equal(groupMembers(s.Shapes.Item(2)).mat.file.slice(0,3),"GIF");
    await LGLiquid();const lo=s.Shapes.Item(2);
    const card=s.add(17,72,32,50,24);
    card.Select();await LGQuickAmber();lo.Select(0);
    await LGPair();
    assert.deepEqual(alerts,[]);assert.equal(requests.at(-1).mode,"pair");
    assert.equal(requests.at(-1).preset,"liquid");
    assert.equal(win.View.Slide,pages[1]);assert.equal(s.Shapes.Item(2),lo);
    const packed=pages[1].Shapes.Item(2);
    const gif=Buffer.from(packed.GroupItems.Item(1).file,"latin1");
    assert.equal(gif.toString("ascii",0,3),"GIF");
    assert.deepEqual([gif.readUInt16LE(6),gif.readUInt16LE(8)],[275,60]);
    assert.equal(packed.GroupItems.Count,3);assert.equal(files.size,0);
    assert.equal(scripts,1);
    console.log("WPS simulated host + HTTP bridge and editor passed - masked liquid glass, cache, rotation, edit, readability, fusion preview + apply, remove, liquid fusion and paired GIF");
}
(async()=>{
    const child=spawn(process.env.LG_PYTHON||"python3",["-c",service],{
        cwd:require("node:path").resolve(__dirname,"../src"),stdio:["ignore","pipe","inherit"]});
    const lines=readline.createInterface({input:child.stdout});
    const timer=setTimeout(()=>child.kill(),30000);
    try{
        const ready=await Promise.race([once(lines,"line"),once(child,"exit").then(()=>null)]);
        if(!ready)throw Error("Python bridge failed to start");
        await exercise(JSON.parse(ready[0]));
    }finally{clearTimeout(timer);lines.close();child.kill()}
})().catch(e=>{console.error(e);process.exitCode=1});

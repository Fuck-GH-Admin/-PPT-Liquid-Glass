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
    const {s,sh,files,alerts}=mock();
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
    const replies=[];
    global.fetch=async(path,opts)=>{
        const response=await request(path,{...opts,headers:{...opts.headers,Origin:"http://127.0.0.1:39001"}});
        const result=await response.json();
        assert.equal(response.ok,true,result.error);
        replies.push(result);
        if(result.editor){
            const applied=await request(result.url+"apply",{method:"POST",
                headers:{Origin:new URL(result.url).origin,"Content-Type":"application/json"},
                body:JSON.stringify({preset:"rose",options:{smooth:.4,rimpx:7,profile:.5,light:105}})});
            assert.equal((await applied.json()).status,"applied");
        }
        return {ok:response.ok,json:async()=>result};
    };
    await LGQuickAmber();
    assert.deepEqual(alerts,[]);
    const group=s.Shapes.Item(2),mat=groupMembers(group).mat;
    assert.equal(mat.file.slice(1,4),"PNG");
    await LGRefresh();
    assert.equal(replies.at(-1).cached,true);
    await LGStudio();
    assert.equal(sh.Tags.Item("LG_PRESET"),"rose");
    assert.equal(readMaterial(sh.Tags.Item("LG_MATERIAL_OPTIONS")).light,105);
    await LGReadable();
    assert.equal(groupMembers(group).mat,mat);
    assert.equal(readMaterial(sh.Tags.Item("LG_MATERIAL_OPTIONS")).readable,1);
    await LGFusion();
    assert.equal(groupMembers(s.Shapes.Item(2)).mat.file.slice(0,3),"GIF");
    assert.equal(sh.Tags.Item("LG_MODE"),"fusion");
    await LGRemove();
    assert.equal(s.Shapes.Item(2),sh);assert.equal(files.size,0);assert.deepEqual(alerts,[]);
    assert.equal(scripts,1);
    console.log("WPS simulated host + HTTP bridge and editor passed - masked static, cache, edit, readability, fusion, remove");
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

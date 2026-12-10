/* Run the actual WPS adapter against a simulated host and real bridge render function.
 * No WPS desktop is running. The three cards do not overlap. */
"use strict";
const fs=require("node:fs"),path=require("node:path"),{execFileSync}=require("node:child_process");
const {apply,groupMembers}=require("../wps/main.js"),{mock}=require("../tests/wps_mock.js");
const A=path.join(__dirname,"one-slide-assets"),PY=process.env.LG_PYTHON||"python3";
const py=(args,opts={})=>execFileSync(PY,[path.join(__dirname,"make_one_slide.py"),...args],{maxBuffer:64*1024*1024,...opts});
(async()=>{
    fs.mkdirSync(A,{recursive:true});py(["bg"]);
    const host=mock(),{s,files}=host;
    global.Application.ActivePresentation.PageSetup={SlideWidth:640,SlideHeight:360};
    host.bg.Width=640;host.bg.Height=360;host.sh.Delete();
    const duplicate=s.Duplicate;
    s.Duplicate=()=>{
        const range=duplicate();
        range.Item(1).Export=(p,f,w,h)=>{
            const frame=path.join(A,"snapshot.png");
            py(["snapshot",frame,String(w),String(h)]);
            files.set(p,fs.readFileSync(frame).toString("latin1"));
            fs.unlinkSync(frame);
        };
        return range;
    };
    const specs=[[[90,300,930,348],"clear",true,"flow.gif"],[[1065,300,445,154],"clear",false,"clear.png"],[[1065,494,445,154],"frost",false,"frost.png"]];
    const boxes=specs.map(x=>s.add(17,...x[0].map(a=>a/2.5)));
    let calls=0;
    global.fetch=async(url,args)=>{
        const result=JSON.parse(py(["request"],{input:args.body,encoding:"utf8"}));
        calls++;
        return {ok:true,json:async()=>result};
    };
    global.alert=console.log;global.prompt=()=>JSON.stringify({strength:1.75,radius:.23,loop:2.5});
    boxes[0].Select();await global.LGSettings();
    for(let i=0;i<specs.length;i++){
        const [,p,flow,file]=specs[i],sh=boxes[i];
        sh.Select();
        const group=await apply(p,flow);
        const member=groupMembers(group);
        if(member.sh!==sh||sh.Fill.Visible!==0||group.ZOrderPosition!==i+2)throw Error("Adapter failed");
        fs.writeFileSync(path.join(A,file),Buffer.from(member.mat.file,"latin1"));
    }
    if(calls!==3||host.clones||files.size)throw Error("Expected three renders and no temporary files");
    py(["assemble"],{stdio:"inherit"});console.log("Actual WPS adapter made 3 real renderer calls using simulated host.");
})().catch(e=>{console.error(e);process.exitCode=1});

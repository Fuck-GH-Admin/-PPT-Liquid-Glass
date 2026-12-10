/* Mocked host integration: real JS control logic, simulated WPS objects. */
const assert=require("node:assert/strict");
const {apply,native,geometry,serializeMaterial,readMaterial}=require("../wps/main.js");
function mock({arrayBuffer=true,returnsSlideRange=true}={}){
    let id=1, current, files=new Map(), alerts=[], effects=[], clones=0,maskExports=0;
    const tagset=()=>{let m=new Map();return {Item:k=>m.get(k)||"",Add:(k,v)=>m.set(k,v),Delete:k=>m.delete(k)}};
    function slide(){
        let arr=[];
        const s={SlideID:21,SlideIndex:1,Background:{Fill:{Solid(){},ForeColor:{RGB:0}}},Delete(){clones--},Export(path){
            if(path.endsWith("mask.png")){
                assert.equal(this.Shapes.Count,1);assert.equal(this.FollowMasterBackground,0);assert.equal(this.DisplayMasterShapes,0);
                const shape=this.Shapes.Item(1);assert.equal(shape.Fill.ForeColor.RGB,16777215);assert.equal(shape.Line.Visible,0);
                assert.equal(shape.TextFrame.TextRange.Text,"");maskExports++;files.set(path,"\x89test MASK");
            }else files.set(path,"\x89test PNG");
        }};
        s.Shapes={get Count(){return arr.length},Item:i=>arr[i-1],AddPicture:(p,l,save,x,y,w,h)=>add(13,x,y,w,h)};
        function add(type,x,y,w,h){
            let o={Id:id++,Type:type,AutoShapeType:1,HasTextFrame:-1,Rotation:0,Left:x,Top:y,Width:w,Height:h,Fill:{Visible:-1,Solid(){},ForeColor:{RGB:1}},Line:{Visible:-1},TextFrame:{TextRange:{Text:"original"}},Shadow:{},ThreeD:{},Glow:{},SoftEdge:{},Reflection:{},Tags:tagset(),get ZOrderPosition(){return arr.indexOf(o)+1},Delete(){arr.splice(arr.indexOf(o),1)},ZOrder(n){assert.equal(n,3);let i=arr.indexOf(o);if(i>0){arr[i]=arr[i-1];arr[i-1]=o}},Select(){current=o}};
            arr.push(o);return o;
        }
        s.add=add;
        s.TimeLine={MainSequence:{AddEffect(sh,kind,level,trigger){const e={sh,kind,trigger,Timing:{},Behaviors:{Count:0},Delete(){effects.splice(effects.indexOf(e),1)}};effects.push(e);return e}}};
        s.copy=()=>{clones++;const cp=slide();for(const o of arr){const c=cp.add(o.Type,o.Left,o.Top,o.Width,o.Height);for(const k of ["LG_OWNER"])if(o.Tags.Item(k))c.Tags.Add(k,o.Tags.Item(k))}return cp};
        return s;
    }
    const s=slide(), bg=s.add(13,0,0,960,540), sh=s.add(17,100,100,300,150);
    sh.Select();
    const win={Selection:{get ShapeRange(){return {Count:1,Item:()=>current}}},View:{Slide:s,GotoSlide(){}}};
    let copiedSlide;
    s.Duplicate=()=>{
        copiedSlide=s.copy();
        return returnsSlideRange?{Item:()=>copiedSlide}:null;
    };
    const slides={get Count(){return 1+clones},Item:i=>i===2?copiedSlide:s};
    const fs={
        Mkdir:p=>files.set(p,""),Exists:p=>files.has(p),
        Remove:p=>{if(files.get(p)!==""||!arrayBuffer)removeEntry(p)},
        writeAsBinaryString:(p,v)=>files.set(p,v)
    };
    function removeEntry(p){
        assert.ok(![...files.keys()].some(k=>k.startsWith(p+"/")));
        return files.delete(p);
    }
    if(arrayBuffer){
        fs.rmdirSync=removeEntry;
        fs.ReadFileAsArrayBuffer=p=>Uint8Array.from(files.get(p),byte=>byte.charCodeAt(0)).buffer;
    }else{
        fs.readAsBinaryString=p=>files.get(p).replace("\x89","\uff89");
    }
    global.Application={ActivePresentation:{Name:"Test",FullName:"/test.pptx",PageSetup:{SlideWidth:960,SlideHeight:540},Slides:slides},ActiveWindow:win,StartNewUndoEntry(){},Env:{GetTempPath:()=>"/tmp/"},FileSystem:fs};
    global.LG_CONFIG={url:"http://127.0.0.1:38961/render",token:"test"};
    global.alert=x=>alerts.push(x);
    global.fetch=async(url,args)=>{let d=JSON.parse(args.body);assert.equal(d.background,btoa("\x89test PNG"));return {ok:true,json:async()=>({asset:btoa("sample image"),suffix:d.mode==="flow"?".gif":".png"})}};
    return {s,sh,bg,effects,files,alerts,get clones(){return clones},get maskExports(){return maskExports}};
}
(async()=>{
    const m=mock();
    const props={thickness:1.2,ior:1.55,color:"#54BB9A"};
    assert.deepEqual(readMaterial(serializeMaterial(props).toUpperCase()),{...props,color:"#54bb9a"});
    assert.throws(()=>serializeMaterial({ior:100}));
    assert.throws(()=>readMaterial("__proto__=1"));
    await apply("clear",false);
    assert.equal(m.s.Shapes.Count,3);assert.equal(m.s.Shapes.Item(2).Tags.Item("LG_OWNER"),String(m.sh.Id));
    assert.equal(m.sh.Fill.Visible,0);assert.equal(m.clones,0);assert.equal(m.files.size,0);
    await apply("blue",true);
    assert.equal(m.s.Shapes.Count,3);assert.equal(m.sh.Tags.Item("LG_MODE"),"flow");
    native(48);assert.deepEqual(m.effects.map(e=>[e.kind,e.trigger]),[[48,1],[48,2]]);
    await global.LGRemove();assert.equal(m.s.Shapes.Count,2);assert.equal(m.sh.Fill.Visible,-1);assert.equal(m.sh.Line.Visible,-1);
    await apply("amber",false,props);
    assert.equal(m.sh.Tags.Item("LG_MATERIAL_OPTIONS"),"thickness=1.2;ior=1.55;color=#54bb9a");
    await global.LGRefresh();
    assert.equal(m.s.Shapes.Count,3);
    await global.LGRemove();
    assert.equal(m.s.Shapes.Count,2);
    m.sh.Type=5;
    const fetchBefore=global.fetch;
    global.fetch=async(url,args)=>{
        const d=JSON.parse(args.body);assert.equal(d.mask,btoa("\x89test MASK"));assert.equal(d.preset,"aurora");
        return fetchBefore(url,args);
    };
    await apply("aurora",false,{color:"#c7a0e5"});
    assert.equal(m.maskExports,1);assert.equal(m.sh.TextFrame.TextRange.Text,"original");assert.equal(m.clones,0);
    assert.equal(m.sh.Fill.ForeColor.RGB,1);assert.equal(m.s.Shapes.Count,3);
    await global.LGRemove();m.sh.Type=17;
    global.fetch=async()=>({ok:false,json:async()=>({error:"mock render failed"})});
    await assert.rejects(()=>apply("clear",false),/mock render failed/);
    assert.equal(m.s.Shapes.Count,2);assert.equal(m.sh.Fill.Visible,-1);assert.equal(m.clones,0);assert.equal(m.files.size,0);
    const legacy=mock({arrayBuffer:false,returnsSlideRange:false});
    await apply("clear",false);
    assert.equal(legacy.s.Shapes.Count,3);assert.equal(legacy.clones,0);assert.equal(legacy.files.size,0);
    console.log("WPS mocked apply / refresh / remove / animation / cleanup passed.");
})().catch(e=>{console.error(e);process.exitCode=1});

/* Run the actual WPS adapter against a simulated host and real bridge render function.
 * No WPS desktop is running. The three cards do not overlap. */
const fs=require("node:fs"),path=require("node:path"),os=require("node:os"),{execFileSync}=require("node:child_process");
const {apply}=require("../wps/main.js"),A=path.join(__dirname,"one-slide-assets"),PY=process.env.LG_PYTHON||"python3";
const py=(args,opts={})=>execFileSync(PY,[path.join(__dirname,"make_one_slide.py"),...args],{maxBuffer:64*1024*1024,...opts});
let id=1,current,calls=0;
function tags(){let m=new Map();return {Item:k=>m.get(k)||"",Add:(k,v)=>m.set(k,v),Delete:k=>m.delete(k)}}
function slide(){
 let arr=[];
 const s={SlideID:21,SlideIndex:1,Delete(){},Export(p,f,w,h){py(["snapshot",p,String(w),String(h)])}};
 function add(type,x,y,w,h,file=""){
  const o={Id:id++,Type:type,AutoShapeType:1,HasTextFrame:-1,Rotation:0,Left:x,Top:y,Width:w,Height:h,Fill:{Visible:-1},Line:{Visible:-1},Tags:tags(),file,get ZOrderPosition(){return arr.indexOf(o)+1},Delete(){arr.splice(arr.indexOf(o),1)},Select(){current=o},ZOrder(n){if(n!==3)throw Error("ZOrder");let i=arr.indexOf(o);if(i>0){arr[i]=arr[i-1];arr[i-1]=o}}};arr.push(o);return o;
 }
 s.Shapes={get Count(){return arr.length},Item:i=>arr[i-1],AddPicture:(p,l,save,x,y,w,h)=>{const out=path.join(A,"generated-"+current.Id+path.extname(p));fs.copyFileSync(p,out);return add(13,x,y,w,h,out)}};
 s.add=add;
 s.copy=()=>{const cp=slide();for(const o of arr){const n=cp.add(o.Type,o.Left,o.Top,o.Width,o.Height,o.file);const t=o.Tags.Item("LG_OWNER");if(t)n.Tags.Add("LG_OWNER",t)}return cp};
 return s;
}
(async()=>{
 fs.mkdirSync(A,{recursive:true});py(["bg"]);
 const s=slide();s.add(13,0,0,640,360);
 const specs=[[[90,300,930,348],"clear",true,"flow.gif"],[[1065,300,445,154],"clear",false,"clear.png"],[[1065,494,445,154],"frost",false,"frost.png"]];
 const boxes=specs.map(x=>s.add(17,...x[0].map(a=>a/2.5)));
 global.Application={ActivePresentation:{Name:"Demo",FullName:"simulated.pptx",PageSetup:{SlideWidth:640,SlideHeight:360},Slides:{Range:()=>({Duplicate:()=>({Item:()=>s.copy()})})}},ActiveWindow:{Selection:{get ShapeRange(){return {Count:1,Item:()=>current}}},View:{Slide:s,GotoSlide(){}}},StartNewUndoEntry(){},Env:{GetTempPath:()=>os.tmpdir()},FileSystem:{Mkdir:p=>fs.mkdirSync(p,{mode:0o700}),Exists:p=>fs.existsSync(p),Remove:p=>fs.rmSync(p,{recursive:true,force:true}),readAsBinaryString:p=>fs.readFileSync(p).toString("latin1"),writeAsBinaryString:(p,v)=>fs.writeFileSync(p,Buffer.from(v,"latin1"))}};
 global.LG_CONFIG={url:"http://127.0.0.1:38961/render",token:"simulation"};
 global.fetch=async(url,args)=>{const result=JSON.parse(py(["request"],{input:args.body,encoding:"utf8"}));calls++;return {ok:true,json:async()=>result}};
 global.alert=console.log;global.prompt=()=>JSON.stringify({strength:1.75,radius:.23,loop:2.5});
 boxes[0].Select();await global.LGSettings();
 for(let i=0;i<specs.length;i++){const [,p,flow,file]=specs[i],sh=boxes[i];sh.Select();await apply(p,flow);const pic=s.Shapes.Item(sh.ZOrderPosition-1);if(pic.Tags.Item("LG_OWNER")!==String(sh.Id)||sh.Fill.Visible!==0)throw Error("Adapter failed");fs.renameSync(pic.file,path.join(A,file))}
 if(calls!==3)throw Error("Expected 3 real render calls");
 py(["assemble"],{stdio:"inherit"});console.log("Actual WPS adapter made 3 real renderer calls using simulated host.");
})().catch(e=>{console.error(e);process.exitCode=1});

/* An in-memory WPS host for behavior tests and the command-line rendering demo.
 * Child objects deliberately have different IDs in a duplicated slide. */
"use strict";
const assert=require("node:assert/strict");
function range(items){
    return {get Count(){return items.length},Item(i){assert.ok(i>=1&&i<=items.length,"range index "+i);return items[i-1]}};
}
function tags(){
    const map=new Map();
    return {map,get Count(){return map.size},Name:i=>[...map.keys()][i-1],Item:k=>map.get(k)||"",Add:(k,v)=>map.set(k,v),Delete:k=>map.delete(k)};
}
function mock({arrayBuffer=true,returnsSlideRange=true}={}){
    let id=1, selection=[], clones=0, maskExports=0, nextSlide=21;
    const pages=[];
    const files=new Map(),alerts=[],effects=[],calls=[],snapshots=[],faults={};
    function slide(){
        const shapes=[];
        const s={SlideID:nextSlide++,get SlideIndex(){return pages.indexOf(this)+1},
            Background:{Fill:{Solid(){},ForeColor:{RGB:0}}},
            Delete(){assert.ok(this.SlideIndex>0);pages.splice(this.SlideIndex-1,1);clones--},
            Export(path){
                if(path.endsWith("mask.png")){
                    assert.equal(this.Shapes.Count,1);assert.equal(this.FollowMasterBackground,0);assert.equal(this.DisplayMasterShapes,0);
                    let shape=this.Shapes.Item(1);
                    if(shape.Type===6){
                        assert.equal(shape.Rotation,0);
                        assert.equal(shape.GroupItems.Item(1).Visible,0);shape=shape.GroupItems.Item(2);
                    }
                    assert.equal(shape.Fill.ForeColor.RGB,16777215);assert.equal(shape.Line.Visible,0);
                    assert.equal(shape.TextFrame.TextRange.Text,"");maskExports++;files.set(path,"\x89test MASK");
                }else{
                    snapshots.push(shapes.map(x=>x.Type===6?x.GroupItems.Item(1).file:x.Type));
                    files.set(path,faults.background||"\x89test PNG");
                }
            }};
        const timeline=s.SlideID===21?effects:[];
        s.TimeLine={MainSequence:range(timeline),InteractiveSequences:range([])};
        s.TimeLine.MainSequence.AddEffect=(sh,kind,level,trigger,index)=>{
            assert.equal(level,0);assert.equal(index,timeline.length+1);
            const e={Shape:sh,kind,trigger,EffectType:kind,EffectParameters:{},
                get Index(){return timeline.indexOf(this)+1},
                Timing:{TriggerType:trigger,TriggerDelayTime:0,AutoReverse:0},
                Behaviors:range(kind===59?[{Type:3,ScaleEffect:{}}]:[]),
                Delete(){assert.ok(this.Index>0);timeline.splice(this.Index-1,1)}};
            timeline.push(e);
            return faults.animation?faults.animation(e,timeline):e;
        };
        function shape(type,x,y,w,h){
            const o={Id:id++,Type:type,AutoShapeType:1,HasTextFrame:-1,Rotation:0,Left:x,Top:y,Width:w,Height:h,Visible:-1,
                Fill:{Visible:-1,Solid(){},ForeColor:{RGB:1},UserPicture(path){
                    if(faults.fill)throw Error("fill failed");
                    o.file=files.get(path);assert.ok(o.file);
                }},Line:{Visible:-1},TextFrame:{TextRange:{Text:"original",Font:{Color:{RGB:0}}}},
                Shadow:{},ThreeD:{},Glow:{},SoftEdge:{},Reflection:{},Tags:tags(),
                get ZOrderPosition(){return shapes.indexOf(o)+1},
                Delete(){
                    const pos=shapes.indexOf(o);assert.ok(pos>=0);
                    if(faults.delete===o)throw Error("delete failed");
                    shapes.splice(pos,1);
                },
                ZOrder(n){assert.equal(n,3);const i=shapes.indexOf(o);if(i>0)[shapes[i],shapes[i-1]]=[shapes[i-1],o]},
                Select(replace=-1){if(replace)selection=[];selection.push(o)}};
            return o;
        }
        function attach(g,items){
            g.members=items;
            g.GroupItems=range(items);
            g.Ungroup=()=>{
                if(faults.ungroup)throw Error("ungroup failed");
                if(faults.noUnpack)return range(items);
                const pos=shapes.indexOf(g);assert.ok(pos>=0);
                shapes.splice(pos,1,...items);
                return faults.missingResult?undefined:range(items);
            };
            return g;
        }
        function clone(old){
            const x=shape(old.Type,old.Left,old.Top,old.Width,old.Height);
            for(const k of ["Name","Visible","AutoShapeType","file","Rotation"])x[k]=old[k];
            for(const [k,v] of old.Tags.map)x.Tags.Add(k,v);
            x.Fill.Visible=old.Fill.Visible;x.Line.Visible=old.Line.Visible;
            x.TextFrame.TextRange.Text=old.TextFrame.TextRange.Text;
            if(x.Type===6)attach(x,old.members.map(clone));
            return x;
        }
        s.add=(...args)=>{const o=shape(...args);shapes.push(o);return o};
        s.paste=old=>{const o=clone(old);shapes.push(o);return o};
        s.Shapes=range(shapes);
        s.Shapes.AddShape=(...a)=>s.add(...a);
        s.Shapes.AddPicture=(path,link,save,...args)=>{
            const pic=s.add(13,...args);pic.file=files.get(path);assert.ok(pic.file);return pic;
        };
        s.Shapes.Range=indices=>{
            const items=indices.map(i=>s.Shapes.Item(i));
            return {...range(items),Group(){
                if(faults.group){faults.group--;throw Error("group failed")}
                if(faults.fakeGroup)return {Type:6};
                const [mat,source]=items, box=items.length===3?mat:source;
                items.forEach((member,i)=>assert.equal(member.ZOrderPosition,mat.ZOrderPosition+i));
                const group=attach(shape(6,box.Left,box.Top,box.Width,box.Height),items);
                shapes.splice(mat.ZOrderPosition-1,items.length,group);
                return faults.missingResult?undefined:group;
            }};
        };
        s.Duplicate=()=>{
            clones++;const copy=slide();pages.splice(s.SlideIndex,0,copy);
            for(const o of shapes)copy.paste(o);
            return returnsSlideRange?range([copy]):null;
        };
        return s;
    }
    const s=slide(), bg=s.add(13,0,0,960,540), sh=s.add(17,100,100,300,150);
    pages.push(s);sh.Select();
    const slides=range(pages);
    const win={Selection:{get ShapeRange(){return range(selection)}},
        View:{Slide:s,GotoSlide(i){if(faults.goto)throw Error("cannot switch");selection=[];this.Slide=slides.Item(i)}}};
    function removeEntry(p){
        assert.ok(![...files.keys()].some(k=>k.startsWith(p+"/")));
        return files.delete(p);
    }
    const fs={
        Mkdir:p=>files.set(p,""),Exists:p=>files.has(p),
        Remove:p=>{if(files.get(p)!==""||!arrayBuffer)removeEntry(p)},
        writeAsBinaryString:(p,v)=>files.set(p,v)
    };
    if(arrayBuffer){
        fs.rmdirSync=removeEntry;
        fs.ReadFileAsArrayBuffer=p=>Uint8Array.from(files.get(p),byte=>byte.charCodeAt(0)).buffer;
    }else fs.readAsBinaryString=p=>files.get(p).replace("\x89","\uff89");
    global.Application={ActivePresentation:{Name:"Test",FullName:"/test.pptx",PageSetup:{SlideWidth:960,SlideHeight:540},Slides:slides},
        ActiveWindow:win,StartNewUndoEntry(){},Env:{GetTempPath:()=>"/tmp/"},FileSystem:fs};
    global.LG_CONFIG={url:"http://127.0.0.1:38961/render",token:"test"};
    global.alert=x=>alerts.push(x);
    global.fetch=async(url,args)=>{
        assert.equal(url,global.LG_CONFIG.url);assert.equal(args.headers["X-Glass-Token"],"test");
        const d=JSON.parse(args.body);calls.push(d);
        if(!["poll","cancel"].includes(d.mode))assert.equal(d.background,btoa("\x89test PNG"));
        if(faults.fetch)return faults.fetch(d);
        const [x,y,w,h]=d.rect;
        const size=i=>Math.max(d.rect[i]+d.rect[i+2],d.second[i]+d.second[i+2])-Math.min(d.rect[i],d.second[i]);
        const word=n=>String.fromCharCode(n&255,n>>8);
        const bytes=d.mode==="pair"?"GIF89a"+word(size(0))+word(size(1)):"asset "+calls.length;
        return {ok:true,json:async()=>({rotation:d.rotation,asset:btoa(bytes),
            suffix:["flow","fusion","pair"].includes(d.mode)?".gif":".png",bounds:[x,y,x+w,y+h]})};
    };
    return {s,sh,bg,pages,addSlide(){const more=slide();pages.push(more);return more},effects,files,alerts,win,faults,calls,snapshots,get selected(){return selection},
        get clones(){return clones},get maskExports(){return maskExports}};
}
module.exports={mock};

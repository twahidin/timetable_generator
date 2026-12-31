// node tests/planner_undo.test.js : the planner's page on a made-up server: Undo never takes out what someone else saved meanwhile
const assert=require("assert"), R=require("path").join(__dirname,"../static/");
const els={}; let drawn=""; const last=()=>/data-b="(\d+)"/.exec(drawn)[1]; const mk=()=>({querySelector(){return mk()},querySelectorAll(){return []},style:{setProperty(){}},dataset:{},classList:{toggle(){},contains(){return false}},addEventListener(){},getBoundingClientRect:()=>({left:0,top:0,right:100,bottom:600,width:100,height:600}),set innerHTML(v){ if(/data-b=/.test(v)) drawn=v; },value:"",focus(){},scrollIntoView(){}});
const tiles=[0,1,2,3,4,5].map(i=>Object.assign(mk(),{dataset:{tile:String(i)}}));
global.document={querySelector:s=>els[s]||(els[s]=mk()),querySelectorAll:s=>s==="[data-tile]"?tiles:[],activeElement:{tagName:"BODY"}};
global.window=global; global.addEventListener=()=>{}; global.removeEventListener=()=>{}; global.location={pathname:"/specials/0123456789ab",search:""};
global.FormData=class{};
const row=(id,p,name)=>({id,p,n:1,name,kind:"",own:false,places:[],cps:false,teachers:[],classes:["3A"],group:"Entire Class"});
const server={rev:1,blocks:[row(1,2,"Mine")],next:10};
const log=[];
global.fetch=async(url,o)=>{const j=(s,b)=>({status:s,ok:s<300,json:async()=>JSON.parse(JSON.stringify(b))});
 if(url.includes("/plan")) return j(200,{special:{id:"x",name:"n",status:"draft",classes:["3A"]},rev:server.rev,label:"Draft",clashes:[],checked:[],note:"",unsent:true,can_change:true,parents:{},homes:{},room_parts:{},rooms:[],levels:[["Sec 3",["3A"]]],times:Array.from({length:20},(_,i)=>["t"+i,"t"+(i+1)]),
   days:{"2027-01-04":{blocks:server.blocks,people:{},empty:{},codes:{"3A":"L".repeat(20)},place:{"3A":[...Array(20).keys()]}}}});
 if(url.endsWith("/blocks")){const b=JSON.parse(o.body); if(b.rev!==server.rev){log.push("409");return j(409,{error:"changed"});} server.blocks=b.days["2027-01-04"].map(x=>Object.assign(x,{id:x.id||server.next++})); server.rev++; log.push("saved "+server.blocks.map(x=>x.name+"@"+x.p)); return j(200,{special:{rev:server.rev,status:"draft"},label:"Draft",clashes:[],numbers:{"2027-01-04":server.blocks.map(x=>x.id)}});}
 return j(200,{rev:-1});};
global.SpecialsFree=require(R+"specials-free.js"); global.PlannerCore=require(R+"planner-core.js"); require(R+"planner.js");
const wait=ms=>new Promise(r=>setTimeout(r,ms));
const add=(tile,p)=>{tiles[tile].onkeydown({key:"Enter",preventDefault(){}}); els[".area"].onpointerdown({button:0,target:{closest:()=>null},clientX:5,clientY:p*30+2});};
const L={}; global.addEventListener=(k,f)=>{(L[k]=L[k]||new Set()).add(f)}; global.removeEventListener=(k,f)=>L[k]&&L[k].delete(f); const fire=(k,e)=>[...(L[k]||[])].forEach(f=>f(e));
const names=()=>server.blocks.map(x=>x.name).join(", ");
(async()=>{
  await wait(50); add(1,5); await wait(700);
  server.blocks.push(row(99,12,"Theirs")); server.rev++;      // someone else saves; the next change is refused and the days are read again
  add(2,8); await wait(800); els["#un"].onclick(); await wait(700);
  assert.strictEqual(names(),"Mine, Hall talk, Theirs","one Undo after a refused save");
  add(3,15); server.blocks.push(row(98,17,"Theirs too")); server.rev++;      // the same, with a block held while the days are read again
  const el={dataset:{b:last()}}; els[".area"].onpointerdown({button:0,pointerType:"mouse",preventDefault(){},target:{closest:()=>el,dataset:{}},clientX:5,clientY:2*30+2});
  await wait(800); fire("pointermove",{clientX:5,clientY:9*30+2}); fire("pointerup",{clientX:5,clientY:9*30+2}); await wait(700); els["#un"].onclick(); await wait(700);
  assert.strictEqual(names(),"Mine, Hall talk, Theirs, Theirs too","and after a block was held through it");
  console.log("2 undo tests passed"); process.exit(0);
})().catch(e=>{ console.error(e); process.exit(1); });

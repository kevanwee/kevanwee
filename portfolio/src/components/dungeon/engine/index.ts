import type {Agent} from './agent';
import {Crew,type Foe,type Member} from './crew';
import {TILE,generateFloor,seeded,type Floor} from './floor';
import {drawLive,paintFloor,type Painted} from './ground';
import {Painter} from './painter';
import type {Pack,Point,Species} from './world';
export interface Options {base:string;dungeon:string;team:string[];seed?:number;scale?:(width:number)=>number;still?:()=>boolean;endless?:()=>boolean;onFloor?:(floor:number)=>void;onGreet?:(name:string)=>void}
export interface Dungeon {finishFloor():void;follow(id:string):void;pause(paused:boolean):void;wake():void;dispose():void}
type World=Omit<Pack,'wild'>&{wild:Record<string,Species[]>};
interface Place {floor:Floor;ground:Painted;crew:Crew;border:number}
const EDGE=24,LONGEST_STEP=50,FOLLOW=260,SHORTEST_SPELL=5000,LONGEST_SPELL=13000,WATCH=9000,FLOOR_TIME=75000,FLOURISH=2500,LEAVING=8000,FADE=450,GREETING=1800,REACH=28,HEAD=30;
const SPELLS:Agent['activity'][]=['working','editing','reading','editing','running','working','editing'];
const worlds=new Map<string,Promise<World>>();
const worldAt=(base:string)=>{if(!worlds.has(base))worlds.set(base,fetch(base+'world.json').then(response=>{if(!response.ok)throw new Error('No dungeon');return response.json();}));return worlds.get(base)!;};
export async function openDungeon(canvas:HTMLCanvasElement,options:Options):Promise<Dungeon>{
 const {base,still=()=>false,scale=width=>Math.max(1.25,Math.min(3,Math.round(width/400*2)/2))}=options,world=await worldAt(base),ctx=canvas.getContext('2d')!;
 const dungeon=world.dungeons!.dungeons.find(({id})=>id===options.dungeon)!,tileset=world.dungeons!.tilesets[dungeon.tileset],random=seeded(options.seed??Date.now());
 let place:Place,number=0,age=0,leaving:number|undefined,flourish=0,dark=1,camera:Point|undefined,watched=options.team[0],watching=0,time=0,last=0,raf=0,paused=false,seen=false,disposed=false,greeted:{on:Member|Foe;until:number}|undefined;
 const wake=()=>{if(!raf&&!disposed&&seen&&!paused&&!document.hidden){last=0;raf=requestAnimationFrame(frame);}};
 const pictures=new Map<string,HTMLImageElement>(),broken=new Set<string>();
 const load=(file:string)=>{
  if(!pictures.has(file)){const picture=new Image();picture.onerror=()=>broken.add(file);picture.onload=()=>wake();picture.src=base+file;pictures.set(file,picture);}
  const picture=pictures.get(file)!;return picture.complete&&picture.naturalWidth?picture:undefined;
 };
 load(tileset.file);const sheet=pictures.get(tileset.file)!;await sheet.decode();
 const wild=world.wild[dungeon.id],pack:Pack={...world,wild:undefined},painter=new Painter(ctx,pack,load,still,broken);
 const team=options.team.map((id,n)=>({species:world.sprites.find(species=>species.id===id)!,spell:0,agent:{id,activity:SPELLS[n%SPELLS.length],attention:'none',outcome:'',started:0,errors:0} as Agent}));
 const report=()=>place.crew.sync(team.map(({agent,species})=>({agent,species,uncertain:false,helpers:0})));
 function descend(){
  number++;age=0;leaving=undefined;flourish=0;dark=1;camera=undefined;
  const seed=Math.floor(random()*2**31),floor=generateFloor(seed,'small');
  const surrounded:Floor={...floor,w:floor.w+EDGE*2,h:floor.h+EDGE*2,tiles:new Uint8Array((floor.w+EDGE*2)*(floor.h+EDGE*2))};
  for(let y=0;y<floor.h;y++)surrounded.tiles.set(floor.tiles.subarray(y*floor.w,(y+1)*floor.w),(y+EDGE)*surrounded.w+EDGE);
  place={floor,ground:paintFloor(surrounded,tileset,sheet,seed),crew:new Crew(floor,dungeon.pools,pack,wild),border:EDGE*TILE};
  for(const one of team){one.agent.activity='working';one.spell=1500+random()*SHORTEST_SPELL;}
  report();if(still()){for(const one of team)one.agent.activity='editing';report();place.crew.settle(true);dark=0;}
  options.onFloor?.(number);
 }
 function finishFloor(){
  if(leaving!==undefined||flourish)return;
  flourish=FLOURISH;for(const {agent} of team)agent.activity='running';report();
 }
 function direct(delta:number){
  age+=delta;
  if(leaving!==undefined){
   leaving+=delta;if(!place.crew.members.size||leaving>LEAVING){dark=Math.min(1,dark+delta/FADE);if(dark===1)descend();}
   return;
  }
  dark=Math.max(0,dark-delta/FADE);
  if(flourish){
   flourish=Math.max(0,flourish-delta);
   if(!flourish){leaving=0;for(const {agent} of team)agent.activity='idle';report();}
   return;
  }
  if(options.endless?.()!==false&&age>FLOOR_TIME)return finishFloor();
  let changed=false;
  for(const one of team){
   one.spell-=delta;if(one.spell>0)continue;
   one.spell=SHORTEST_SPELL+random()*(LONGEST_SPELL-SHORTEST_SPELL);one.agent.activity=SPELLS[Math.floor(random()*SPELLS.length)];one.agent.started++;changed=true;
  }
  if(changed)report();
 }
 function look(delta:number):Point{
  const {crew,floor}=place,members=[...crew.members.values()];
  watching+=delta;
  if(watching>WATCH||!crew.members.has(watched)){
   const next=members.filter(({id})=>id!==watched),busy=next.filter(({foe,play})=>foe||play),choice=(busy.length?busy:next)[0];
   if(choice){watched=choice.id;watching=0;}
  }
  const {p}=crew.members.get(watched)??{p:{x:floor.stairs.x*TILE,y:floor.stairs.y*TILE}},goal={x:p.x+8,y:p.y-14};
  if(!camera||still())return camera=goal;
  const closer=1-Math.exp(-delta/FOLLOW);return camera={x:camera.x+(goal.x-camera.x)*closer,y:camera.y+(goal.y-camera.y)*closer};
 }
 const zoom=()=>scale(canvas.clientWidth);
 function draw(delta:number){
  const dpr=devicePixelRatio||1,w=canvas.clientWidth,h=canvas.clientHeight,width=Math.round(w*dpr),height=Math.round(h*dpr);
  if(!w||!h)return;
  if(canvas.width!==width||canvas.height!==height){canvas.width=width;canvas.height=height;}
  const {crew,floor,ground,border}=place,center=look(delta),size=zoom()*dpr,left=center.x+border-width/size/2,top=center.y+border-height/size/2;
  ctx.setTransform(size,0,0,size,Math.round(-left*size),Math.round(-top*size));ctx.imageSmoothingEnabled=false;ctx.globalAlpha=1;
  ctx.drawImage(ground.canvas,0,0);
  drawLive(ctx,ground,tileset,sheet,time,{left,top,right:left+width/size,bottom:top+height/size});
  ctx.translate(border,border);
  painter.floor(floor.stairs,[...crew.members.values()].map(member=>({member,species:member.species,bubble:''})),crew.foes.filter(({species})=>species));
  if(greeted&&greeted.until>performance.now())heart(greeted.on.p.x,greeted.on.p.y-HEAD);
  ctx.setTransform(1,0,0,1,0,0);
  if(dark){ctx.globalAlpha=dark;ctx.fillStyle='#0b1420';ctx.fillRect(0,0,width,height);ctx.globalAlpha=1;}
  canvas.dataset.floor=String(number);canvas.dataset.members=String(crew.members.size);canvas.dataset.battles=String([...crew.members.values()].filter(({play})=>play).length);
 }
 function heart(x:number,y:number){
  ctx.fillStyle='#1b2a3a';for(const [dx,dy,w,h] of [[-5,-1,10,4],[-4,-2,3,7],[1,-2,3,7],[-3,3,6,3],[-1,5,2,3]])ctx.fillRect(Math.round(x)+dx,Math.round(y)+dy,w,h);
  ctx.fillStyle='#ff6f91';for(const [dx,dy,w,h] of [[-4,0,8,2],[-3,-1,2,4],[1,-1,2,4],[-2,2,4,3],[-1,4,2,2]])ctx.fillRect(Math.round(x)+dx,Math.round(y)+dy,w,h);
 }
 function under(event:MouseEvent){
  const box=canvas.getBoundingClientRect(),at={x:(event.clientX-box.left-box.width/2)/zoom()+camera!.x,y:(event.clientY-box.top-box.height/2)/zoom()+camera!.y};
  const near=[...place.crew.members.values(),...place.crew.foes.filter(({species})=>species)].map(on=>({on,away:Math.hypot(on.p.x-at.x,on.p.y-10-at.y)})).sort((a,b)=>a.away-b.away)[0];
  return near&&near.away<Math.max(20,REACH/zoom())?near.on:undefined;
 }
 const greet=(event:MouseEvent)=>{
  const on=under(event);if(!on)return;event.stopPropagation();
  greeted={on,until:performance.now()+GREETING};options.onGreet?.(on.species!.name);
  if(place.crew.members.has(String(on.id))){watched=String(on.id);watching=-WATCH;}
  if(still()){wake();setTimeout(wake,GREETING);}
 };
 const point=(event:MouseEvent)=>{canvas.style.cursor=under(event)?'pointer':'';};
 function frame(now:number){
  raf=0;if(disposed||paused||!seen||document.hidden)return;
  const delta=last&&!still()?Math.min(LONGEST_STEP,now-last):0;last=now;time+=delta;
  if(delta){direct(delta);place.crew.step(delta);place.crew.heard();}
  draw(delta);if(!still())raf=requestAnimationFrame(frame);
 }
 descend();
 for(const {animations} of [...options.team.map(id=>world.sprites.find(species=>species.id===id)!),...wild])for(const {file} of Object.values(animations))load(file);
 for(const {file} of Object.values(world.moves!.effects))load(file);
 const visible=new IntersectionObserver(([entry])=>{seen=entry.isIntersecting;wake();});visible.observe(canvas);
 const resized=new ResizeObserver(wake);resized.observe(canvas);
 canvas.addEventListener('click',greet);canvas.addEventListener('pointermove',point);document.addEventListener('visibilitychange',wake);
 return {finishFloor,follow(id){watched=id;watching=-WATCH;},pause(value){paused=value;wake();},wake,dispose(){disposed=true;cancelAnimationFrame(raf);visible.disconnect();resized.disconnect();canvas.removeEventListener('click',greet);canvas.removeEventListener('pointermove',point);document.removeEventListener('visibilitychange',wake);}};
}

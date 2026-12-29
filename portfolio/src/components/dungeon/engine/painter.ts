import type {EffectPlay} from './battle';
import {faintLength,type Foe,type Member} from './crew';
import {crossingOf} from './dungeons';
import {TILE,type Tile} from './floor';
import {frameAt,type Pack,type Point,type Species} from './world';
export interface Attachment {head:Point;ground:Point}
export interface Standing {member:Member;species:Species;bubble:string}
export const REQUIRED_SHEETS=['Idle','Walk','Attack','Sleep'];
const HURT_SPARKS=300,HOVER=6,WATERLINE=3;
const COLORS:Record<string,string[]>={normal:['#ebc8ff','#fff0ff'],fire:['#ff9843','#fff1a5'],water:['#70d5ff','#e2faff'],grass:['#7ec950','#ddf899'],electric:['#ffe45c','#fffbd1'],ice:['#a8ecf5','#f0fdff'],fighting:['#ffd287','#fff7d1'],poison:['#d78cf0','#f6e3ff'],ground:['#e6c37a','#fff3cf'],flying:['#c2b8ff','#f1eeff'],psychic:['#ff8fb8','#ffe3ee'],bug:['#c6e05a','#f3ffc6'],rock:['#d2bd7c','#f5ecd0'],ghost:['#9a86d9','#e6dfff'],dragon:['#8f7cff','#e3deff'],dark:['#8d7f7a','#e4d9d5'],steel:['#c9c9e8','#f3f3ff'],fairy:['#ffb3cf','#ffe9f1']};
export const colorsOf=(type:string|undefined)=>COLORS[type||'normal']??COLORS.normal;
export class Painter {
 constructor(private readonly ctx:CanvasRenderingContext2D,private readonly pack:Pack,private readonly load:(file:string,required:boolean)=>HTMLImageElement|undefined,private readonly still:()=>boolean,private readonly broken:ReadonlySet<string>){}
 floor(stairs:Tile,team:Standing[],foes:Foe[],ringed=''){
  const {ctx}=this,{stairs:steps,trap}=this.pack.dungeons!,down=this.load(steps,false),sprung=trap&&this.load(trap,false);
  if(down)ctx.drawImage(down,stairs.x*TILE,stairs.y*TILE);
  if(sprung)for(const {member} of team)if(member.trap)ctx.drawImage(sprung,member.tile.x*TILE,member.tile.y*TILE);
  const drawnFoes=new Map<Foe,Attachment|undefined>(),drawnTeam=new Map<Member,Attachment>();
  const standing=[...foes.map(foe=>({y:foe.p.y,draw:()=>drawnFoes.set(foe,this.foe(foe))})),...team.map(({member,species})=>({y:member.p.y,draw:()=>drawnTeam.set(member,this.member(member,species,member.id===ringed))}))];
  for(const {draw} of standing.sort((a,b)=>a.y-b.y))draw();
  for(const {member,species,bubble} of team){
   const user=drawnTeam.get(member)!,foe=member.foe&&drawnFoes.get(member.foe),{play}=member;
   if(play&&foe)for(const effect of play.effects)this.effect(effect,user,foe,member.direction,play.move.arc);
   const answer=member.foe?.play;
   if(answer&&foe)for(const effect of answer.effects)this.effect(effect,foe,user,member.foe!.direction,answer.move.arc);
   if(answer&&member.action==='Hurt'&&!answer.move.hit)this.particles(member.p,colorsOf(answer.move.type),member.actionTime);
   if(member.foe?.state==='hurt'&&!play?.move.hit)this.particles(member.foe.p,colorsOf(play?.move.type||species.element),member.foe.elapsed);
   if(member.trap&&member.actionTime<HURT_SPARKS)this.particles(member.p,colorsOf('normal'),member.actionTime);
   if(member.scene.act==='wait')this.bubble(Math.round(member.p.x),Math.round(member.p.y),bubble);
  }
 }
 sprite(species:Species,wanted:string,time:number,direction:number,p:Point,required=true,waterline=false):Attachment|undefined{
  const sheetOf=(action:string)=>this.load(species.animations[action].file,required&&REQUIRED_SHEETS.includes(action));
  const ready=sheetOf(wanted),sheet=ready??sheetOf('Idle');if(!sheet)return;
  const anim=species.animations[ready?wanted:'Idle'],f=this.still()?0:frameAt(anim,time),row=anim.rows===1?0:direction,anchor=anim.anchors[row][f],head=anim.heads?.[row]?.[f]??anchor;
  const left=Math.round(p.x)-anchor[0],top=Math.round(p.y)-anchor[1],height=waterline?Math.min(anim.h,anchor[1]-WATERLINE):anim.h;
  this.ctx.drawImage(sheet,f*anim.w,row*anim.h,anim.w,height,left,top,anim.w,height);
  return {ground:p,head:{x:left+head[0],y:top+head[1]}};
 }
 dummy(p:Point,hit:boolean,elapsed:number):Attachment{
  const {ctx,pack}=this;
  if(pack.dummy){const anim=pack.dummy.animations[hit?'Hurt':'Idle'],row=anim.rows===1?0:6,f=frameAt(anim,elapsed),sheet=this.load(anim.file,true),anchor=anim.anchors[row][f];if(sheet)ctx.drawImage(sheet,f*anim.w,row*anim.h,anim.w,anim.h,Math.round(p.x-anchor[0]),Math.round(p.y-anchor[1]),anim.w,anim.h);const head=anim.heads?.[row]?.[f]||anchor;return {ground:p,head:{x:p.x-anchor[0]+head[0],y:p.y-anchor[1]+head[1]}};}
  ctx.fillStyle='#403121';ctx.fillRect(p.x-1,p.y-21,3,22);ctx.fillRect(p.x-10,p.y-16,20,3);
  ctx.fillStyle=hit?'#fff0a8':'#c6a562';ctx.fillRect(p.x-6,p.y-28,13,12);
  ctx.fillStyle='#7a512e';ctx.fillRect(p.x-3,p.y-25,7,6);ctx.fillStyle='#e5cf88';ctx.fillRect(p.x-1,p.y-23,3,2);
  ctx.fillStyle='#5e4731';ctx.fillRect(p.x-5,p.y,11,2);
  if(hit){ctx.fillStyle='#fff4be';ctx.fillRect(p.x-10,p.y-31,2,3);ctx.fillRect(p.x+10,p.y-25,3,2);}
  return {ground:p,head:{x:p.x,y:p.y-28}};
 }
 effect(play:EffectPlay,user:Attachment,target:Attachment,direction:number,arc:boolean){
  const effect=this.pack.moves!.effects[play.id],sheet=this.load(effect.file,false);if(!sheet)return;
  const body=(on:Attachment)=>({x:(on.head.x+on.ground.x)/2,y:(on.head.y+on.ground.y)/2});
  const on=play.at==='target'?target:user,to=body(target),t=play.progress;
  const at=play.at==='flight'?{x:user.head.x+(to.x-user.head.x)*t,y:user.head.y+(to.y-user.head.y)*t-(arc?Math.sin(Math.PI*t)*16:0)}:effect.attach==='body'?body(on):on[effect.attach];
  const row=effect.rows===1?0:direction,f=frameAt({durations:effect.durations[row]},play.elapsed);
  this.ctx.drawImage(sheet,f*effect.w,row*effect.h,effect.w,effect.h,Math.round(at.x-effect.origin[0]),Math.round(at.y-effect.origin[1]),effect.w,effect.h);
 }
 bubble(x:number,y:number,text:string){
  const {ctx}=this;ctx.fillStyle='#f7e8b6';ctx.fillRect(x-6,y-38,13,14);ctx.fillRect(x-2,y-24,4,3);
  ctx.fillStyle='#432e24';ctx.font='bold 12px monospace';ctx.textAlign='center';ctx.fillText(text,x+1,y-27);
 }
 particles(target:Point,color:string[],hurtTime:number){
  const {ctx}=this,spread=5+Math.floor(hurtTime/35);ctx.fillStyle=color[0];
  for(let n=0;n<6;n++){const angle=n*Math.PI/3;ctx.fillRect(Math.round(target.x+Math.cos(angle)*spread),Math.round(target.y-12+Math.sin(angle)*spread),2,3);}
  ctx.fillStyle=color[1];ctx.fillRect(target.x-2,target.y-14,4,4);
 }
 shadow(x:number,y:number){const {ctx}=this;ctx.fillStyle='#17252355';ctx.beginPath();ctx.ellipse(x,y,7,2,0,0,Math.PI*2);ctx.fill();}
 ring(x:number,y:number){const {ctx}=this;ctx.strokeStyle='#fff2a8';ctx.lineWidth=1;ctx.beginPath();ctx.ellipse(x,y+1,12,4,0,0,Math.PI*2);ctx.stroke();}
 private foe(foe:Foe):Attachment|undefined{
  const {ctx}=this,ground=foe.p,known=foe.species&&!this.broken.has(foe.species.animations.Idle.file)?foe.species:undefined;
  ctx.globalAlpha=foe.state==='fainting'?Math.max(0,1-foe.elapsed/faintLength(foe.species)):foe.opacity;
  this.shadow(ground.x,ground.y);
  const action=foe.state==='fainting'&&known?.animations.Faint?'Faint':foe.state==='idle'?foe.action:'Hurt';
  const drawn=known?this.sprite(known,known.animations[action]?action:'Idle',foe.state==='idle'?foe.actionTime:foe.elapsed,foe.direction,ground,false):this.dummy(ground,foe.state!=='idle',foe.elapsed);
  ctx.globalAlpha=1;return drawn;
 }
 private member(member:Member,species:Species,ringed:boolean):Attachment{
  const {ctx,pack}=this,{x,y}=member.p,crossing=crossingOf(species,pack.dungeons!,pack.types),swimming=member.overPool&&crossing==='swim';
  ctx.globalAlpha=(member.scene.faded?.45:1)*member.opacity;
  if(ringed)this.ring(Math.round(x),Math.round(y));
  if(!swimming)this.shadow(Math.round(x),Math.round(y));
  const drawn=this.sprite(species,member.action,member.actionTime,member.direction,{x,y:y-member.lift-(crossing==='float'?HOVER:0)},!member.partnerOf,swimming);
  if(swimming){ctx.strokeStyle='#e8f7ffcc';ctx.lineWidth=1;ctx.beginPath();ctx.ellipse(Math.round(x),Math.round(y)-WATERLINE,9,2,0,0,Math.PI*2);ctx.stroke();}
  ctx.globalAlpha=1;return drawn??{ground:member.p,head:{x,y:y-20}};
 }
}

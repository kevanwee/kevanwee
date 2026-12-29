import {nextMove,playMove,HURT,type EffectPlay,type Play,type Stance} from './battle';
import {MOST_HELPERS,type Agent} from './agent';
import {crosses,crossingOf,type Pools} from './dungeons';
import {POOL,TILE,reach,seeded,tileAt,GROUND,type Floor,type Reach,type Room,type Tile} from './floor';
import {movesFor,type Move,type MoveSet} from './moves';
import {trainingAt,trainingPeriod} from './training';
import {facing,type Pack,type Point,type Species} from './world';
type Cue='hit'|'foeFaint'|'faint'|'trap'|'down'|'up'|'warp'|'attention';
export type Act='rest'|'explore'|'scout'|'battle'|'browse'|'plan'|'wait';
export interface Scene {place:'base'|'dungeon';act:Act;stance:Stance;faded:boolean}
export interface Performed {move:Move;effects:EffectPlay[]}
export interface Foe {id:number;species?:Species;tile:Tile;p:Point;direction:number;opacity:number;hits:number;state:'idle'|'hurt'|'fainting';elapsed:number;action:string;actionTime:number;play?:Performed}
export interface Seen {started:number;errors:number;turns:Record<Stance,number>}
export interface Member {id:string;species:Species;partnerOf?:string;p:Point;tile:Tile;direction:number;walking:boolean;overPool:boolean;trap:boolean;opacity:number;lift:number;scene:Scene;leaving:boolean;arrived:boolean;action:string;actionTime:number;play?:Performed;foe?:Foe}
export interface Noise {by:string;cue?:Cue;move?:string;effect?:string}
export interface Teammate {agent:Agent;species:Species;uncertain:boolean;helpers:number}
type Exit='stairs'|'faint'|'warp';
interface Lingering {act:Act;stance:Stance;left:number}
type Doing=Act|'follow'|'leave';
interface Body extends Member {sounded:Set<string>;parent?:string;followed?:string;toolOpen:boolean;lingering?:Lingering;errors:number;trapped?:number;exit:Exit;ending:number;span:number;moves?:MoveSet;overPools:boolean;seed:number;doing?:Doing;goal?:Tile;next?:Tile;route:Tile[];visited:Set<Room>;picks:number;paused:number;striking?:number;stance:Stance;landed:boolean;target?:Wild;gone:number;present:number;held:number}
interface Wild extends Foe {route:Tile[];left?:Tile;rest:number;turn:boolean;striking?:number;sounded:Set<string>}
export const OUT_OF_SIGHT=14,LINGER=1600,TRAP_TIME=1200,WARP_TIME=700,FAINT_TIME=700;
const SPEED=72,RETURN_SPEED=160,EXPLORE_PAUSE=600,SCOUT_PAUSE=1200,NEXT_FOE=600,FOE_READY=300,FOE_RETURNS=2500,FOES_PER_ROOM=2,CLEAR_OF_FOES=3,FOE_OFFSET=5,BESIDE=1,FAR=3,HITS_TO_FAINT=3,LONGEST_FAINT=1500,ARRIVAL=1000;
const STROLL_SPEED=40,STROLL=6,VISITS=.25,SHORTEST_REST=500,LONGEST_REST=2500,CLEAR_OF_STAIRS=2;
const CALM={state:'idle',action:'Idle',actionTime:0,play:undefined,striking:undefined,turn:false} as const;
const YIELD=400,GIVE_UP=5000,BACK_OFF=4,ELBOW_ROOM=1;
const FADE=300,RISE=40,FOLLOW_COST=3,UNSEEN=.75,FALLEN_BEHIND=3;
const EXITS:Partial<Record<Agent['outcome'],Exit>>={failed:'faint',interrupted:'warp'};
const TOWARDS_VIEWER=0,TOWARDS_FOE=2,TOWARDS_AGENT=6,DIRECTIONS=8;
const SCENES:Record<Agent['activity'],Act>={idle:'rest',working:'explore',reading:'scout',editing:'battle',running:'battle',browsing:'browse',planning:'plan',delegating:'explore'};
const stanceOf=(activity:Agent['activity']):Stance=>activity==='running'?'strong':'ordinary';
const AROUND=[-1,0,1].flatMap(dx=>[-1,0,1].map(dy=>[dx,dy]));
const NEARBY=[-2,-1,0,1,2].flatMap(dx=>[-2,-1,0,1,2].map(dy=>[dx,dy]));
const key=(tile:Tile)=>tile.x+':'+tile.y;
const center=(tile:Tile):Point=>({x:tile.x*TILE+TILE/2,y:tile.y*TILE+TILE/2});
const standing=(tile:Tile):Point=>{const {x,y}=center(tile);return {x:x+FOE_OFFSET,y};};
const occupied=({tile,left}:Wild)=>left?[tile,left]:[tile];
const whereabouts=({tile,next}:Body)=>next?[tile,next]:[tile];
const alongside=(tile:Tile,span:number)=>Array.from({length:span+1},(_,n)=>({x:tile.x+n,y:tile.y}));
const apart=(one:Tile,other:Tile)=>Math.max(Math.abs(one.x-other.x),Math.abs(one.y-other.y));
const crowds=(step:Tile,from:Tile,others:Tile[])=>others.some(other=>apart(step,other)<=ELBOW_ROOM&&apart(step,other)<=apart(from,other));
const interior=(room:Room)=>Array.from({length:(room.w-2)*(room.h-2)},(_,n)=>({x:room.x+1+n%(room.w-2),y:room.y+1+Math.floor(n/(room.w-2))}));
const inside=(tile:Tile,room:Room)=>tile.x>=room.x&&tile.x<room.x+room.w&&tile.y>=room.y&&tile.y<room.y+room.h;
const hash=(text:string)=>[...text].reduce((n,letter)=>Math.imul(n,31)+letter.charCodeAt(0)>>>0,7);
export function sceneOf(agent:Agent,uncertain:boolean):Scene{
 return {place:agent.activity==='idle'?'base':'dungeon',act:uncertain||agent.attention!=='none'?'wait':SCENES[agent.activity],stance:stanceOf(agent.activity),faded:uncertain};
}
export function faintLength(species:Species|undefined){
 const faint=species?.animations.Faint;
 return faint?Math.min(LONGEST_FAINT,faint.durations.reduce((sum,ticks)=>sum+ticks,0)*1000/60):FAINT_TIME;
}
export class Crew {
 readonly members=new Map<string,Member>();
 private readonly bodies=this.members as Map<string,Body>;
 private readonly ground:Tile[];private readonly lairs:Set<string>;private readonly random:()=>number;private readonly population:number;private away=0;private arrivals=0;
 foes:Foe[]=[];private get wilds(){return this.foes as Wild[];}
 private taken=new Set<number|undefined>();private met:number[]=[];private noises:Noise[]=[];
 constructor(private readonly floor:Floor,private readonly pools:Pools,private readonly pack:Pack,private wild:Species[],private readonly seen:Map<string,Seen>=new Map()){
  this.ground=floor.rooms.flatMap(room=>Array.from({length:room.w*room.h},(_,n)=>({x:room.x+n%room.w,y:room.y+Math.floor(n/room.w)})));
  this.lairs=new Set(floor.rooms.flatMap(room=>interior(room).map(key)));
  this.random=seeded(floor.tiles.reduce((hash,tile)=>Math.imul(hash,31)+tile>>>0,7));
  for(let round=0;round<FOES_PER_ROOM;round++)for(const room of floor.rooms){
   const tile=this.lair(room);if(tile)this.foes.push(this.foeAt(tile,1));
  }
  this.population=this.foes.length;
 }
 sync(team:Teammate[]){
  const present=new Set(team.map(({agent})=>agent.id));
  for(const [id,{partnerOf}] of this.bodies)if(!present.has(partnerOf??id))this.bodies.delete(id);
  for(const id of this.seen.keys())if(!present.has(id))this.seen.delete(id);
  for(const {agent,species,uncertain} of team){
   const scene=sceneOf(agent,uncertain),before=this.seen.get(agent.id);let body=this.bodies.get(agent.id);
   const shown=before&&(body||scene.place==='dungeon')?Math.min(before.errors,agent.errors):agent.errors;
   this.seen.set(agent.id,{started:agent.started,errors:shown,turns:before?.turns??{ordinary:0,strong:0}});
   if(!body){
    if(scene.place==='base')continue;
    body=this.arrive(agent.id,scene,species);this.bodies.set(agent.id,body);this.sound(body,{cue:'down'});
   }
   if(body.species!==species)this.become(body,species);
   body.scene=scene;body.parent=agent.parent;body.leaving=scene.place==='base';body.toolOpen=agent.activity!=='working';
   const exit=EXITS[agent.outcome]??'stairs';if(exit!==body.exit){body.exit=exit;if(body.doing==='leave')body.doing=undefined;}
   if(before&&agent.latest&&agent.started>before.started)body.lingering={act:SCENES[agent.latest],stance:stanceOf(agent.latest),left:LINGER};
   body.errors=agent.errors;
  }
  this.accompany(team);
  for(const foe of this.foes)if(foe.species&&this.taken.has(foe.species.dex))Object.assign(foe,CALM,{species:this.newcomer(),elapsed:0,hits:0});
 }
 private accompany(team:Teammate[]){
  const own=new Set(team.map(({species})=>species.dex)),partners=[...this.bodies.values()].filter(body=>body.partnerOf);
  const reported=new Set(team.map(({agent})=>agent.parent));
  this.taken=new Set([...own,...partners.map(({species})=>species.dex)]);
  for(const partner of partners)if(own.has(partner.species.dex)){
   const other=this.newcomer();
   if(other){this.become(partner,other);this.taken.add(other.dex);}else this.bodies.delete(partner.id);
  }
  for(const {agent,helpers} of team){
   const parent=this.bodies.get(agent.id);
   for(let n=1;n<=MOST_HELPERS;n++){
    const id=agent.id+'>'+n,wanted=n<=helpers&&!!parent&&!parent.leaving;let partner=this.bodies.get(id);
    if(!partner&&wanted){
     const species=this.newcomer();if(!species)break;
     partner=this.arrive(id,parent.scene,species);partner.partnerOf=agent.id;this.bodies.set(id,partner);this.taken.add(species.dex);
    }
    if(!partner)continue;
    if(!wanted&&reported.has(agent.id)){this.bodies.delete(id);continue;}
    partner.leaving=!wanted;if(parent)partner.scene={place:'dungeon',act:'explore',stance:'ordinary',faded:parent.scene.faded};
   }
  }
 }
 populate(wild:Species[]){
  this.wild=wild;
  for(const foe of this.foes)foe.species??=this.newcomer();
 }
 heard(){const {noises}=this;this.noises=[];return noises;}
 private sound(body:Body,noise:Omit<Noise,'by'>){this.noises.push({by:body.id,...noise});}
 step(delta:number){
  this.ageFoes(delta);for(const body of [...this.bodies.values()])this.advance(body,delta);
  const sought=new Set([...this.bodies.values()].map(({target})=>target));
  for(const foe of this.wilds)if(foe.turn&&!sought.has(foe))Object.assign(foe,CALM);
 }
 settle(still=false){
  this.noises=[];for(const foe of this.wilds)Object.assign(foe,CALM,{elapsed:0,opacity:1,p:standing(foe.tile),left:undefined,route:[]});
  const bodies=[...this.bodies.values()],led=bodies.filter(body=>this.leaderOf(body));
  for(const body of [...bodies.filter(body=>!led.includes(body)),...led]){
   if(body.leaving){this.bodies.delete(body.id);continue;}
   body.arrived=true;body.lingering=undefined;if(still)this.acknowledge(body);body.trapped=undefined;body.trap=false;this.begin(body,this.wanted(body));if(body.doing==='follow')this.follow(body);
   if(body.span&&!body.target)this.choose(body);
   if(body.goal){body.tile=body.goal;body.p=center(body.goal);body.next=undefined;}
   body.route=[];body.walking=false;body.striking=undefined;body.play=undefined;
   if(body.target)this.engage(body,body.target);
   this.show(body,'Idle',0);this.place(body);
  }
 }
 private landing(){
  const paths=reach(this.floor,this.floor.stairs,false),others=[...this.bodies.values()].flatMap(whereabouts);
  const clear=[this.floor.stairs,...this.ground].filter(tile=>Number.isFinite(paths.cost(tile))&&others.every(other=>apart(tile,other)>ELBOW_ROOM));
  return clear.reduce((best,tile)=>paths.cost(tile)<paths.cost(best)?tile:best,clear[0]??this.floor.stairs);
 }
 private arrive(id:string,scene:Scene,species:Species):Body{
  const tile=this.landing(),body:Body={sounded:new Set(),id,p:center(tile),tile,direction:TOWARDS_VIEWER,walking:false,overPool:false,toolOpen:false,trap:false,errors:0,opacity:1,lift:0,exit:'stairs',ending:0,span:0,scene,leaving:false,arrived:false,present:0,action:'Idle',actionTime:0,species,overPools:false,seed:hash(id),route:[],visited:new Set(),picks:0,paused:0,stance:'ordinary',landed:false,gone:0,held:0};
  this.become(body,species);return body;
 }
 private become(body:Body,species:Species){
  body.species=species;body.moves=this.pack.moves&&movesFor(species,this.pack.moves,this.pack.types);
  body.overPools=crosses(crossingOf(species,this.pack.dungeons!,this.pack.types),this.pools);
  body.doing=undefined;body.striking=undefined;
 }
 private begin(body:Body,act:Doing){
  if(body.doing===act)return;
  body.doing=act;body.play=undefined;body.foe=undefined;body.target=undefined;body.striking=undefined;body.gone=0;body.paused=0;body.goal=undefined;body.followed=undefined;body.route=[];body.span=0;body.ending=0;body.opacity=1;body.lift=0;
  if(act==='wait'){if(key(body.tile)===key(this.floor.stairs))this.travel(body,tiles=>tiles);this.makeRoom(body);}
  else this.choose(body);
 }
 private choose(body:Body){
  body.picks++;
  if(body.doing==='leave')this.travel(body,()=>[this.floor.stairs]);
  else if(body.doing==='follow')this.follow(body);
  else if(body.doing==='battle'){if(!this.approach(body,BESIDE))this.explore(body);}
  else if(body.doing==='browse'||body.doing==='plan'){
   if(body.doing==='plan'||!body.moves?.ranged.length||!this.approach(body,FAR))this.travel(body,()=>this.lookouts(body));
  }else this.explore(body);
 }
 private explore(body:Body){
  const paths=this.reachOf(body),free=this.free(body),current=this.floor.rooms.find(room=>inside(body.tile,room));
  const near=[...this.floor.rooms].sort((a,b)=>paths.cost(a)-paths.cost(b));
  if(current)body.visited.add(current);
  if(near.every(room=>body.visited.has(room)))body.visited=new Set(current?[current]:[]);
  const ahead=near.filter(room=>!body.visited.has(room)),room=body.doing==='scout'?current??near[0]:ahead[body.seed%Math.min(2,ahead.length)];
  body.visited.add(room);
  const spots=free.filter(tile=>inside(tile,room)&&key(tile)!==key(body.tile));
  this.travel(body,tiles=>spots.length?[spots[(body.seed+body.picks*37)%spots.length]]:tiles);
 }
 private leaderOf(body:Body){
  const leader=this.bodies.get(body.partnerOf??body.parent??'');
  return leader&&leader!==body&&!leader.leaving?leader:undefined;
 }
 private follow(body:Body){
  const leader=this.leaderOf(body)!,at=leader.next??leader.tile;
  if(body.followed===key(at))return;
  body.followed=key(at);
  const paths=reach(this.floor,at,false),claimed=this.claimed(body);
  const near=NEARBY.map(([dx,dy])=>({x:at.x+dx,y:at.y+dy})).filter(tile=>tileAt(this.floor,tile.x,tile.y)===GROUND&&paths.cost(tile)<FOLLOW_COST),open=near.filter(tile=>!claimed.has(key(tile)));
  if(body.goal&&open.some(tile=>key(tile)===key(body.goal!)))return;
  this.travel(body,()=>open.length?open:near);
 }
 private behind(body:Body){
  const leader=body.doing==='follow'&&this.leaderOf(body);
  return !!leader&&(body.route.length>=2||Math.max(Math.abs(leader.tile.x-body.tile.x),Math.abs(leader.tile.y-body.tile.y))>=FALLEN_BEHIND);
 }
 private fits(tile:Tile,span:number,claimed:Set<string>){return alongside(tile,span).every(at=>!claimed.has(key(at))&&tileAt(this.floor,at.x,at.y)===GROUND);}
 private roomy(tile:Tile,span:number,claimed:Set<string>){return alongside(tile,span).every(at=>!AROUND.some(([dx,dy])=>claimed.has(key({x:at.x+dx,y:at.y+dy}))));}
 private lookouts(body:Body){
  const claimed=this.claimed(body),open=this.ground.filter(tile=>this.fits(tile,0,claimed)),roomy=open.filter(tile=>this.roomy(tile,0,claimed));
  return roomy.length?roomy:open;
 }
 private approach(body:Body,span:number){
  const target=this.opponent(body,span);
  body.target=target;body.span=target?span:0;
  if(target)this.travel(body,()=>[{x:target.tile.x-span,y:target.tile.y}]);
  return target;
 }
 private opponent(body:Body,span:number){
  const paths=this.reachOf(body),busy=new Set([...this.bodies.values()].flatMap(other=>other===body?[]:other.target??[]));
  const options=this.wilds.filter(foe=>foe.state!=='fainting'&&!busy.has(foe)&&this.lairs.has(key(foe.tile))).flatMap(foe=>{
   const claimed=this.claimed(body,foe),spot={x:foe.tile.x-span,y:foe.tile.y};
   return this.fits(spot,span,claimed)&&this.roomy(spot,span,claimed)&&Number.isFinite(paths.cost(spot))?[{foe,cost:paths.cost(spot)}]:[];
  });
  return options.sort((a,b)=>a.cost-b.cost)[0]?.foe;
 }
 private lair(room:Room){
  const bodies=[...this.bodies.values()],routes=new Set(bodies.flatMap(body=>[...body.route,...alongside(body.goal??body.tile,body.span)]).map(key));
  const free=interior(room).filter(tile=>!routes.has(key(tile))&&apart(tile,this.floor.stairs)>=CLEAR_OF_FOES&&this.foes.every(foe=>apart(tile,foe.tile)>=CLEAR_OF_FOES)&&bodies.every(body=>apart(tile,body.tile)>=OUT_OF_SIGHT));
  return free[Math.floor(this.random()*free.length)];
 }
 private foeAt(tile:Tile,opacity:number):Wild{
  return {...CALM,id:this.arrivals++,species:this.newcomer(),tile,p:standing(tile),direction:Math.floor(this.random()*DIRECTIONS),opacity,hits:0,elapsed:0,route:[],rest:this.random()*LONGEST_REST,sounded:new Set()};
 }
 private engage(body:Body,foe:Foe){body.direction=TOWARDS_FOE;body.foe=foe;foe.direction=TOWARDS_AGENT;foe.elapsed=0;}
 private travel(body:Body,options:(free:Tile[])=>Tile[]){
  const paths=this.reachOf(body);let goal=body.next??body.tile,best=Infinity;
  for(const tile of options(this.free(body))){const cost=paths.cost(tile);if(cost<best){best=cost;goal=tile;}}
  body.goal=goal;body.route=paths.path(goal);
 }
 private reachOf(body:Body,avoided:Tile[]=[]):Reach{
  const from=body.next??body.tile;
  return reach(this.floor,from,body.overPools||tileAt(this.floor,from.x,from.y)===POOL,[...this.wilds.flatMap(occupied).filter(tile=>this.lairs.has(key(tile))),...avoided]);
 }
 private room(body:Body){
  const team=[...this.bodies.values()].filter(other=>other!==body).flatMap(whereabouts),wild=this.wilds.filter(foe=>foe!==body.target).flatMap(occupied);
  const {target}=body,squeezing=body.doing==='leave'&&body.held>=YIELD,near=(step:Tile)=>{
   if(target&&apart(step,target.tile)<=ELBOW_ROOM&&step.x>=target.tile.x)return true;
   return crowds(step,body.tile,wild)||(squeezing?team.some(other=>apart(step,other)===0||apart(step,other)===1&&apart(body.tile,other)===1&&step.x!==body.tile.x&&step.y!==body.tile.y):crowds(step,body.tile,team));
  };
  return {others:[...team,...wild],near};
 }
 private yields(body:Body,delta:number){
  if(body.next||!body.route.length)return false;
  const {others,near}=this.room(body);
  if(!near(body.route[0])){if(body.doing!=='leave')body.held=0;return false;}
  const {target}=body,beyond=target?AROUND.filter(([dx])=>dx>=0).map(([dx,dy])=>({x:target.tile.x+dx,y:target.tile.y+dy})):[];
  const around=this.reachOf(body,[...beyond,...others.flatMap(other=>AROUND.map(([dx,dy])=>({x:other.x+dx,y:other.y+dy})))]);
  if(body.goal&&Number.isFinite(around.cost(body.goal))){body.route=around.path(body.goal);if(body.route.length&&!near(body.route[0]))return false;}
  body.held+=delta;body.walking=false;this.show(body,'Idle',delta);
  if(body.doing==='leave'){if(body.held>=GIVE_UP)body.exit='warp';return true;}
  if(body.held>=YIELD){
   const refuge=this.free(body).filter(tile=>around.cost(tile)>=BACK_OFF&&Number.isFinite(around.cost(tile)));
   if(refuge.length){body.held=0;body.target=undefined;body.span=0;body.goal=refuge[Math.floor(this.random()*refuge.length)];body.route=around.path(body.goal);}
  }
  return true;
 }
 private spotsOf(body:Body){
  const spots=body.goal?[body.goal]:body.next?[body.tile,body.next]:[body.tile];
  return spots.flatMap(tile=>alongside(tile,body.span)).map(key);
 }
 private claimed(body:Body,except=body.target){
  return new Set([key(this.floor.stairs),...this.wilds.flatMap(foe=>foe===except?[]:occupied(foe).map(key)),...[...this.bodies.values()].flatMap(other=>other===body?[]:this.spotsOf(other))]);
 }
 private makeRoom(body:Body){
  const taken=this.spotsOf(body);
  for(const other of this.bodies.values())if(other!==body&&other.doing!=='wait'&&other.doing!=='leave'&&this.spotsOf(other).some(spot=>taken.includes(spot))){other.doing=undefined;other.striking=undefined;}
 }
 private free(body:Body){
  const claimed=this.claimed(body),free=this.ground.filter(tile=>!claimed.has(key(tile)));
  const roomy=free.filter(tile=>!AROUND.some(([dx,dy])=>claimed.has(key({x:tile.x+dx,y:tile.y+dy}))));
  return roomy.length?roomy:free;
 }
 private wanted(body:Body):Doing{
  if(body.leaving)return 'leave';
  const act=body.scene.act!=='wait'&&!body.toolOpen&&body.lingering?body.lingering.act:body.scene.act;
  return act==='explore'&&this.leaderOf(body)?'follow':act;
 }
 private advance(body:Body,delta:number){
  const act=this.wanted(body);
  if(!body.leaving)body.present+=delta;
  body.arrived||=body.present>=ARRIVAL;
  if(this.sprung(body,act,delta))return;
  if(act==='wait'||body.striking===undefined)this.begin(body,act);
  if(body.doing==='leave'&&body.exit!=='stairs'){this.end(body,delta);return;}
  if(body.doing==='follow'&&act==='follow')this.follow(body);
  const halted=body.doing==='wait'&&!body.goal;
  if(!halted&&(body.next||body.route.length)){if(!this.yields(body,delta))this.walk(body,delta);this.place(body);return;}
  body.walking=false;
  if(body.lingering&&(body.lingering.left-=delta)<=0)body.lingering=undefined;
  if(body.doing==='leave'){this.sound(body,{cue:'up'});this.bodies.delete(body.id);return;}
  if(body.span){this.fight(body,delta);return;}
  if(body.doing==='wait'){body.direction=TOWARDS_VIEWER;this.show(body,'Idle',delta);return;}
  if(body.doing==='follow'){this.show(body,'Idle',delta);return;}
  if(body.doing==='plan'||body.doing==='browse'){
   const gesture=body.doing==='plan'?'Nod':'LookUp';if(body.doing==='plan')body.direction=TOWARDS_VIEWER;
   this.show(body,body.species.animations[gesture]?gesture:'Idle',delta);return;
  }
  const scouting=body.doing==='scout';
  this.show(body,scouting&&body.species.animations.LookUp?'LookUp':'Idle',delta);body.paused+=delta;
  if(body.paused>=(scouting?SCOUT_PAUSE:EXPLORE_PAUSE)){body.paused=0;this.choose(body);}
 }
 private end(body:Body,delta:number){
  const fainting=body.exit==='faint',length=fainting?faintLength(body.species):WARP_TIME;
  if(!body.ending)this.sound(body,{cue:fainting?'faint':'warp'});
  body.ending+=delta;body.walking=false;
  if(body.ending>=length){this.bodies.delete(body.id);return;}
  body.opacity=fainting?Math.min(1,(length-body.ending)/FADE):1-body.ending/length;body.lift=fainting?0:RISE*body.ending/length;
  const poses=(fainting?['Faint','Hurt']:['Rotate']).filter(pose=>body.species.animations[pose]);
  this.show(body,poses[0]??'Idle',delta);
 }
 private acknowledge(body:Body){const seen=this.seen.get(body.id);if(seen)seen.errors=body.errors;}
 private sprung(body:Body,act:Doing,delta:number){
  if(act==='wait'){body.trapped=undefined;body.trap=false;return false;}
  if(body.trapped===undefined){
   if(body.errors<=(this.seen.get(body.id)?.errors??body.errors)||body.striking!==undefined||body.target?.striking!==undefined)return false;
   body.opacity=1;body.lift=0;
   if(body.next){const {route}=body;body.route=[];this.walk(body,delta);body.route=route;this.place(body);return true;}
   this.acknowledge(body);this.sound(body,{cue:'trap'});body.trapped=0;body.play=undefined;body.walking=false;body.trap=!body.overPool;
  }else body.trapped+=delta;
  if(body.trapped>=TRAP_TIME){body.trapped=undefined;body.trap=false;return false;}
  this.show(body,body.species.animations.Hurt?'Hurt':'Idle',delta);return true;
 }
 private walk(body:Body,delta:number){
  let left=(body.doing==='leave'||body.target||this.behind(body)?RETURN_SPEED:SPEED)*delta/1000;
  while(left>0&&(body.next??=this.stepOf(body))){
   const to=center(body.next),distance=Math.hypot(to.x-body.p.x,to.y-body.p.y);
   if(distance>0)body.direction=facing(body.p,to);
   if(distance<=left){body.p=to;body.tile=body.next;body.next=undefined;left-=distance;}
   else{body.p={x:body.p.x+(to.x-body.p.x)*left/distance,y:body.p.y+(to.y-body.p.y)*left/distance};left=0;}
  }
  body.walking=true;this.show(body,'Walk',delta);
 }
 private stepOf(body:Body){return !body.route.length||!this.room(body).near(body.route[0])?body.route.shift():undefined;}
 private place(body:Body){body.overPool=tileAt(this.floor,Math.floor(body.p.x/TILE),Math.floor(body.p.y/TILE))===POOL;}
 private show(body:Pick<Member,'action'|'actionTime'>,action:string,delta:number){body.actionTime=body.action===action?body.actionTime+delta:0;body.action=action;}
 private newcomer():Species|undefined{
  const allowed=(list:Species[]|undefined)=>(list??[]).filter(species=>!this.taken.has(species.dex));
  const own=allowed(this.wild),cast=own.length?own:allowed(this.pack.wild);
  const standing=new Set(this.foes.map(foe=>foe.species?.dex)),absent=cast.filter(species=>!standing.has(species.dex)),choices=absent.length?absent:cast;
  const recent=this.met.slice(-Math.floor(cast.length*UNSEEN)||this.met.length),fresh=choices.filter(species=>!recent.includes(species.dex!)),options=fresh.length?fresh:choices;
  const species=options[Math.floor(Math.random()*options.length)];
  if(species)this.met=[...this.met,species.dex!].slice(-cast.length);
  return species;
 }
 private fight(body:Body,delta:number){
  if(body.target?.left&&!body.foe){this.show(body,'Idle',delta);return;}
  if(body.target&&!body.foe)this.engage(body,body.target);
  if(body.striking!==undefined)body.striking+=delta;
  else if(body.target?.turn&&body.target.state==='idle'&&body.target.elapsed>=FOE_READY){this.answer(body,body.target,delta);return;}
  else if(!body.foe&&(body.gone+=delta)>=NEXT_FOE){body.gone=0;this.choose(body);return;}
  else if(body.foe?.state==='idle'&&body.foe.elapsed>=FOE_READY){body.striking=0;body.sounded=new Set();body.landed=false;body.stance=!body.toolOpen&&body.lingering?body.lingering.stance:body.scene.stance;}
  if(body.striking===undefined){body.play=undefined;this.show(body,'Idle',delta);return;}
  const {hurt,length}=this.strike(body,body.striking,delta);
  if(hurt&&!body.landed&&body.foe){body.landed=true;body.foe.hits++;this.sound(body,{cue:'hit'});body.foe.state='hurt';body.foe.elapsed=0;}
  if(body.striking>=length){body.striking=undefined;body.play=undefined;this.turnsOf(body)[body.stance]++;if(body.target)body.target.turn=true;}
 }
 private turnsOf(body:Body){return this.seen.get(body.id)!.turns;}
 private strike(body:Body,elapsed:number,delta:number){
  const turn=this.turnsOf(body)[body.stance];
  if(!body.moves){
   const period=trainingPeriod(body.species),attack=trainingAt(body.species,turn*period+elapsed);
   if(attack.attacking){body.action=attack.action;body.actionTime=attack.cycle;}else this.show(body,'Idle',delta);
   return {hurt:attack.hit,length:period};
  }
  const move=nextMove(body.moves,body.doing==='browse'?'ranged':body.stance,turn),play=playMove(body.species,move,this.pack.moves!,body.stance,elapsed);
  this.perform(body,body,move,play,delta);
  return play;
 }
 private perform(actor:Body|Wild,body:Body,move:Move,play:Play,delta:number){
  actor.play={move,effects:play.effects};
  const {sounded}=actor;
  if(!sounded.size)this.sound(body,{move:move.name.toUpperCase().replaceAll(' ','_')});
  sounded.add('move');
  for(const {id,at} of play.effects)if(!sounded.has(at)){sounded.add(at);this.sound(body,{effect:id});}
  if(play.acting){actor.action=play.body;actor.actionTime=play.bodyElapsed;}else this.show(actor,'Idle',delta);
 }
 private answer(body:Body,foe:Wild,delta:number){
  const {species}=foe,known=species&&this.pack.moves&&movesFor(species,this.pack.moves,this.pack.types)?.[body.span>BESIDE?'ranged':'ordinary'];
  if(!known?.length){foe.turn=false;return;}
  if(foe.striking===undefined)foe.sounded=new Set();
  foe.striking=foe.striking===undefined?0:foe.striking+delta;
  const move=known[(foe.id+foe.hits)%known.length],play=playMove(species!,move,this.pack.moves!,'ordinary',foe.striking);
  this.perform(foe,body,move,play,delta);
  if(play.hurt&&!foe.sounded.has('hit')){foe.sounded.add('hit');this.sound(body,{cue:'hit'});}
  this.show(body,play.hurt&&body.species.animations.Hurt?'Hurt':'Idle',delta);
  if(foe.striking>=play.length)Object.assign(foe,CALM,{elapsed:0});
 }
 private ageFoes(delta:number){
  const shunned=this.shunned(),bodies=[...this.bodies.values()].flatMap(whereabouts),stood=new Set([...this.bodies.values()].flatMap(body=>this.spotsOf(body))),taken=new Map(this.wilds.flatMap(foe=>occupied(foe).map(tile=>[key(tile),foe])));
  for(const foe of this.wilds){
   foe.elapsed+=delta;foe.opacity=Math.min(1,foe.opacity+delta/FADE);
   const attacker=[...this.bodies.values()].find(body=>body.target===foe);
   if(foe.state==='hurt'&&foe.elapsed>=HURT){
    foe.state=foe.hits>=HITS_TO_FAINT?'fainting':'idle';foe.elapsed=0;
    if(foe.state==='fainting'&&attacker)this.sound(attacker,{cue:'foeFaint'});
   }else if(foe.state==='fainting'&&foe.elapsed>=faintLength(foe.species)){
    this.foes=this.foes.filter(other=>other!==foe);if(attacker)attacker.target=attacker.foe=undefined;
   }else if(foe.state==='idle'&&foe.striking===undefined)this.roam(foe,delta,!!attacker,shunned,next=>stood.has(key(next))||(taken.get(key(next))??foe)!==foe||crowds(next,foe.tile,[...bodies,...this.wilds.filter(other=>other!==foe).flatMap(occupied)]),next=>{taken.set(next,foe);});
  }
  this.away=this.foes.length<this.population?this.away+delta:0;
  if(this.away<FOE_RETURNS)return;
  this.away=0;
  const lairs=this.floor.rooms.flatMap(room=>this.lair(room)??[]);
  if(lairs.length)this.foes.push(this.foeAt(lairs[Math.floor(this.random()*lairs.length)],0));
 }
 private shunned():Map<string,Tile>{
  const near=(tile:Tile,by:number[][])=>by.map(([dx,dy])=>({x:tile.x+dx,y:tile.y+dy}));
  const bodies=[...this.bodies.values()].flatMap(({tile,next,goal,span,route})=>[...[tile,next??tile,...alongside(goal??tile,span)].flatMap(at=>near(at,AROUND)),...route]);
  return new Map([...near(this.floor.stairs,NEARBY),...bodies].map(tile=>[key(tile),tile]));
 }
 private roam(foe:Wild,delta:number,sought:boolean,shunned:Map<string,Tile>,blocked:(next:Tile)=>boolean,take:(next:string)=>void){
  let left=STROLL_SPEED*delta/1000,walked=false;
  if(sought)foe.route=[];
  while(left>0){
   if(!foe.left){
    const next=foe.route.shift();
    if(!next||blocked(next)||this.lairs.has(key(next))&&shunned.has(key(next))){foe.route=[];break;}
    foe.left=foe.tile;foe.tile=next;take(key(next));
   }
   const to=standing(foe.tile),distance=Math.hypot(to.x-foe.p.x,to.y-foe.p.y);
   foe.direction=facing(foe.p,to);walked=true;
   if(distance<=left){foe.p=to;foe.left=undefined;left-=distance;}
   else{foe.p={x:foe.p.x+(to.x-foe.p.x)*left/distance,y:foe.p.y+(to.y-foe.p.y)*left/distance};left=0;}
  }
  this.show(foe,walked?'Walk':'Idle',delta);
  if(!walked&&!sought&&(foe.rest-=delta)<=0)this.stroll(foe,shunned);
 }
 private stroll(foe:Wild,shunned:Map<string,Tile>){
  const others=this.wilds.filter(other=>other!==foe);
  const pick=<T>(list:T[])=>list[Math.floor(this.random()*list.length)],bound=(other:Wild)=>other.route.at(-1)??other.tile;
  const here=this.floor.rooms.find(room=>inside(foe.tile,room)),crowd=(room:Room)=>others.filter(other=>inside(bound(other),room)).length;
  const elsewhere=this.floor.rooms.filter(room=>room!==here&&(!here||crowd(room)<=crowd(here)+1));
  const room=(!here||this.random()<VISITS)&&pick(elsewhere)||here;
  foe.rest=SHORTEST_REST+this.random()*(LONGEST_REST-SHORTEST_REST);
  if(!room)return;
  const paths=reach(this.floor,foe.tile,false,[...shunned.values(),...others.flatMap(occupied)]);
  const spots=interior(room).filter(tile=>paths.cost(tile)>0&&paths.cost(tile)<=(room===here?STROLL:Number.MAX_VALUE)&&others.every(other=>apart(tile,bound(other))>=CLEAR_OF_FOES));
  if(spots.length)foe.route=paths.path(pick(spots));
 }
}

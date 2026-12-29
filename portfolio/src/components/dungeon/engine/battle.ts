import type {Effect,Move,MoveData,MoveSet} from './moves';
import type {Species} from './world';
export type Stance='ordinary'|'strong';
export interface EffectPlay {id:string;at:'user'|'target'|'flight';elapsed:number;progress:number}
export interface Play {body:string;bodyElapsed:number;acting:boolean;effects:EffectPlay[];hurt:boolean;hurtTime:number;length:number}
export const HURT=230;
const FLIGHT=220,PAUSE=500,SHORTEST_MOVE=1600,LONGEST_EFFECT=2000;
const milliseconds=(ticks:number[])=>ticks.reduce((sum,tick)=>sum+tick,0)*1000/60;
const effectLength=(effect:Effect)=>Math.min(LONGEST_EFFECT,Math.max(...effect.durations.map(milliseconds)));
export function nextMove(set:MoveSet,kind:keyof MoveSet,turn:number):Move{
 return set[kind][turn%set[kind].length];
}
export function playMove(species:Pick<Species,'animations'>,move:Move,data:MoveData,stance:Stance,elapsed:number):Play {
 const charge=stance==='strong'?species.animations.Charge:undefined,chargeLength=charge?milliseconds(charge.durations):0;
 const name=species.animations[move.body]?move.body:'Attack',body=species.animations[name],bodyLength=milliseconds(body.durations);
 const bodyStart=Math.max(chargeLength,move.cast?effectLength(data.effects[move.cast]):0);
 const contact=bodyStart+milliseconds(body.durations.slice(0,body.hit)),impact=contact+(move.projectile?FLIGHT:0);
 const effects:EffectPlay[]=[],ends=[bodyStart+bodyLength,impact+HURT];
 const show=(id:string|undefined,at:EffectPlay['at'],start:number)=>{
  if(!id)return;
  const effect=data.effects[id],length=effectLength(effect),shownFor=at==='flight'?FLIGHT:length,time=elapsed-start;
  ends.push(start+shownFor);
  if(time>=0&&time<shownFor)effects.push({id,at,elapsed:effect.loop?time:Math.min(time,length-1),progress:time/shownFor});
 };
 show(move.cast,'user',0);show(move.attack,'user',contact);show(move.projectile,'flight',contact);show(move.hit,'target',impact);
 const charging=elapsed<chargeLength,bodyElapsed=charging?elapsed:Math.max(0,elapsed-bodyStart),hurt=elapsed>=impact&&elapsed<impact+HURT;
 return {body:charging?'Charge':name,bodyElapsed,acting:charging||elapsed>=bodyStart&&elapsed<bodyStart+bodyLength,effects,hurt,hurtTime:hurt?elapsed-impact:0,length:Math.max(SHORTEST_MOVE,Math.max(...ends)+PAUSE)};
}

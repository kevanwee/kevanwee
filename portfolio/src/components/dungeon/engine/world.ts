import type {MoveData} from './moves';
import type {DungeonData} from './dungeons';
export type GameTypes=Record<string,string[]>;
export interface Point {x:number;y:number}
export interface Animation {file:string;w:number;h:number;rows:number;durations:number[];anchors:number[][][];heads?:number[][][];hit:number}
export interface Species {id:string;name:string;artists:string[];element?:string;dex?:number;animations:Record<string,Animation>}
export interface Pack {sprites:Species[];wild?:Species[];dummy?:Species;moves?:MoveData;dungeons?:DungeonData;types?:GameTypes}
export function facing(a:Point,b:Point){return ((Math.round((90-Math.atan2(b.y-a.y,b.x-a.x)*180/Math.PI)/45)%8)+8)%8;}
export function frameAt(anim:Pick<Animation,'durations'>,elapsed:number){
 const total=anim.durations.reduce((a,b)=>a+b,0);
 let tick=(elapsed*60/1000)%total;
 for(let i=0;i<anim.durations.length;i++){if(tick<anim.durations[i])return i;tick-=anim.durations[i];}
 return 0;
}

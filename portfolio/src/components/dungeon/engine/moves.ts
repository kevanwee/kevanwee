import type {GameTypes,Species} from './world';
export interface Effect {file:string;w:number;h:number;rows:number;durations:number[][];origin:number[];attach:'head'|'body'|'ground';loop:boolean}
export interface Move {name:string;type:string;power:number;body:string;cast?:string;attack?:string;hit?:string;projectile?:string;arc:boolean}
export interface MoveData {version:1;revision:string;credit:string;effects:Record<string,Effect>;moves:Record<string,Move>;learnsets:Record<string,string[]>;byType:Record<string,string[]>}
export interface MoveSet {ordinary:Move[];strong:Move[];ranged:Move[]}
const ATTACK_POWER=3,ORDINARY_MOVES=5,STRONG_MOVES=3;
const LISTED_AS:Record<string,string>={fairy:'normal'};
const showsEffect=(move:Move)=>!!(move.attack||move.hit||move.projectile);
function spread<T>(list:T[],count:number,start:number):T[]{
 const picks=Math.min(count,list.length);
 return Array.from({length:picks},(_,n)=>list[(start+(picks>1?Math.round(n*(list.length-1)/(picks-1)):0))%list.length]);
}
export function movesFor(species:Pick<Species,'dex'|'element'>,data:MoveData,types?:GameTypes):MoveSet|undefined {
 const dex=String(species.dex??0).padStart(4,'0');
 const attacks=(ids:string[])=>ids.map(id=>data.moves[id]).filter(move=>move.power>=ATTACK_POWER).sort((a,b)=>a.power-b.power);
 const learned=attacks(data.learnsets[dex]??[]);
 const listed=()=>attacks((types?.[dex]??[species.element??'']).flatMap(type=>data.byType[LISTED_AS[type]??type]??[]));
 const candidates=learned.length?learned:listed(),start=learned.length?0:species.dex??0;
 const vividest=candidates.some(showsEffect)?candidates.filter(showsEffect):candidates;
 if(!vividest.length)return;
 const strong=vividest.slice(-Math.max(1,Math.min(STRONG_MOVES,Math.floor(candidates.length/2))));
 const others=candidates.filter(move=>!strong.includes(move));
 const vivid=spread(others.filter(showsEffect),ORDINARY_MOVES,start);
 const ordinary=[...vivid,...spread(others.filter(move=>!showsEffect(move)),ORDINARY_MOVES-vivid.length,start)];
 return {ordinary:ordinary.length?ordinary:strong,strong,ranged:candidates.filter(move=>move.projectile).slice(-STRONG_MOVES)};
}

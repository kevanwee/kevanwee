import type {GameTypes,Species} from './world';
export type Pools='water'|'lava'|'sky';
export type Crossing='walk'|'swim'|'lava'|'float';
export interface Dungeon {id:string;name:string;tileset:string;pools:Pools;wild:number[]}
export interface Tileset {file:string;columns:number;still:number;live:number;frames:number;frameMs:number;lookup:number[]}
export interface DungeonData {version:1;revision:string;credit:string;dungeons:Dungeon[];tilesets:Record<string,Tileset>;stairs:string;trap?:string;movement:Record<string,Crossing>;levitates:number[]}
const ACROSS:Record<Crossing,Pools[]>={walk:[],swim:['water'],lava:['lava'],float:['water','lava','sky']};
export function crossingOf(species:Pick<Species,'dex'|'element'>,data:DungeonData,types?:GameTypes):Crossing {
 const dex=String(species.dex??0).padStart(4,'0'),recorded=data.movement[dex];
 if(recorded)return recorded;
 const own=types?.[dex]??[species.element??''];
 if(own.includes('flying')||data.levitates.includes(species.dex??0))return 'float';
 return own.includes('water')?'swim':own.includes('fire')?'lava':'walk';
}
export const crosses=(crossing:Crossing,pools:Pools)=>ACROSS[crossing].includes(pools);

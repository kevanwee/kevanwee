export const TILE=24,WALL=0,GROUND=1,POOL=2;
export type FloorSize='small'|'medium'|'large';
export interface Tile {x:number;y:number}
export interface Room extends Tile {w:number;h:number}
export interface Floor {w:number;h:number;tiles:Uint8Array;rooms:Room[];stairs:Tile}
export interface Reach {cost(tile:Tile):number;path(to:Tile):Tile[]}
const SHAPES={small:{w:56,h:36,columns:3,rows:3,loops:2,pools:4},medium:{w:76,h:46,columns:4,rows:3,loops:3,pools:6},large:{w:100,h:58,columns:5,rows:4,loops:5,pools:10}};
const EDGE=2,ROOM_GAP=2,MIN_WIDTH=7,MIN_HEIGHT=5,SMALLEST_POOL=6;
const NEIGHBOURS=[[0,1],[1,1],[1,0],[1,-1],[0,-1],[-1,-1],[-1,0],[-1,1]];
const DIAGONAL=Math.SQRT2;
export const sizeFor=(agents:number):FloorSize=>agents<=2?'small':agents<=5?'medium':'large';
export function seeded(seed:number){
 let state=seed>>>0;
 return ()=>{state=state+0x6d2b79f5>>>0;let t=Math.imul(state^state>>>15,state|1);t^=t+Math.imul(t^t>>>7,t|61);return ((t^t>>>14)>>>0)/2**32;};
}
export function generateFloor(seed:number,size:FloorSize):Floor{
 const {w,h,columns,rows,loops,pools}=SHAPES[size],random=seeded(seed),between=(low:number,high:number)=>low+Math.floor(random()*(high-low+1));
 const tiles=new Uint8Array(w*h),rooms:Room[]=[];
 const cellWidth=Math.floor((w-2*EDGE)/columns),cellHeight=Math.floor((h-2*EDGE)/rows);
 const dig=(x:number,y:number)=>{tiles[y*w+x]=GROUND;};
 for(let row=0;row<rows;row++)for(let column=0;column<columns;column++){
  const width=between(MIN_WIDTH,cellWidth-ROOM_GAP),height=between(MIN_HEIGHT,cellHeight-ROOM_GAP);
  const room={x:EDGE+column*cellWidth+between(0,cellWidth-ROOM_GAP-width),y:EDGE+row*cellHeight+between(0,cellHeight-ROOM_GAP-height),w:width,h:height};
  rooms.push(room);
  for(let y=0;y<height;y++)for(let x=0;x<width;x++)dig(room.x+x,room.y+y);
 }
 const dug=(a:number,b:number,put:(n:number)=>void)=>{for(let n=Math.min(a,b);n<=Math.max(a,b);n++)put(n);};
 const corridor=(a:Room,b:Room)=>{
  if(b.x>=a.x+a.w){
   const from=between(a.y+1,a.y+a.h-2),to=between(b.y+1,b.y+b.h-2),bend=between(a.x+a.w,b.x-1);
   dug(a.x+a.w,bend,x=>dig(x,from));dug(from,to,y=>dig(bend,y));dug(bend,b.x-1,x=>dig(x,to));
  }else{
   const from=between(a.x+1,a.x+a.w-2),to=between(b.x+1,b.x+b.w-2),bend=between(a.y+a.h,b.y-1);
   dug(a.y+a.h,bend,y=>dig(from,y));dug(from,to,x=>dig(x,bend));dug(bend,b.y-1,y=>dig(to,y));
  }
 };
 const pairs=rooms.flatMap((_,n)=>[...(n%columns<columns-1?[[n,n+1]]:[]),...(n+columns<rooms.length?[[n,n+columns]]:[])]);
 for(let n=pairs.length-1;n>0;n--){const other=between(0,n);[pairs[n],pairs[other]]=[pairs[other],pairs[n]];}
 const group=rooms.map((_,n)=>n),spare:number[][]=[];
 for(const pair of pairs){
  const [from,to]=pair.map(n=>group[n]);
  if(from===to){spare.push(pair);continue;}
  corridor(rooms[pair[0]],rooms[pair[1]]);group.forEach((id,n)=>{if(id===to)group[n]=from;});
 }
 for(const [a,b] of spare.slice(0,loops))corridor(rooms[a],rooms[b]);
 for(const [a,b] of spare.slice(loops))flood(a,b);
 for(const [a,b] of pairs.slice(0,pools))flood(a,b);
 function flood(a:number,b:number){
  const start={x:Math.round((rooms[a].x+rooms[b].x)/2+(rooms[a].w+rooms[b].w)/4),y:Math.round((rooms[a].y+rooms[b].y)/2+(rooms[a].h+rooms[b].h)/4)};
  const pool=new Set<number>();let {x,y}=start;
  for(let n=0;n<70;n++){
   if(tiles[y*w+x]===WALL)pool.add(y*w+x);
   if(random()<.5)x=Math.max(EDGE,Math.min(w-EDGE-1,Math.max(start.x-4,Math.min(start.x+4,x+between(-1,1)))));
   else y=Math.max(EDGE,Math.min(h-EDGE-1,Math.max(start.y-3,Math.min(start.y+3,y+between(-1,1)))));
  }
  if(pool.size>=SMALLEST_POOL)for(const n of pool)tiles[n]=POOL;
 }
 const home=rooms[between(0,rooms.length-1)];
 return {w,h,tiles,rooms,stairs:{x:home.x+between(1,home.w-2),y:home.y+2}};
}
export const tileAt=(floor:Floor,x:number,y:number)=>x<0||y<0||x>=floor.w||y>=floor.h?WALL:floor.tiles[y*floor.w+x];
export function maskAt(floor:Floor,x:number,y:number):number{
 const own=tileAt(floor,x,y);
 return NEIGHBOURS.reduce((mask,[dx,dy],bit)=>{
  const other=tileAt(floor,x+dx,y+dy);
  return (own===GROUND?other!==WALL:other===own)?mask|1<<bit:mask;
 },own===GROUND?0x200:own===POOL?0x100:0);
}
export function reach(floor:Floor,from:Tile,overPools:boolean,blocked:Tile[]=[]):Reach{
 const costs=new Float64Array(floor.w*floor.h).fill(Infinity),previous=new Int32Array(floor.w*floor.h).fill(-1);
 const passable=floor.tiles.map(tile=>Number(tile===GROUND||overPools&&tile===POOL));
 for(const {x,y} of blocked)if(tileAt(floor,x,y)!==WALL)passable[y*floor.w+x]=0;
 const open=(x:number,y:number)=>x>=0&&y>=0&&x<floor.w&&y<floor.h&&passable[y*floor.w+x]===1;
 const start=from.y*floor.w+from.x,queue=[start];costs[start]=0;
 for(let n=0;n<queue.length;n++){
  const index=queue[n],x=index%floor.w,y=Math.floor(index/floor.w);
  for(const [dx,dy] of NEIGHBOURS){
   if(!open(x+dx,y+dy)||dx&&dy&&!(open(x+dx,y)&&open(x,y+dy)))continue;
   const next=index+dy*floor.w+dx,cost=costs[index]+(dx&&dy?DIAGONAL:1);
   if(cost<costs[next]-1e-9){costs[next]=cost;previous[next]=index;queue.push(next);}
  }
 }
 return {
  cost:tile=>costs[tile.y*floor.w+tile.x],
  path(to){
   const path:Tile[]=[];
   if(!Number.isFinite(costs[to.y*floor.w+to.x]))return path;
   for(let index=to.y*floor.w+to.x;index!==start;index=previous[index])path.unshift({x:index%floor.w,y:Math.floor(index/floor.w)});
   return path;
  }
 };
}
export const route=(floor:Floor,from:Tile,to:Tile,overPools:boolean)=>reach(floor,from,overPools).path(to);

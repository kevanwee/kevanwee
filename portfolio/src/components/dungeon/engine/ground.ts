import type {Tileset} from './dungeons';
import {TILE,maskAt,seeded,type Floor} from './floor';
export interface Painted {canvas:HTMLCanvasElement;live:{x:number;y:number;cell:number}[]}
interface Box {left:number;top:number;right:number;bottom:number}
const blank=(floor:Floor)=>{const canvas=document.createElement('canvas');canvas.width=floor.w*TILE;canvas.height=floor.h*TILE;return canvas;};
export function paintFloor(floor:Floor,tileset:Tileset,sheet:HTMLImageElement,seed:number):Painted{
 const canvas=blank(floor),ctx=canvas.getContext('2d')!,random=seeded(seed),live:Painted['live']=[];
 for(let y=0;y<floor.h;y++)for(let x=0;x<floor.w;x++){
  const variant=Math.floor(random()*4)%3,chunk=tileset.lookup[maskAt(floor,x,y)*3+variant];
  const cell=chunk<tileset.still?chunk:tileset.still+(chunk-tileset.still)*tileset.frames;
  if(chunk>=tileset.still)live.push({x:x*TILE,y:y*TILE,cell});
  stamp(ctx,tileset,sheet,cell,x*TILE,y*TILE);
 }
 return {canvas,live};
}
export function drawLive(ctx:CanvasRenderingContext2D,painted:Painted,tileset:Tileset,sheet:HTMLImageElement,time:number,box:Box){
 const frame=Math.floor(time/tileset.frameMs)%tileset.frames;
 for(const {x,y,cell} of painted.live)if(x+TILE>box.left&&x<box.right&&y+TILE>box.top&&y<box.bottom)stamp(ctx,tileset,sheet,cell+frame,x,y);
}
function stamp(ctx:CanvasRenderingContext2D,tileset:Tileset,sheet:HTMLImageElement,cell:number,x:number,y:number){
 ctx.drawImage(sheet,cell%tileset.columns*TILE,Math.floor(cell/tileset.columns)*TILE,TILE,TILE,x,y,TILE,TILE);
}

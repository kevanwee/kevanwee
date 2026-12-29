import {copyFile,mkdir,rm,writeFile} from 'node:fs/promises';
import {dirname,join,resolve} from 'node:path';
import {loadPack} from '../../../../pmd-agents/src/assets';
import {loadDex,trackerFetch} from '../../../../pmd-agents/src/catalog';
import {cachedFetch,importSpecies,REV,together} from '../../../../pmd-agents/src/importer';
import {movesFor} from '../../../../pmd-agents/src/moves';
import {loadCast} from '../../../../pmd-agents/src/wild';
import type {Species} from '../../../../pmd-agents/src/world';
const PACK=resolve(process.argv[2]),OUTPUTS=process.argv.slice(3).map(path=>resolve(path)),WILD=10;
const DUNGEONS=['tinywoods','mtblaze','frostyforest'];
const TEAM=[
 {id:'eevee',dex:133},{id:'vaporeon',dex:134},{id:'jolteon',dex:135},{id:'flareon',dex:136},{id:'umbreon',dex:197},{id:'sylveon',dex:700},
 {id:'charcadet',dex:935},{id:'fuecoco',dex:909},{id:'psyduck',dex:54,path:'0054/0000/0001'},{id:'diancie',dex:719}
];
const TEAM_ACTIONS=['Idle','Walk','Attack','Sleep','Hurt','Charge'],WILD_ACTIONS=['Idle','Walk','Attack','Hurt','Faint'];
const dexOf=(dex:number)=>String(dex).padStart(4,'0');
const pack=await loadPack(PACK),moves=pack.moves!,dungeons=pack.dungeons!,catalog=await loadDex(PACK,trackerFetch),get=cachedFetch(PACK),names=new TextDecoder().decode(await get('spritebot_credits.txt'));
const drawn=new Map<string,Uint8Array>(),team:Species[]=[];
await together(TEAM,4,async ({id,dex,path})=>{
 const entry=catalog.species.find(species=>species.dex===dex)!;
 const {species,written}=await importSpecies({id,name:entry.name,dex,path:path??entry.forms[0].path,label:'Normal'},get,names);
 for(const {file} of Object.values(species.animations))drawn.set(file,written[file]);
 team[TEAM.findIndex(one=>one.id===id)]=species;
});
const learnsets:Record<string,string[]>={},used=new Set<string>(),idOf=new Map(Object.entries(moves.moves).map(([id,move])=>[move,id]));
const fighter=(species:Species,actions:string[]):Species=>{
 const set=movesFor(species,moves,pack.types)!,known=[...new Set([...set.ordinary,...set.strong,...set.ranged])];
 learnsets[dexOf(species.dex!)]=known.map(move=>idOf.get(move)!);for(const id of learnsets[dexOf(species.dex!)])used.add(id);
 const wanted=new Set([...actions,...known.map(({body})=>body)]);
 return {...species,animations:Object.fromEntries(Object.entries(species.animations).filter(([action])=>wanted.has(action)))};
};
const chosen=DUNGEONS.map(id=>dungeons.dungeons.find(dungeon=>dungeon.id===id)!),sprites=team.map(species=>fighter(species,TEAM_ACTIONS)),wild:Record<string,Species[]>={};
for(const [n,dungeon] of chosen.entries())wild[dungeon.id]=(await loadCast(PACK,dungeon.wild,n+3)).filter(({dex})=>!TEAM.some(one=>one.dex===dex)).slice(0,WILD).map(species=>fighter(species,WILD_ACTIONS));
const everyone=[...sprites,...Object.values(wild).flat()],keep=<T>(table:Record<string,T>,ids:Iterable<string>)=>Object.fromEntries([...ids].filter(id=>table[id]).map(id=>[id,table[id]]));
const known=keep(moves.moves,used),effects=keep(moves.effects,new Set(Object.values(known).flatMap(({cast,attack,projectile,hit})=>[cast,attack,projectile,hit].filter(id=>id!==undefined))));
const tilesets=keep(dungeons.tilesets,chosen.map(({tileset})=>tileset));
const world={sprites,wild,types:keep(pack.types??{},everyone.map(({dex})=>dexOf(dex!))),moves:{...moves,moves:known,effects,learnsets,byType:{}},dungeons:{...dungeons,dungeons:chosen.map(dungeon=>({...dungeon,wild:[]})),tilesets}};
const files=new Set([...everyone.flatMap(({animations})=>Object.values(animations)),...Object.values(effects),...Object.values(tilesets)].map(({file})=>file).concat(dungeons.stairs,dungeons.trap!));
const credits=['Mystery dungeons. An unofficial, non-commercial fan project; the artwork belongs to its owners.','',...[moves.credit,dungeons.credit].map(credit=>credit.replace(' Local reference only.','')),'',`Pokémon from PMD SpriteCollab at ${REV} (CC BY-NC 4.0), unchanged:`,...everyone.map(({name,artists})=>`- ${name}: ${artists.join(', ')}`)].join('\n')+'\n';
for(const out of OUTPUTS){
 await rm(out,{recursive:true,force:true});
 for(const file of files){const to=join(out,file);await mkdir(dirname(to),{recursive:true});if(drawn.has(file))await writeFile(to,drawn.get(file)!);else await copyFile(join(PACK,file),to);}
 await writeFile(join(out,'world.json'),JSON.stringify(world)+'\n');await writeFile(join(out,'CREDITS.md'),credits);
}
console.log(files.size+' files; '+chosen.map(({name,id})=>`${name}: ${wild[id].map(({name})=>name).join(', ')}`).join(' | '));

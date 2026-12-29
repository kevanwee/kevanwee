export type Activity='idle'|'working'|'reading'|'editing'|'running'|'browsing'|'planning'|'delegating';
export interface Agent {
 id:string;parent?:string;activity:Activity;attention:'none'|'approval'|'input'|'error';outcome:''|'finished'|'failed'|'interrupted';
 latest?:Activity;started:number;errors:number;
}
export const MOST_HELPERS=3;

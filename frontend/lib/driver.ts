import type {Zone} from '../app/types';
import {displayStatus} from './availability.ts';
export type DriverFilters={price:string;access:string;availability:string;sort:string};
export function filterInspection(items:Zone[],f:DriverFilters){
 const states:Record<string,string>={likely_available:'Likely available',limited:'Limited availability',full:'Likely full',unknown:'Unknown'};
 return items.filter(z=>(f.price==='any'||(z.pricing?.price_kind||'unknown')===f.price)&&(f.access==='any'||z.access===f.access)&&(f.availability==='any'||displayStatus(z).filterState===states[f.availability])).sort((a,b)=>(a.distance_m??Infinity)-(b.distance_m??Infinity)||a.id.localeCompare(b.id));
}
export function usableFix(fix:{timestamp:number;accuracy:number}|null,now=Date.now()){return !!fix&&now-fix.timestamp>=0&&now-fix.timestamp<=60000&&fix.accuracy<=100;}

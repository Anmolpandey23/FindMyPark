/** Missing probabilities must never become 0% or an available-space label. */
export function probabilityLabel(value: number | null): string {
  if (value === null || !Number.isFinite(value) || value < 0 || value > 1) return 'Unknown';
  if (value > .995 && value < 1) return ">99%";
  if (value > 0 && value < .005) return "<1%";
  return `${Math.round(value * 100)}%`;
}


import type {Zone} from '../app/types';
export type ParkingStatus={state:'unknown'|'full'|'limited'|'available';label:string;filterState:string;remaining:number|null;occupied:number|null;capacity:number|null;observedAt:string|null};
export function parkingStatus(zone:Zone,now=Date.now()):ParkingStatus{
 const c=zone.counts;
 const remaining=c?.remaining,occupied=c?.occupied,capacity=c?.capacity;
 if(c?.status!=='fresh'||!c.observed_at||!c.valid_until||!Number.isFinite(Date.parse(c.observed_at))||Date.parse(c.observed_at)>now||!(now<Date.parse(c.valid_until))||typeof remaining!=='number'||typeof occupied!=='number'||typeof capacity!=='number'||!Number.isInteger(remaining)||!Number.isInteger(occupied)||!Number.isInteger(capacity)||remaining<0||occupied<0||capacity<=0||remaining+occupied!==capacity){
  return {state:'unknown',label:'Availability not reported',filterState:'Unknown',remaining:null,occupied:null,capacity:zone.capacity,observedAt:c?.observed_at||null};
 }
 const state=remaining===0?'full':remaining/capacity<=.2?'limited':'available';
 return {state,label:state==='full'?'Full at last count':state==='limited'?'Limited at last count':'Available at last count',filterState:state==='full'?'Likely full':state==='limited'?'Limited availability':'Likely available',remaining,occupied,capacity,observedAt:c.observed_at};
}
export function slotSummary(zone:Zone,now=Date.now()){const p=parkingStatus(zone,now);return p.remaining===null?'No fresh occupancy report · verified capacity '+(p.capacity??'unknown'):`${p.remaining} available · ${p.occupied} occupied · ${p.capacity} total`;}

// Keep booking, route safety and verified-only ranking on measured counts.
export function displayStatus(zone:Zone,now=Date.now()){
 const measured=parkingStatus(zone,now);
 const e=zone.driver_activity?.estimate;
 if(!e)return {...measured,estimated:false};
 const start=Date.parse(e.baseline_at),end=Date.parse(e.until);
 const capacity=zone.capacity,remaining=e.remaining;
 if(zone.legal_status!=='approved'||zone.open_now!==true||zone.archived||
    !(start<=now&&now<end&&end-start<=600000)||
    (zone.authorization?.valid_until&&!(Date.parse(zone.authorization.valid_until)>now))||
    (zone.counts?.observed_at&&Date.parse(zone.counts.observed_at)!==start)||
    capacity==null||!Number.isInteger(capacity)||capacity<=0||!Number.isInteger(remaining)||
    remaining<0||remaining>capacity||e.capacity!==capacity||e.occupied!==capacity-remaining){
  return {...measured,estimated:false};
 }
 return {estimated:true,state:remaining===0?'full' as const:'available' as const,
  label:remaining===0?'Estimated full':'Estimated available',remaining,occupied:e.occupied,
  capacity,observedAt:e.baseline_at,filterState:remaining===0?'Likely full':'Likely available'};
}

export function activityHint(zone:Zone,now=Date.now()){
 const data=zone.driver_activity;
 if(!data)return null;
 const value=displayStatus(zone,now);
 if(value.estimated)return {badge:'≈'+value.remaining,label:'GPS estimate · '+value.remaining+' free · '+value.occupied+' occupied · '+value.capacity+' total'};
 if(value.remaining!==null)return null;
 const trends=data.trends.filter(t=>Date.parse(t.until)>now).map(t=>t.state);
 if(!trends.length)return null;
 return {badge:trends.length>1?'↕':trends[0]==='left'?'↑':'↓',label:trends.length>1?'Possible arrivals and departures':trends[0]==='left'?'Possible departures':'Possible arrivals'};
}

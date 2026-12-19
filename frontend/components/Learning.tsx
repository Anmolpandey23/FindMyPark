'use client';
import {useEffect,useState} from 'react';
import {discoverStop} from '../lib/parkingMotion';

type Hour={model:string;start:string;free:number;weeks:number;error:number;low:number;high:number};
type History={busiest?:number|null;history?:string;hours:Hour[];peak:number|null;reports:string[]};
const localHour=new Intl.DateTimeFormat('en-IN',{timeZone:'Asia/Kolkata',weekday:'short',hour:'numeric',minute:'2-digit'});
const reports:Record<string,string>={parked:'found parking',left:'left the area',inaccessible:'reported access issues',full:'reported a full lot'};

export function Patterns({id}:{id:string}){
 const [data,setData]=useState<History|null>(null);
 useEffect(()=>{
  const controller=new AbortController();
  async function refresh(){
   if(document.hidden)return;
   try{
    const response=await fetch('/api/v1/parking-zones/'+encodeURIComponent(id)+'/patterns',{signal:controller.signal});
    if(!response.ok)throw Error();
    setData(await response.json());
   }catch{if(!controller.signal.aborted)setData(null);}
  }
  void refresh();
  const timer=setInterval(refresh,60000);
  document.addEventListener('visibilitychange',refresh);
  return ()=>{controller.abort();clearInterval(timer);document.removeEventListener('visibilitychange',refresh);};
 },[id]);
 if(!data)return null;
 const best=data.hours.reduce<Hour|undefined>((a,b)=>!a||b.free>a.free?b:a,undefined);
 return <>
  {data.reports.map(r=><p className="fine" key={r}>At least three drivers {reports[r]} in the last 30 minutes · unverified</p>)}
  {data.history&&<p className="fine">Past driver reports for this weekday and hour · {data.history}. Voluntary reports may be biased.</p>}
  {data.busiest!=null&&<p className="fine">Busiest sampled hour on this weekday · {String(data.busiest).padStart(2,'0')}:00 IST</p>}
  {best&&<section className="notice"><strong>Parking outlook · IST</strong>
   <p>{localHour.format(new Date(best.start))} · estimated {best.free} free across the lot. {data.hours.length>1?'Highest typical availability among the hours shown.':''}</p>
   <details><summary>Compare upcoming hours</summary>
    {data.hours.map(h=><p key={h.start}><strong>{localHour.format(new Date(h.start))} · ≈{h.free} free</strong><br/>
    Weekly {h.model} · observed range {h.low}–{h.high} over {h.weeks} matching weeks · past mean error {h.error} spaces</p>)}
    <p>Based on matching weekday counts. A trend replaces the median only when it performed better on earlier weeks. Peak measured occupancy in the past 12 weeks was {data.peak}. Forecasts cannot guarantee a space or reserve one.</p>
   </details>
  </section>}
 </>;
}

export function Discover({privacy}:{privacy:()=>void}){
 const [active,setActive]=useState(false),[message,setMessage]=useState('');
 useEffect(()=>{
  if(!active)return;
  const controller=new AbortController(),detect=discoverStop();
  let watch:number|undefined;
  function stop(text:string){
   if(controller.signal.aborted)return;
   controller.abort();
   if(watch!==undefined)navigator.geolocation.clearWatch(watch);
   setActive(false);setMessage(text);
  }
  const cancel=()=>stop('Discovery stopped.');
  const hidden=()=>{if(document.hidden)cancel();};
  const timer=setTimeout(cancel,60*60*1000);
  window.addEventListener('mobility-consent-revoked',cancel);
  document.addEventListener('visibilitychange',hidden);
  async function begin(){
   try{
    const res=await fetch('/api/v1/mobility/consent',{signal:controller.signal});
    if(!res.ok||!(await res.json()).granted)return stop('Enable movement consent in Privacy first.');
    if(controller.signal.aborted||document.hidden)return cancel();
    if(!navigator.geolocation)return stop('GPS unavailable.');
    watch=navigator.geolocation.watchPosition(async p=>{
     if(controller.signal.aborted||Math.abs(Date.now()-p.timestamp)>15000)return;
     const cell=detect({lat:p.coords.latitude,lon:p.coords.longitude,t:p.timestamp,accuracy:p.coords.accuracy});
     if(!cell)return;
     if(watch!==undefined)navigator.geolocation.clearWatch(watch);
     try{
      const r=await fetch('/api/v1/mobility/discovery',{method:'POST',signal:controller.signal,headers:{'Content-Type':'application/json'},body:JSON.stringify(cell)});
      stop(r.ok?'Approximate stop shared for review.':'Stop could not be shared.');
     }catch{stop('Could not confirm sharing.');}
    },()=>stop('No reliable location. Discovery stopped.'),{enableHighAccuracy:true,timeout:30000,maximumAge:0});
   }catch{stop('Discovery unavailable.');}
  }
  void begin();
  return ()=>{controller.abort();clearTimeout(timer);if(watch!==undefined)navigator.geolocation.clearWatch(watch);
   window.removeEventListener('mobility-consent-revoked',cancel);document.removeEventListener('visibilitychange',hidden);};
 },[active]);
 return <details className="fine" open={active||undefined}>
  <summary>{active?'Discovery active · tap to expand or collapse':'Help find missing parking areas'}</summary>
  <p>For one public parking trip, detect a drive and three-minute stop on this device. Share only the approximate area (about 110 m) linked to this browser for up to 24 hours. Five browser sessions are needed for review. Avoid private stops. Tracking ends after one stop, one hour or hiding this page.</p>
  <button onClick={()=>{setMessage('');setActive(!active);}}>{active?'Stop discovery':'Start one trip'}</button>
  {!active&&<button onClick={privacy}>Privacy settings</button>}<p role="status">{message}</p>
 </details>;
}

type Lead={load?:number;lat:number;lon:number;reason:string;name:string};
export function Review({draft}:{draft:(l:Lead)=>void}){
 const [items,setItems]=useState<Lead[]|null>(null),[failed,setFailed]=useState(false);
 async function load(){
  setFailed(false);
  try{
   const r=await fetch('/api/v1/admin/discovery',{cache:'no-store'});
   if(!r.ok)throw Error();
   setItems((await r.json()).items);
  }catch{setFailed(true);setItems(null);}
 }
 return <details onToggle={e=>{if(e.currentTarget.open)void load();}}><summary>Review suggested parking areas</summary>
  <p>At least five browser sessions shared an approximate stop within 24 hours or reported parking at a mapped site within 30 days. Check the entrance, permission, vehicles and capacity independently before publishing.</p>
  {failed?'Unable to load suggestions.':!items?'Loading…':!items.length?'No new areas meet the review threshold.':items.map((l,i)=>
   <p key={i}>{l.name||'Approximate area'} · {l.reason} · {l.lat}, {l.lon} {l.load&&<span> · {l.load} overlapping parking reports on at least three days. Survey capacity on site.</span>} <button onClick={()=>draft(l)}>Start unverified draft</button></p>)}
 </details>;
}

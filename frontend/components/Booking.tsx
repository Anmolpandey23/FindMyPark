'use client';
import Image from 'next/image';
import {useEffect,useState} from 'react';
import type {Zone} from '../app/types';
import {activityHint,parkingStatus,slotSummary} from '../lib/availability';

type Offer={id:string;start:string;remaining:number;charge:string;restrictions:string};
type Ticket={reference:string;name:string;start:string;charge:string;vehicle:string;valid:boolean};
const india=(date:string)=>new Date(date).toLocaleString('en-IN',{timeZone:'Asia/Kolkata',day:'numeric',month:'short',hour:'numeric',minute:'2-digit'})+' IST';
async function request(path:string,method='GET',body?:unknown){
 const r=await fetch('/api/v1/bookings/'+path,{method,headers:body?{'Content-Type':'application/json'}:undefined,body:body?JSON.stringify(body):undefined});
 if(r.status===204)return;
 const b=await r.json();
 if(!r.ok)throw Error(b.error?.message||'Could not complete booking request.');
 return b;
}
function tariff(z:Zone){
 if(z.venue)return z.venue.rates.length&&Date.now()-Date.parse(z.venue.checked)>1020000?'Check with operator':z.pricing_label;
 if(z.pricing?.price_kind==='free')return 'Free';
 return z.pricing?.price_kind==='paid'?z.pricing_label:'Tariff unavailable';
}
export function ParkingRow({zone:z,clock}:{zone:Zone;clock:number}){
 const km=z.distance_m===undefined?null:(z.distance_m/1000).toFixed(1);
 const status=parkingStatus(z,clock);
 return <span className="spot-row"><span className="spot-copy"><strong>{z.name}</strong>
 <span className="spot-rate"><svg aria-hidden="true" width="17" height="17" viewBox="0 0 24 24"><path fill="#26a181" fillRule="evenodd" d="M2 3h10l10 10-9 9L2 11zm6 3a2 2 0 1 0 0 4 2 2 0 0 0 0-4"/></svg>{tariff(z)}</span>
 <span className="spot-note">{z.venue?.reported?z.venue.categories.join(' / ')+' · reported':z.venue?'Operator listing':z.legal_status==='approved'?'Verified':z.legal_status==='unverified'?'Permission unverified':z.legal_status.replaceAll('_',' ')} · {activityHint(z,clock)?.label??(status.remaining===null?(z.venue?'No occupancy feed':z.capacity==null?'Capacity not verified':'Waiting for a count'):slotSummary(z,clock))}</span>
 {z.walking_distance_m!==undefined&&<span className="spot-note">{Math.round(z.walking_distance_m)} m walk</span>}</span>
 {km&&<span className="spot-km" title="Straight-line distance">{km}<br/>km</span>}</span>;
}

export function PlaceView({zone:z}:{zone:Zone}){
 const [failed,setFailed]=useState(false),[saved,setSaved]=useState(false),[shared,setShared]=useState('');
 const key='saved-parking-'+z.id;
 useEffect(()=>{try{setSaved(!!localStorage.getItem(key));}catch{}},[key]);
 const link='https://www.google.com/maps/search/?api=1&query='+z.lat+'%2C'+z.lon;
 const image=z.venue?.photo;
 return <><div className={image&&!failed?'spot-photo':'spot-no-photo'}>
 {image&&!failed?<Image unoptimized width={800} height={420} src={image} referrerPolicy="no-referrer" alt={z.venue?.caption??(z.id==='venue-vr-nagpur-parking'?'VR Nagpur mall exterior':'Nagpur Airport terminal interior, 2008')} onError={()=>setFailed(true)}/>:<span>Place photo unavailable</span>}
 <div className="photo-tools"><button title={saved?'Remove bookmark':'Save location on this device'} aria-label="Save location" aria-pressed={saved} onClick={()=>{try{if(saved)localStorage.removeItem(key);else localStorage.setItem(key,JSON.stringify({name:z.name,link}));setSaved(!saved);}catch{setShared('Device storage unavailable.');}}}>{saved?'★':'☆'}</button>
 <button aria-label="Share location" onClick={async()=>{try{if(navigator.share)await navigator.share({title:z.name,url:link});else{await navigator.clipboard.writeText(link);setShared('Location link copied.');}}catch{setShared('Link was not shared.');}}}>↗</button></div></div>
 <div className="photo-caption">{image&&!failed&&(z.venue?.caption?<><a href={z.venue.credit} target="_blank" rel="noreferrer">{z.venue.caption}</a>{z.venue.license&&<> · <a href={z.venue.license} target="_blank" rel="noreferrer">CC BY-SA 4.0</a></>}</>:z.id==='venue-vr-nagpur-parking'?<a href={z.source_url} target="_blank" rel="noreferrer">Mall exterior · VR Nagpur</a>:<>Terminal interior · <a href="https://commons.wikimedia.org/wiki/File:NagpurAirport.JPG" target="_blank" rel="noreferrer">Nikkul, 2008</a> · <a href="https://creativecommons.org/licenses/by-sa/3.0/" target="_blank" rel="noreferrer">CC BY-SA 3.0</a></>)} {shared}</div></>;
}

export function VenueRates({zone:z}:{zone:Zone}){
 const v=z.venue;
 if(!v)return null;
 return <div className="venue-rates"><p>{v.address}</p>
 {Date.now()-Date.parse(v.checked)<=1020000&&v.rates.map(r=><div className="tariff-band" key={r.duration}><span>{r.duration}</span><b>{r.additional?'+ ':''}₹{r.amount}</b></div>)}
 <p>{v.price_note} {v.rateSource&&<a href={v.rateSource} target="_blank" rel="noreferrer">Price report ↗</a>}</p>
 <a href={z.source_url} target="_blank" rel="noreferrer">{v.reported?'Parking evidence':'Operator source'} ↗</a> · {v.reported?'Reviewed 19 Dec 2026':'Checked '+india(v.checked)}
 {v.pinSource&&<> · <a href={v.pinSource} target="_blank" rel="noreferrer">Map reference ↗</a></>}
 <p>{v.note}</p><a href={v.directions} target="_blank" rel="noreferrer">{v.reported?'Search Maps for the entrance':'Open venue directions'} ↗</a></div>;
}

export function Booking({zone:z,vehicle,user,unavailable}:{zone:Zone;vehicle:string;user:{admin:boolean}|null;unavailable:()=>void}){
 const [slots,setSlots]=useState<Offer[]|null>(null),[choice,setChoice]=useState(''),[message,setMessage]=useState(''),[busy,setBusy]=useState(false),[refresh,setRefresh]=useState(0),[failed,setFailed]=useState(false);
 const selected=slots?.find(o=>o.id===choice);
 useEffect(()=>{
  let active=true;
  async function read(){
   try{const b=await request('windows/'+z.id+'?vehicle='+vehicle);if(active){setFailed(false);setSlots(b);}}
   catch{if(active)setFailed(true);}
  }
  void read();const timer=setInterval(read,15000);return()=>{active=false;clearInterval(timer);};
 },[z.id,vehicle,refresh]);
 async function submit(path:string,body?:unknown){
  if(!user){unavailable();return;}
  setBusy(true);setMessage('');
  try{
   const b=await request(path,'POST',body);
   setMessage(b.reference?'Booked · '+b.reference+' · View or cancel in My Bookings.':b.requested?'Request saved for review. No space reserved.':'Booking hour published.');
   setChoice('');
  }catch(e){setMessage((e as Error).message);}
  finally{setBusy(false);setRefresh(v=>v+1);}
 }
 return <section className="slot-box">
 {failed?<strong>Booking service unavailable</strong>:slots===null?'Checking booking times…':slots.length?<><strong>Reserve one hour</strong>
 <select aria-label="Booking time" value={choice} onChange={e=>setChoice(e.target.value)}><option value="">Choose a start time</option>{slots.map(o=><option value={o.id} key={o.id}>{india(o.start)} · {o.remaining} left</option>)}</select>
 {selected&&<p>{selected.charge} · {vehicle.replaceAll('_',' ')} · {selected.restrictions} Cancel before the start time.</p>}
 <button disabled={!selected||busy} onClick={()=>void submit('reserve/'+choice+'?vehicle='+vehicle)}>{'Confirm booking'}</button></>:z.venue?.booking?<><strong>Check parking on Park+</strong><p>Confirm the date, vehicle, price and availability on Park+. External reservations are managed there.</p><a className="booking-partner" href={z.venue.booking} target="_blank" rel="noreferrer">Open Park+ listing ↗</a></>:<><strong>No booking times on FindMyPark</strong><p>Request booking access for this area. This does not reserve a space.</p><button disabled={busy} onClick={()=>void submit('interest/'+z.id)}>{'Request booking access'}</button></>}
 <div role="status">{message}</div>
 {user?.admin&&z.legal_status==='approved'&&<details><summary>Publish an operator allocation</summary><form onSubmit={e=>{e.preventDefault();const f=new FormData(e.currentTarget);void submit('windows/'+z.id,{vehicle,allocation:Number(f.get('quantity')),proof:f.get('proof'),operator_allotted:true,start:f.get('start')+':00+05:30'});}}>
 <label>One hour, India time<input name="start" required type="datetime-local" step="3600"/></label><label>Reserved spaces · {vehicle.replaceAll('_',' ')}<input name="quantity" required type="number" min="1" max={z.capacity??0}/></label><label>Operator agreement reference<input required minLength={8} name="proof"/></label><label><input type="checkbox" required/>Operator committed these spaces for FindMyPark.</label><button disabled={busy}>Release hour</button></form></details>}
 </section>;
}

export function MyBookings({savedOnly=false}:{savedOnly?:boolean}){
 const [tickets,setTickets]=useState<Ticket[]>([]),[message,setMessage]=useState(''),[saved,setSaved]=useState<{name:string;link:string}[]>([]);
 useEffect(()=>{
  if(!savedOnly)request('mine').then(setTickets).catch(()=>setMessage('Could not load reservations.'));
  try{setSaved(Object.keys(localStorage).filter(k=>k.startsWith('saved-parking-')).map(k=>JSON.parse(localStorage.getItem(k)!)).filter(b=>b.link.startsWith('https://www.google.com/maps/')));}catch{}
 },[savedOnly]);
 if(savedOnly)return <><h2>Saved places</h2>{!saved.length&&<p>Use the star in parking details to save a place on this device.</p>}{saved.map(b=><p key={b.link}><a href={b.link.replace('&basemap=satellite','')} target="_blank" rel="noreferrer">{b.name} ↗</a></p>)}</>;
 return <><h3>My bookings</h3>{!tickets.length&&!message&&<p>No active reservations</p>}
 {tickets.map(t=><section className="slot-box" key={t.reference}><strong>{t.name}</strong><p>{india(t.start)} · 1 hour · {t.vehicle.replaceAll('_',' ')} · {t.charge}</p>
 {!t.valid&&<strong>Eligibility changed. Contact the operator before travelling.</strong>}<p>{t.reference}</p>
 {Date.parse(t.start)>Date.now()&&<button onClick={async()=>{if(!confirm('Cancel this reservation?'))return;try{await request('mine/'+t.reference,'DELETE');setTickets(old=>old.filter(o=>o.reference!==t.reference));setMessage('Reservation cancelled.');}catch(e){setMessage((e as Error).message);}}}>Cancel booking</button>}</section>)}
 <p role="status">{message}</p></>;
}

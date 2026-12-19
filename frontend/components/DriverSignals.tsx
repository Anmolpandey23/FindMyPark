'use client';
import {useEffect,useState} from 'react';
import type {Zone} from '../app/types';
import AndroidPair from './AndroidPair';
import {activityHint} from '../lib/availability';
import {supportsBays,BayLegend} from './BayOverlay';
import {bayWindow,detector} from '../lib/parkingMotion';

export default function DriverSignals({zone,signedIn}:{zone:Zone;signedIn:boolean}){
 const [active,setActive]=useState(false),[message,setMessage]=useState('');
 const {id,lat,lon}=zone;
 const [learn,setLearn]=useState(false);
 const enabled=learn&&supportsBays(zone);
 const activity=activityHint(zone);
 useEffect(()=>{
  if(!active||!signedIn)return;
  const detect=detector({lat,lon}),controller=new AbortController();
  let watch:number|undefined,contributed=false;
  const sample=bayWindow();
  function stop(text:string){
   controller.abort();if(watch!==undefined)navigator.geolocation.clearWatch(watch);
   setActive(false);setMessage(text);
  }
  const cancel=()=>stop('Detection stopped.');
  const hide=()=>{if(document.hidden)cancel();};
  window.addEventListener('mobility-consent-revoked',cancel);
  document.addEventListener('visibilitychange',hide);
  async function start(){
   try{
    const r=await fetch('/api/v1/mobility/consent',{signal:controller.signal});
    const consent=await r.json();
    if(controller.signal.aborted)return;
    if(!consent.granted)return stop('Enable movement consent in Privacy first.');
    if(!navigator.geolocation||document.hidden)return stop('Location unavailable.');
    setMessage('Watching for a driving approach and a three-minute stop.');
    watch=navigator.geolocation.watchPosition(async pos=>{
     if(controller.signal.aborted||Date.now()-pos.timestamp>15000||pos.timestamp>Date.now()+1000)return;
     const fix={lat:pos.coords.latitude,lon:pos.coords.longitude,t:pos.timestamp,accuracy:pos.coords.accuracy};
     const cell=enabled?sample(fix):undefined;
     const state=detect(fix);
     if(!state)return;
     try{
      const response=await fetch('/api/v1/mobility/signals',{method:'POST',signal:controller.signal,headers:{'Content-Type':'application/json'},body:JSON.stringify({zone_id:id,state})});
      if(controller.signal.aborted)return;
      if(!response.ok)return stop('Signal rejected. Check consent and location.');
      window.dispatchEvent(new Event('parking-signal'));
      if(enabled&&(state==='parked'?cell:contributed)){
       try{
        const bay=await fetch('/api/v1/mobility/bays',{method:'POST',signal:controller.signal,headers:{'Content-Type':'application/json'},
         body:JSON.stringify({zone_id:id,state,...(state==='parked'?cell:{})})});
        const accepted=bay.ok&&(await bay.json()).accepted;
        contributed=state==='parked'&&accepted;
        if(accepted)window.dispatchEvent(new Event('bay-update'));
        setMessage(accepted?'Area and estimated bay signal shared.':'Area signal shared. Bay signal rejected.');
       }catch{if(!controller.signal.aborted)setMessage('Area signal shared. Bay update unconfirmed.');}
       return;
      }
      if(enabled&&state==='parked')return setMessage('Area signal shared. GPS was too imprecise for a bay.');
      setMessage(state==='left'?'Possible departure shared.':'Possible parking arrival shared.');
     }catch{if(!controller.signal.aborted)stop('Sharing interrupted.');}
    },()=>{if(!controller.signal.aborted)stop('GPS unavailable. Detection stopped.');},{enableHighAccuracy:true,maximumAge:3000,timeout:30000});
   }catch{if(!controller.signal.aborted)stop('Could not start detection.');}
  }
  void start();
  return ()=>{controller.abort();if(watch!==undefined)navigator.geolocation.clearWatch(watch);window.removeEventListener('mobility-consent-revoked',cancel);document.removeEventListener('visibilitychange',hide);};
 },[active,id,lat,lon,signedIn,enabled]);
 return <section><strong>Recent driver activity</strong>
 {supportsBays(zone)&&<BayLegend id={id}/>}
 <p className="fine">{activity?.label??'No additional driver estimate.'} Each shared transition can change an estimate where capacity and a recent count are verified. Activity arrows require three browser sessions.</p>
 {signedIn&&<AndroidPair id={id}/>}
 <details><summary>Browser parking detection</summary>
 <p className="fine">Keep these parking details visible. With bay learning off, coordinates stay on your device. Share the area and possible arrival or departure under this browser. Each event can immediately affect public estimates. Signals expire after 10 minutes and are deleted within another five minutes. Closing the details or hiding the page stops detection.</p>
 {signedIn&&supportsBays(zone)&&<label className="fine"><input type="checkbox" checked={learn} disabled={active} onChange={e=>setLearn(e.target.checked)}/> Learn possible bays automatically for this session. Share a precise one-metre stop cell linked to this browser for up to 24 hours. After five browser sessions agree, the location can appear publicly for 30 days with recent arrival or departure hints. Use only for public outdoor parking.</label>}
 {signedIn?<button onClick={()=>{setActive(!active);setMessage(active?'Detection stopped.':'Checking consent…');}}>{active?'Stop detection':'Start detection and share signals'}</button>:<p>Enable movement consent in Privacy to participate.</p>}
 <p role="status">{message}</p></details></section>;
}

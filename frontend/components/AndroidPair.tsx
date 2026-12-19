'use client';
import {useState} from 'react';

export default function AndroidPair({id}:{id:string}){
 const [code,setCode]=useState(''),[message,setMessage]=useState(''),[busy,setBusy]=useState(false);
 async function pair(start:boolean){
  setBusy(true);setCode('');setMessage('');
  try{
   const origin=location.origin.replace('http://localhost:3000','http://127.0.0.1:3000');
   if(start&&!origin.startsWith('https://')&&origin!=='http://127.0.0.1:3000'){
    setMessage('Use HTTPS or the USB test server.');return;
   }
   const r=await fetch('/api/v1/mobility/tracker'+(start?'/'+encodeURIComponent(id):''),{method:start?'POST':'DELETE'});
   if(!r.ok){setMessage('Check movement consent in Privacy and area selection.');return;}
   if(start){
    setCode(origin+'#'+(await r.json()).token);
    setMessage(origin.startsWith('http:')?'Local testing requires USB port forwarding to this computer.':'Paste this private code in FindMyPark Drive.');
   }else setMessage('Access revoked. The Android service checks every minute.');
  }catch{setMessage('Connection failed. Check the Android notification.');}
  finally{setBusy(false);}
 }
 return <details><summary>Android background detection</summary>
 <p className="fine">Use FindMyPark Drive on Android 10 or newer. Pair this area before driving. Starting the service keeps GPS active after closing the map. Possible arrivals and departures are shared and can immediately affect public estimates. Each code replaces the previous pairing and lasts up to eight hours. Stop from the notification or revoke access here.</p>
 <button disabled={busy} onClick={()=>void pair(true)}>Create private pairing code</button>
 <button disabled={busy} onClick={()=>void pair(false)}>Revoke Android access</button>
 {code&&<><input aria-label="Private Android pairing code" type="password" readOnly value={code} onFocus={e=>e.target.select()}/><button onClick={()=>void navigator.clipboard.writeText(code).then(()=>setMessage('Copied. Paste in FindMyPark Drive and clear your clipboard.')).catch(()=>setMessage('Select the code and copy manually.'))}>Copy code</button></>}
 <p role="status">{message}</p></details>;
}

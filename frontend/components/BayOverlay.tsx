'use client';
import {useEffect,useState} from 'react';
import type {Zone} from '../app/types';
import type {Map as LeafletMap} from 'leaflet';

type Bay={lat:number;lon:number;state:'parked'|'left'|'unknown';until:string|null};
export function supportsBays(zone?:Zone){
 return !!zone?.geometry&&zone.id.startsWith('osm-way-')&&
  ['yes','public','customers','Not independently verified'].includes(zone.access||'');
}

export function BayOverlay({map,id}:{map:React.MutableRefObject<LeafletMap|null>;id:string}){
 const [zoomed,setZoomed]=useState(false);
 const [items,setItems]=useState<Bay[]>([]);
 useEffect(()=>{
  let pending=false;
  const controller=new AbortController();
  async function refresh(){
   if(document.hidden||pending)return;
   pending=true;
   try{
    const r=await fetch('/api/v1/parking-zones/'+encodeURIComponent(id)+'/bays',{cache:'no-store',signal:controller.signal});
    if(!r.ok)throw Error();
    setItems((await r.json()).items);
   }catch{if(!controller.signal.aborted)setItems([]);}
   finally{pending=false;}
  }
  void refresh();
  const timer=setInterval(refresh,10000);
  window.addEventListener('bay-update',refresh);
  document.addEventListener('visibilitychange',refresh);
  return ()=>{controller.abort();clearInterval(timer);window.removeEventListener('bay-update',refresh);document.removeEventListener('visibilitychange',refresh);};
 },[id]);
 useEffect(()=>{
  let dispose=()=>{},cancelled=false;
  void import('leaflet').then(L=>{
   const m=map.current;
   if(!m||cancelled)return;
   const layer=L.layerGroup().addTo(m);
   const draw=()=>{
    layer.clearLayers();
    if(m.getZoom()<20)return;
    for(const b of items){
     const status=b.until&&Date.parse(b.until)>Date.now()?b.state:'unknown';
     const label={parked:'Possible arrival',left:'Possible departure',unknown:'No recent signal'}[status];
     L.circleMarker([b.lat,b.lon],{radius:6,weight:2,color:'#fff',fillOpacity:1,
      fillColor:{parked:'#b53232',left:'#10775e',unknown:'#596d80'}[status]})
      .bindTooltip('Estimated bay · '+label).addTo(layer);
    }
   };
   const zoom=()=>{if(items.length){setZoomed(true);m.setView([items[0].lat,items[0].lon],21);}};
   draw();m.on('zoomend',draw);
   const timer=setInterval(draw,2000);
   window.addEventListener('zoom-bays',zoom);
   dispose=()=>{clearInterval(timer);m.off('zoomend',draw);layer.remove();window.removeEventListener('zoom-bays',zoom);};
  });
  return ()=>{cancelled=true;dispose();};
 },[map,items]);
 useEffect(()=>{window.dispatchEvent(new CustomEvent('bay-count',{detail:{id,count:items.length}}));},[id,items]);
 return zoomed?<button className="bay-return" onClick={()=>{setZoomed(false);map.current?.setZoom(18);}}>← Parking details · Estimated bays</button>:null;
}

export function BayLegend({id}:{id:string}){
 const [count,setCount]=useState(0);
 useEffect(()=>{
  const update=(event:Event)=>{const data=(event as CustomEvent).detail;if(data.id===id)setCount(data.count);};
  window.addEventListener('bay-count',update);
  return ()=>window.removeEventListener('bay-count',update);
 },[id]);
 return count?<section className="notice"><button onClick={()=>window.dispatchEvent(new Event('zoom-bays'))}>Zoom to {count} possible {count===1?'bay':'bays'}</button>
  <p className="fine">Red suggests an arrival, green a departure. Grey means unknown. These estimates expire after two minutes. Check signs and the actual space before parking.</p></section>:null;
}

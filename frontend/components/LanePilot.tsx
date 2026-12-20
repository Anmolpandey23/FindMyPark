import {useEffect, useState} from 'react';

export default function LanePilot({lane,change,parked}:{lane:string;change:(name:string)=>void;parked:number}){
  const [start,setStart]=useState(0);
  const [end,setEnd]=useState(0);
  const [clock,setClock]=useState(0);
  const running=start>0 && !end && parked<start;
  useEffect(()=>{
    if(!running)return;
    const tick=window.setInterval(()=>setClock(Date.now()),1000);
    return ()=>window.clearInterval(tick);
  },[running]);
  const seconds=Math.max(0,Math.floor(((end||(parked>=start?parked:clock))-start)/1000));
  return <section className="lane-pilot" aria-label="Side-lane pilot">
    <label>Side-lane parking
      <select value={lane} onChange={e=>change(e.target.value)}>
        <option value="">All parking types</option>
        {['All lanes','Sitabuldi','Dharampeth','Sadar'].map(d=><option key={d}>{d}</option>)}
      </select>
    </label>
    {lane&&<p>Reviewed public lanes within your search radius. Check signs and leave gates, footpaths and emergency access clear.</p>}
    <details>
      <summary>Time my parking search</summary>
      <p>Start when you begin looking. Stop once parked. Times stay on this page.</p>
      {!!start&&<strong>{running?'Elapsed':'Search time'} · {Math.floor(seconds/60)}m {seconds%60}s </strong>}
      <button type="button" onClick={()=>{
        if(running)setEnd(Date.now());
        else {const t=Date.now();setClock(t);setStart(t);setEnd(0);}
      }}>{running?'Stop timer':start?'Start again':'Start timer'}</button>
    </details>
  </section>
}

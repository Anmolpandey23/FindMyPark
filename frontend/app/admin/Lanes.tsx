import {useEffect, useState, type FormEvent} from 'react';

type Survey = {
  before:string; after:string; vehicles_before:number; vehicles_after:number;
  seconds_before:number[]; seconds_after:number[]; median_before:number; median_after:number;
  fewer_cars:number; reference:string;
};
type Site = {
  id:string; name:string; lat:number; lon:number; permission:string; revision:number;
  eligible:boolean; active:boolean;
  lane?:{street:string;district:string;expires:string;evidence:string;survey?:Survey};
  reports:{category:string;text:string;at:string}[];
};
const checks = {
  signs:'Posted signs and permission allow parking here',
  clearance:'The lane retains adequate road clearance',
  entrances:'Residential gates and shop entrances stay clear',
  emergency:'Emergency vehicles can pass',
  pedestrians:'Footpaths and crossings remain accessible',
};
const date=(s:string)=>new Date(s).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'});

export default function Lanes({api}:{api:(path:string,body?:unknown)=>Promise<Site[]>}){
  const [sites,setSites]=useState<Site[]>([]);
  const [id,setId]=useState('');
  const [busy,setBusy]=useState(true);
  const [message,setMessage]=useState('');
  const site=sites.find(s=>s.id===id)??sites[0];
  const lane=site?.lane;
  const result=lane?.survey;
  useEffect(()=>{
    api('lanes').then(setSites).catch(e=>setMessage(e.message)).finally(()=>setBusy(false));
  },[api]);
  async function save(action:string,data?:unknown){
    setBusy(true);setMessage('');
    try{
      await api('lanes/'+site.id,{revision:site.revision,action,...(data?{[action]:data}:{})});
      setSites(await api('lanes'));
      setMessage(action==='withdraw'?'Removed from the side-lane filter. Check Inventory if access must also be suspended.':'Saved in the inventory history.');
    }catch(e){setMessage((e as Error).message)}
    finally{setBusy(false)}
  }
  function submit(e:FormEvent<HTMLFormElement>){
    e.preventDefault();
    const v=Object.fromEntries(new FormData(e.currentTarget)) as Record<string,string>;
    if(v.district){
      void save('review',{district:v.district,street:v.street,evidence:v.evidence,
        ...Object.fromEntries(Object.keys(checks).map(k=>[k,v[k]==='on']))});
    }else{
      const times=(s:string)=>s.split(',').map(Number);
      void save('survey',{before:v.before+':00+05:30',after:v.after+':00+05:30',
        vehicles_before:+v.vehicles_before,vehicles_after:+v.vehicles_after,
        seconds_before:times(v.seconds_before),seconds_after:times(v.seconds_after),reference:v.reference});
    }
  }
  return <section>
    <h2>Side-lane pilot</h2>
    <p>{sites.filter(s=>s.active).length} reviewed lanes · {sites.filter(s=>s.reports.length).length} sites with recent access reports</p>
    <p role="status">{busy?'Loading…':message}</p>
    {!busy&&!sites.length&&!message&&<p>Add a surveyed parking area in Inventory or Add parking first. Only authorized public sites qualify.</p>}
    {site&&<fieldset disabled={busy}>
      <label>Parking area<select value={site.id} onChange={e=>{setId(e.target.value);setMessage('')}}>
        {sites.map(s=><option key={s.id} value={s.id}>{s.name}{s.active?' · reviewed':''}{s.reports.length?' · reports':''}</option>)}
      </select></label>
      <p>{site.permission} · <a href={`https://www.google.com/maps/search/?api=1&query=${site.lat},${site.lon}`} target="_blank" rel="noreferrer">Inspect entrance ↗</a></p>
      {!!site.reports.length&&<details open><summary>Recent unverified feedback · latest 10 in 30 days</summary>
        {site.reports.map((r,i)=><p key={i}>{date(r.at)} IST · {r.category} · {r.text}</p>)}
        <p>If parking is unsafe, suspend the site in Inventory. Withdrawing the lane label alone does not close parking.</p>
      </details>}
      {lane&&<><p>{site.active?'Reviewed':'Inactive'} · {lane.district} · off {lane.street} · expires {date(lane.expires)} IST</p>
        <p>Field evidence · {lane.evidence}</p>
        <button type="button" onClick={()=>{if(confirm('Remove this site from the side-lane pilot?'))void save('withdraw')}}>Withdraw lane label</button></>}
      {!site.eligible?<p>Check public access and permission dates in Inventory before reviewing this lane.</p>:
      <details key={'review'+site.id+site.revision} open={!site.active}><summary>Review side-lane safety</summary>
        <p>Inspect the actual lane. Review lasts up to 30 days. Inventory edits require a fresh review.</p>
        <form onSubmit={submit}>
          <label>District<select required name="district" defaultValue={lane?.district??''}>
            <option value="">Select district</option><option>Sitabuldi</option><option>Dharampeth</option><option>Sadar</option>
          </select></label>
          <label>Connecting main street<input required name="street" minLength={3} maxLength={120} defaultValue={lane?.street}/></label>
          <label>Field inspection reference<input required name="evidence" minLength={8} maxLength={300}/></label>
          {Object.entries(checks).map(([k,text])=><label key={k}><input style={{width:'auto'}} type="checkbox" name={k} required/> {text}</label>)}
          <button className="primary">Confirm field review</button>
        </form>
      </details>}
      {result&&<section>
        <h3>Latest matched observations</h3>
        <p>{date(result.before)} → {date(result.after)} IST · {result.reference}</p>
        <p>Main street vehicles · {result.vehicles_before} → {result.vehicles_after} ({Math.abs(result.fewer_cars)} {result.fewer_cars>=0?'fewer':'more'})</p>
        <p>Median search time · {result.median_before}s → {result.median_after}s ({result.seconds_before.length} and {result.seconds_after.length} samples)</p>
        <p>These observations alone cannot establish that the pilot caused the change.</p>
      </section>}
      {site.active&&<details key={'survey'+site.id+site.revision}><summary>Measure pilot impact</summary>
        <p>Count parked vehicles along the same main-street segment at the same weekday and time. Record anonymous search times in seconds from drivers who volunteer them.</p>
        <form onSubmit={submit}>
          {['before','after'].map(k=><fieldset key={k}><legend>{k==='before'?'Before pilot':'After pilot'}</legend>
            <label>Observation time (IST)<input type="datetime-local" name={k} required/></label>
            <label>Vehicles parked on {lane?.street}<input type="number" name={'vehicles_'+k} min={0} max={10000} required/></label>
            <label>Search times in seconds, separated by commas<input name={'seconds_'+k} required pattern="[0-9]+(, *[0-9]+)*"/></label>
          </fieldset>)}
          <label>Survey reference<input required name="reference" minLength={5} maxLength={200}/></label>
          <button className="primary">Compare observations</button>
        </form>
      </details>}
    </fieldset>}
  </section>
}

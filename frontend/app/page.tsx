'use client';
import {useState} from 'react';
import Link from 'next/link';
import Image from 'next/image';
import './landing.css';
import PlaceArt from '../components/PlaceArt';
import NagpurStreet from '../components/NagpurStreet';

const paths={
 car:'M3 11l3-7h12l3 7v8H3zm0 0h18M6 15h2m8 0h2M5 19v2m14-2v2',
 bike:'M3 15h9l4-8h-3m3 0 3 9M2 11h7l3 4M8 17a3 3 0 1 1-6 0 3 3 0 0 1 6 0zm14 0a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z',
 heart:'M12 21 3 12C-2 5 6 0 12 7c6-7 14-2 9 5Z',
 calendar:'M3 5h18v16H3zM3 10h18M8 3v4m8-4v4m-8 8 3 3 5-5',
 list:'M4 5h1m4 0h11M4 12h1m4 0h11M4 19h1m4 0h11',
 shield:'M12 2 3 6v5q0 7 9 11 9-4 9-11V6ZM8 12l3 3 5-6',

 pin:'M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1 1 16 0ZM15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0Z',
 arrow:'M4 12h16m-6-6 6 6-6 6',
 map:'M3 5l6-2 6 3 6-2v15l-6 2-6-3-6 2zm6-2v15m6-12v15',
 search:'M17 10A7 7 0 1 1 3 10a7 7 0 1 1 14 0Zm-2 5 6 6',
 route:'M3 10 21 3l-7 18-3-8z',
 parking:'M8 19V5h5a4 4 0 0 1 0 8H8M6 2h12q4 0 4 4v12q0 4-4 4H6q-4 0-4-4V6q0-4 4-4Z'
};
function Icon({name}:{name:keyof typeof paths}){
 return <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]}/></svg>;
}
const categories=[
 ['Mall','Shopping malls','VR Nagpur and Sitabuldi'],
 ['Metro','Metro stations','Zero Mile and other stops'],
 ['Rail','Railway stations','Nagpur Junction and more'],
 ['Airport','Airport parking','Dr. Babasaheb Ambedkar airport'],
 ['Public','Public parking','City lots and multilevel parking']
];
const steps=[
 ['Find a place','Search by landmark or choose your current location. Switch between car and two-wheeler to narrow the results.','Search the map','/map','search'],
 ['Compare your options','Open a parking card to check access, walking distance and published prices. A grey P means there is no current count.','Compare in list view','/map?view=list','parking'],
 ['Follow directions','Choose a parking area and preview the driving route. Start spoken guidance, then switch to walking directions after you park.','Plan a route','/map','route'],
 ['Manage your bookings','Reserve a time where the operator offers spaces. Keep the reference and return on this browser to review your reservation.','View my bookings','/map?panel=bookings','calendar']
] as const;
const questions=[
 ['Can I search without sharing my location?','Yes. Type a destination or landmark. Use current location requests a single device reading. Optional trip sharing has separate controls under Privacy.'],
 ['What do the P colours mean?','Green indicates space, amber indicates limited space and red indicates a full area. Grey means unknown. An ≈ symbol marks a driver-based estimate. Check the timestamp before you set out.'],
 ['Does every parking area have live counts?','No. Measured counts expire after two minutes. Some places have only a mapped location or a published tariff. Even a recent count cannot guarantee a space.'],
 ['How do I know if I can park there?','Use the approved locations filter and check the evidence, vehicle types and hours on the parking card. A mapped pin alone cannot establish permission. Follow posted restrictions.'],
 ['Can I reserve a spot?','Only locations with operator-provided booking times offer reservations here. A booking request is an expression of interest. Keep your reference because guest bookings are tied to this browser for up to 90 days.'],
 ['Does an unknown price mean free parking?','No. Where a current price is missing, check the posted rate or ask the operator before parking.']
];
export default function Landing(){
 const [step,setStep]=useState(0);
 const [,description,action,destination,icon]=steps[step];

 const [paused,setPaused]=useState(false);
 const [vehicle,setVehicle]=useState('car');
 return <div className="welcome" id="home">
 <header><div className="wrap">
 <Link className="word" href="/" aria-label="FindMyPark home"><span><Image src="/brand/logo-transparent.png" alt="" width={70} height={70} priority unoptimized/></span>FindMyPark</Link>
 <nav><a href="#places">Parking areas</a><a href="#how">How it works</a><a href="#faq">FAQs</a><Link className="pill" href="/map"><Icon name="map"/>Explore map</Link></nav>
 </div></header>
 <main>
 <section className="hero" data-paused={paused}>
 <NagpurStreet bike={vehicle==='two_wheeler'}/>
 <div className="wrap">
 <div className="lead"><div className="location"><Icon name="pin"/>Nagpur, Maharashtra</div>
 <h1>Find parking in <em>Nagpur<span>.</span></em></h1>
 <p>From Sitabuldi to Zero Mile, compare parking prices and get directions right to your destination.</p>
 <div className="role-choice" role="group" aria-label="Choose how to use FindMyPark">
 <strong>How would you like to get started?</strong>
 <div>
 <Link href={{pathname:"/map",query:{vehicle}}}><Icon name="car"/>Continue as driver</Link>
 <Link href="/operator?register=1">Register as operator <Icon name="arrow"/></Link>
 </div>
 <small>Drivers can browse as guests. An admin must verify each operator’s site before it goes live.</small>
 </div>
 </div>
 <section className="entry" aria-label="Parking search">
 <div className="tabs" data-bike={vehicle==='two_wheeler'}>{['car','two_wheeler'].map(kind=><button key={kind} type="button" aria-pressed={vehicle===kind} onClick={()=>setVehicle(kind)}><Icon name={kind==='car'?'car':'bike'}/>{kind==='car'?'Car':'Two-wheeler'}</button>)}</div>
 <form action="/map" method="get">
 <input type="hidden" name="vehicle" value={vehicle}/>
 <label htmlFor="destination">Where are you headed?</label>
 <div className="input"><Icon name="search"/><input id="destination" name="q" placeholder="Search a place or landmark" maxLength={120} required pattern=".*\S.*"/></div>
 <button className="submit">Find parking <Icon name="arrow"/></button>
 <div className="divider">or</div>
 <button type="button" className="nearby" onClick={()=>{try{sessionStorage.setItem('fmp-locate','1');}catch{}window.location.assign('/map?vehicle='+vehicle+'&nearby=1');}}><Icon name="pin"/>Use current location</button>
 </form>
 </section>
 </div>
 <button type="button" className="motionSwitch" aria-label={paused?'Play street animation':'Pause street animation'} onClick={()=>setPaused(!paused)}><svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d={paused?'M4 2l10 6-10 6Z':'M3 2h4v12H3zm6 0h4v12H9z'}/></svg></button>
 </section>
 <section className="wrap hub"><h2>Quick access</h2>
 <div className="shortcuts">{([
 ['map','Parking map','/map'],['list','Parking list','/map?view=list'],['car','Car parking','/map?vehicle=car'],['bike','Two-wheeler','/map?vehicle=two_wheeler'],['heart','Saved places','/map?panel=saved'],['calendar','My bookings','/map?panel=bookings'],['shield','Privacy','/map?panel=privacy']
 ] as const).map(([glyph,label,href])=><Link key={label} href={href}><span><Icon name={glyph}/></span>{label}</Link>)}</div>
 </section>
 <section className="wrap hub" id="places"><h2>Explore parking in Nagpur</h2>
 <div className="place-grid">{categories.map(([category,title,text])=><Link href={{pathname:'/map',query:{category,vehicle,view:'list'}}} key={category}>
 <div className="place-art"><PlaceArt kind={category}/></div><h3>{title}</h3><p>{text}</p><span>Explore <Icon name="arrow"/></span></Link>)}</div></section>
 <section className="wrap guide" id="how"><h2>How FindMyPark works</h2>
 <div className="guide-body"><div>{steps.map(([title],i)=><button key={title} aria-pressed={step===i} onClick={()=>setStep(i)}><b>0{i+1}</b>{title}</button>)}</div>
 <article key={step} aria-live="polite"><Icon name={icon}/><h3>{steps[step][0]}</h3><p>{description}</p><Link href={destination}>{action}<Icon name="arrow"/></Link></article></div></section>
 <aside className="wrap drive"><div><h2>From the road to the last few steps</h2><p>Get spoken directions to parking and a walking route to your destination.</p><Link href="/map">Plan your trip <Icon name="arrow"/></Link></div><div className="phone" aria-hidden="true"><Icon name="route"/><b>Driving directions</b><span>Parking</span><i/><span>Walk to destination</span></div></aside>
 <section id="faq" className="wrap questions"><h2>Frequently asked questions</h2>
 {questions.map(([q,a])=><details key={q}><summary>{q}</summary><p>{a}</p></details>)}</section>
 </main>
 <footer><div className="wrap end"><div><strong>FindMyPark</strong><p>Parking search and directions for cars and two-wheelers in Nagpur, Maharashtra.</p></div>
 <div><b>Explore</b><Link href="/operator">Operator dashboard</Link><Link href="/map">Parking map</Link><a href="#places">Parking areas</a><Link href="/map?panel=saved">Saved places</Link></div>
 <div><b>Popular destinations</b>{['Sitabuldi','Nagpur Junction','Dharampeth','VR Nagpur'].map(q=><Link key={q} href={{pathname:'/map',query:{q,vehicle}}}>{q}</Link>)}</div>
 <div><b>Help</b><a href="#how">How it works</a><a href="#faq">FAQs</a><Link href="/map?panel=privacy">Location privacy</Link></div></div>
 <div className="base"><div className="wrap">© 2026 FindMyPark<a href="#home">Back to top ↑</a></div></div></footer>
 </div>;
}

import WakeOnVisit from '../components/WakeOnVisit';
import type { Metadata } from 'next';
import './globals.css';
import 'leaflet/dist/leaflet.css';
export const metadata: Metadata = {title:'FindMYPark · Find your next space',description:'Evidence-based parking discovery. Find parking before you reach your destination.'};
export default function Layout({children}:{children:React.ReactNode}) {return <html lang="en"><body>{process.env.NEXT_PUBLIC_QA_MODE==='true'&&<div className="qa-banner" role="note">ISOLATED QA ENVIRONMENT · ALL PARKING PERMISSIONS / OUTCOMES HERE ARE SIMULATED TEST FIXTURES · NOT REAL PARKING ADVICE</div>}{process.env.FMP_STATIC_DEPLOY==='1'?<WakeOnVisit>{children}</WakeOnVisit>:children}</body></html>;}

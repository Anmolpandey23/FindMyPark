type Fix={lat:number;lon:number;t:number;accuracy:number};
function metres(a:Fix,b:{lat:number;lon:number}){
 return Math.hypot(a.lat-b.lat,(a.lon-b.lon)*Math.cos(a.lat*Math.PI/180))*111195;
}
export function detector(zone:{lat:number;lon:number}){
 let prev:Fix|undefined,anchor:Fix|undefined,driving=0,lastDrive=-Infinity,parked=false;
 return (p:Fix)=>{
  if(!Number.isFinite(p.accuracy)||p.accuracy>20||p.accuracy<=0||!Number.isFinite(p.t)||!Number.isFinite(p.lat)||!Number.isFinite(p.lon))return;
  const old=prev;
  if(old&&p.t-old.t<4000)return;
  prev=p;
  if(!old||p.t-old.t>30000){anchor=undefined;driving=0;lastDrive=-Infinity;return;}
  const speed=metres(p,old)*1000/(p.t-old.t);
  if(speed>45){anchor=undefined;driving=0;lastDrive=-Infinity;return;}
  const distance=metres(p,zone);
  if(speed>=5){
   driving++;
   if(driving>=2&&distance<350)lastDrive=p.t;
   if(parked&&driving>=2&&distance>130&&distance>metres(old,zone)&&anchor&&p.t-anchor.t<120000){
    parked=false;anchor=undefined;lastDrive=-Infinity;return 'left';
   }
  }else driving=0;
  if(parked){if(distance<=55)anchor=p;return;}
  if(distance>55||speed>2||p.t-lastDrive>300000){anchor=undefined;return;}
  if(!anchor||metres(anchor,p)>20)anchor=p;
  if(p.t-anchor.t>=180000){parked=true;anchor=p;return 'parked';}
 };
}

// A one-trip detector without a preselected site. Quantize before transmission.
export function discoverStop(){
 const target={lat:0,lon:0};
 const detect=detector(target);
 return (fix:Fix)=>{
  target.lat=fix.lat;
  target.lon=fix.lon;
  if(detect(fix)!=='parked')return;
  const y=Math.round(fix.lat*1000),x=Math.round(fix.lon*1000);
  if(y>=21000&&y<=21300&&x>=78900&&x<=79300)return {x,y};
 };
}

// Keep the precision window on-device. Ordinary GPS can still contribute area signals.
export function bayWindow(){
 let points:Fix[]=[];
 return (p:Fix)=>{
  if(![p.lat,p.lon,p.t,p.accuracy].every(Number.isFinite)||p.accuracy<=0||p.accuracy>1){
   points=[];return;
  }
  const last=points.at(-1);
  if(last&&p.t-last.t<4000)return;
  if(last&&p.t-last.t>30000)points=[];
  points=points.filter(f=>p.t-f.t<=180000);
  points.push(p);
  if(points.length<8||p.t-points[0].t<120000)return;
  const x=Math.round(points.reduce((sum,f)=>sum+f.lon,0)/points.length*100000);
  const y=Math.round(points.reduce((sum,f)=>sum+f.lat,0)/points.length*100000);
  const centre={lat:y/100000,lon:x/100000};
  if(points.every(f=>metres(f,centre)<=1))return {x,y};
 };
}

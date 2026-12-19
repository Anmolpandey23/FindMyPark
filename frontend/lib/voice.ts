export type VoiceIntent={kind:'nearby'|'search'|'availability'|'directions'|'stop';vehicle?:'car'|'two_wheeler';destination?:string;approved?:boolean};
/** Deliberately bounded grammar: uncertain speech becomes a destination to confirm. */
export function parseCommand(input:string):VoiceIntent {
 const s=input.trim().toLowerCase();
 const vehicle=/bike|motorcycle|two.wheeler|बाइक|दुचाकी|मोटरसाइकिल/.test(s)?'two_wheeler':/car|कार|गाडी|गाड़ी/.test(s)?'car':undefined;
 const approved=/legal|approved|वैध|कायदेशीर/.test(s);
 if(/^(stop|cancel|रुको|बंद|थांबा)[.! ]*$/.test(s))return {kind:'stop'};
 if(/direction|navigate|route|रास्ता|दिशा|मार्ग/.test(s))return {kind:'directions',vehicle};
 if(/available|vacan|availability|खाली|उपलब्ध|रिकाम/.test(s)&&!/(near |in |पास|जवळ|में)/.test(s))return {kind:'availability',vehicle};
 if(/near me|nearby|current location|मेरे पास|मेरे आसपास|माझ्या जवळ|सध्याचे स्थान/.test(s))return {kind:'nearby',vehicle,approved};
 const destination=s.replace(/^(?:(?:find|search|show|parking|car|bike|two.wheeler|legal|approved|near|in|at)\s+)+/,'').replace(/\s+(parking|पार्किंग)(\s+(find|दिखाओ|खोजो|शोधा))?$/,'').replace(/^(पार्किंग|खोजो|दिखाओ|शोधा)\s+/,'').trim();
 return {kind:'search',destination:destination||input.trim(),vehicle,approved};
}
export type Maneuver={location:number[];type:string;modifier?:string;exit?:number};
export type RouteStep={distance:number;name?:string;maneuver:Maneuver};
export function instruction(step:RouteStep,lang:string){
 const m=step.maneuver;const road=step.name?` · ${step.name}`:'';
 const direction=m.modifier?.replaceAll('_',' ')||'';
 if(lang==='hi-IN')return `${m.type==='arrive'?'गंतव्य के पास पहुँचें। पार्किंग की अनुमति और खाली जगह जाँचें':m.type==='depart'?'मार्ग पर आगे बढ़ें':`अगला मोड़: ${direction==='left'?'बाएँ':direction==='right'?'दाएँ':direction==='straight'?'सीधे':direction}`} ${road}`;
 if(lang==='mr-IN')return `${m.type==='arrive'?'गंतव्याजवळ पोहोचा. पार्किंगची परवानगी आणि रिकामी जागा तपासा':m.type==='depart'?'मार्गावर पुढे जा':`पुढील वळण: ${direction==='left'?'डावीकडे':direction==='right'?'उजवीकडे':direction==='straight'?'सरळ':direction}`} ${road}`;
 return `${m.type==='arrive'?'Approach destination; check parking permission and space':m.type==='depart'?'Start along the route':m.type.includes('roundabout')?`At the roundabout take exit ${m.exit??'shown on map'}`:`${m.type.replaceAll('_',' ')} ${direction}`}${road}`;
}
export function metres(a:number[],b:number[]){const rad=Math.PI/180;const dlat=(b[1]-a[1])*rad,dlon=(b[0]-a[0])*rad;const h=Math.sin(dlat/2)**2+Math.cos(a[1]*rad)*Math.cos(b[1]*rad)*Math.sin(dlon/2)**2;return 6371000*2*Math.atan2(Math.sqrt(h),Math.sqrt(Math.max(0,1-h)));}

export function routeDistance(point:number[],line:number[][]){
 if(!line.length)return Infinity;
 const rad=Math.PI/180,scale=6371000*rad,cos=Math.cos(point[1]*rad);
 let best=Infinity;
 for(let i=1;i<line.length;i++){
  const a=[(line[i-1][0]-point[0])*scale*cos,(line[i-1][1]-point[1])*scale];
  const b=[(line[i][0]-point[0])*scale*cos,(line[i][1]-point[1])*scale];
  const dx=b[0]-a[0],dy=b[1]-a[1],den=dx*dx+dy*dy;
  const t=den?Math.max(0,Math.min(1,-(a[0]*dx+a[1]*dy)/den)):0;
  best=Math.min(best,Math.hypot(a[0]+t*dx,a[1]+t*dy));
 }
 return line.length===1?metres(point,line[0]):best;
}

/** Match a point to route segments and retain along-route distance, never a parking event. */
export function routeProgress(point:number[],line:number[][]){
 if(line.length<2)return {along:0,remaining:0,offRoute:Infinity};
 const rad=Math.PI/180,scale=6371000*rad,cos=Math.cos(point[1]*rad);
 let best=Infinity,along=0,total=0;
 for(let i=1;i<line.length;i++){
  const a=[(line[i-1][0]-point[0])*scale*cos,(line[i-1][1]-point[1])*scale];
  const b=[(line[i][0]-point[0])*scale*cos,(line[i][1]-point[1])*scale];
  const dx=b[0]-a[0],dy=b[1]-a[1],length=metres(line[i-1],line[i]);
  const t=(dx*dx+dy*dy)?Math.max(0,Math.min(1,-(a[0]*dx+a[1]*dy)/(dx*dx+dy*dy))):0;
  const distance=Math.hypot(a[0]+t*dx,a[1]+t*dy);
  if(distance<best){best=distance;along=total+t*length;}
  total+=length;
 }
 return {along,remaining:Math.max(0,total-along),offRoute:best};
}
export function upcomingInstruction(along:number,steps:RouteStep[]){
 let start=0;
 for(let i=0;i<steps.length;i++){
  const next=start+steps[i].distance;
  if(along<next&&i<steps.length-1)return {index:i+1,distance:Math.max(0,next-along)};
  start=next;
 }
 return {index:Math.max(0,steps.length-1),distance:0};
}

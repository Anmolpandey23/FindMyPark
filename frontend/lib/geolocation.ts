export type LocationAccess={permission:PermissionState|'unknown';policyAllowed:boolean;secure:boolean;supported:boolean};
export async function locationAccess():Promise<LocationAccess>{
 let permission:LocationAccess['permission']='unknown';
 try{permission=(await navigator.permissions.query({name:'geolocation'})).state;}catch{/* Some browsers do not expose permission state. */}
 const policy=(document as Document&{permissionsPolicy?:{allowsFeature:(name:string)=>boolean};featurePolicy?:{allowsFeature:(name:string)=>boolean}});
 return {permission,policyAllowed:(policy.permissionsPolicy||policy.featurePolicy)?.allowsFeature('geolocation')??true,secure:window.isSecureContext,supported:!!navigator.geolocation};
}
export function locationError(code:number,access:LocationAccess){
 if(!access.secure)return 'Location requires HTTPS or localhost. Open the local app link below.';
 if(!access.supported)return 'This browser does not provide device location. Open this app in Safari or Chrome, or search a destination.';
 if(!access.policyAllowed)return 'This browser view blocks location access. Open the app directly in Safari or Chrome and retry.';
 if(code===1&&access.permission==='granted')return 'Site permission is allowed, but the browser or operating system blocked device location. Check Location Services for the app hosting this browser, or try Safari / Chrome.';
 if(code===1&&access.permission==='denied')return 'This browser reports location permission as denied for this site. If you already allowed it, close and reopen this browser view, or open the app in Safari / Chrome and retry.';
 if(code===1)return 'Device location was blocked. Site permission and operating-system Location Services both need to allow the browser or app. Check both, then retry.';
 if(code===2)return 'The device could not determine your location. Check Location Services and your network connection, then retry.';
 if(code===3)return 'The location request timed out. Move near a window or check your network connection, then retry.';
 return 'Device location could not be read. Retry or search for a destination.';
}
export function requestPosition(geo:Pick<Geolocation,'getCurrentPosition'>):Promise<GeolocationPosition>{
 const read=(high:boolean)=>new Promise<GeolocationPosition>((resolve,reject)=>geo.getCurrentPosition(resolve,reject,{enableHighAccuracy:high,timeout:high?15000:10000,maximumAge:high?0:30000}));
 return read(true).catch((error:GeolocationPositionError)=>{
  // A network-based fix can work on laptops when a high-accuracy fix times out.
  // Never retry a permission denial or invent a location from the IP address.
  if(error.code===2||error.code===3)return read(false);
  throw error;
 });
}

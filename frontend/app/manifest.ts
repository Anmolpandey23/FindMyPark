import type {MetadataRoute} from 'next';

export default function manifest(): MetadataRoute.Manifest {
 return {
  name:'FindMyPark Nagpur',short_name:'FindMyPark',
  start_url:'/',scope:'/',display:'standalone',
  background_color:'#ffffff',theme_color:'#007461',
  icons:[{src:'/icon.png',sizes:'192x192',type:'image/png'}]
 };
}
export const dynamic = 'force-static';

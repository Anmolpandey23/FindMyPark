export function clusterPoints<T extends {id:string;lat:number;lon:number}>(points:T[],project:(lat:number,lon:number)=>{x:number;y:number},selected:string|null,zoom:number,standalone:(p:T)=>boolean=()=>false){
 const groups=new Map<string,T[]>();
 for(const point of points){const p=project(point.lat,point.lon);const key=zoom>=18||point.id===selected||standalone(point)?point.id:`${Math.floor(p.x/52)}:${Math.floor(p.y/52)}`;const list=groups.get(key)||[];list.push(point);groups.set(key,list);}
 return [...groups.values()];
}

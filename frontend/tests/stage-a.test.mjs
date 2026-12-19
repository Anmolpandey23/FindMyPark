import {test} from 'node:test';
import assert from 'node:assert/strict';
import {filterInspection,usableFix} from '../lib/driver.ts';
import {clusterPoints} from '../lib/clustering.ts';
import {routeProgress,upcomingInstruction} from '../lib/voice.ts';
const zone=(id,extras={})=>({id,lat:21,lon:79,distance_m:10,occupancy:{state:'Unknown'},...extras});
test('unknown price and vacancy never satisfy free or available inspection filters',()=>{
 const unknown=zone('unknown');const free=zone('free',{pricing:{price_kind:'free'},access:'public'});
 assert.deepEqual(filterInspection([unknown,free],{price:'free',access:'any',availability:'any',sort:'distance'}).map(z=>z.id),['free']);
 assert.equal(filterInspection([unknown,free],{price:'any',access:'any',availability:'likely_available',sort:'distance'}).length,0);
 assert.equal(filterInspection([unknown,free],{price:'any',access:'customer_only',availability:'any',sort:'distance'}).length,0);
});
test('device-origin routing requires both fresh and sufficiently accurate fixes',()=>{
 assert.equal(usableFix(null,100000),false);assert.equal(usableFix({timestamp:99900,accuracy:20},100000),true);
 assert.equal(usableFix({timestamp:1,accuracy:20},100000),false);assert.equal(usableFix({timestamp:99900,accuracy:200},100000),false);
 assert.equal(usableFix({timestamp:110000,accuracy:20},100000),false);
});
test('clustering retains every record and selected markers remain separately accessible',()=>{
 const points=[zone('a'),zone('b'),zone('c',{lon:80})];const project=(lat,lon)=>({x:lon*1000,y:lat*1000});
 const clusters=clusterPoints(points,project,null,14);assert.equal(clusters.flat().length,3);assert.equal(clusters.length,2);
 assert.equal(clusterPoints(points,project,'a',14).length,3);assert.equal(clusterPoints(points,project,null,18).length,3);
});
test('navigation measures along segments instead of proximity to sparse vertices',()=>{
 const line=[[79,21],[79.01,21]];const progress=routeProgress([79.005,21],line);
 assert.ok(progress.offRoute<1);assert.ok(progress.along>500&&progress.along<530);assert.ok(progress.remaining>500);
 const steps=[{distance:300},{distance:500},{distance:0}];assert.deepEqual(upcomingInstruction(250,steps),{index:1,distance:50});assert.deepEqual(upcomingInstruction(750,steps),{index:2,distance:50});
});

test('measured slot counts preserve zero remaining, expire, and never substitute predictions',async()=>{
 const {parkingStatus,slotSummary}=await import('../lib/availability.ts');
 const now=Date.now();
 const z=zone('count',{capacity:40,occupancy:{state:'Likely available',expected_vacant:23},counts:{status:'fresh',occupied:40,remaining:0,capacity:40,observed_at:new Date(now-1000).toISOString(),valid_until:new Date(now+10000).toISOString()}});
 assert.equal(parkingStatus(z,now).state,'full');assert.equal(parkingStatus(z,now).remaining,0);
 assert.equal(slotSummary(z,now),'0 available · 40 occupied · 40 total');
 assert.equal(parkingStatus(z,now+20000).remaining,null);
 assert.equal(parkingStatus({...z,counts:undefined},now).state,'unknown');
 assert.equal(parkingStatus({...z,counts:{...z.counts,remaining:1}},now).remaining,null);
 const empty={...z,counts:{...z.counts,occupied:0,remaining:40}};
 assert.equal(parkingStatus(empty,now).state,'available');
});

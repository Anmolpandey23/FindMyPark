import test from 'node:test';
import assert from 'node:assert/strict';
import {detector} from '../lib/parkingMotion.ts';
function trip(){
 const detect=detector({lat:21,lon:79});
 let t=0;
 return (m,accuracy=5,seconds=10)=>detect({lat:21+m/111195,lon:79,accuracy,t:t+=seconds*1000});
}
test('drive, dwell, walk, return and drive away',()=>{
 const p=trip();
 for(const m of [180,110,40,...Array(18).fill(40)])assert.equal(p(m),undefined);
 assert.equal(p(40),'parked');
 for(let m=50;m<=180;m+=10)assert.equal(p(m),undefined);
 for(let m=170;m>=30;m-=10)assert.equal(p(m),undefined);
 assert.equal(p(90),undefined);
 assert.equal(p(160),'left');
 assert.equal(p(240),undefined);
});
test('drift, stationary phone and interrupted approach do not park',()=>{
 const p=trip();
 p(180);p(110);p(40);p(40,5,50);
 for(let i=0;i<30;i++){assert.equal(p(40),undefined);assert.equal(p(160,70),undefined);}
});

import {discoverStop} from '../lib/parkingMotion.ts';
test('one trip emits a rounded Nagpur cell only after a drive and dwell',()=>{
 for(const lat of [21.14012,22]){
  const detect=discoverStop();
  let t=0;
  const fix=m=>detect({lat:lat+m/111195,lon:79.08012,t:t+=10000,accuracy:5});
  for(const m of [140,70,0,...Array(18).fill(0)])assert.equal(fix(m),undefined);
  assert.deepEqual(fix(0),lat<22?{x:79080,y:21140}:undefined);
 }
});

import {bayWindow} from '../lib/parkingMotion.ts';
test('bay detection needs stable high-precision samples and resets on drift or gaps',()=>{
 const sample=bayWindow();
 let t=0;
 const fix=(accuracy=1,lat=21.14,gap=10000)=>sample({lat,lon:79.08,t:t+=gap,accuracy});
 for(let i=0;i<12;i++)assert.equal(fix(),undefined);
 assert.deepEqual(fix(),{x:7908000,y:2114000});
 assert.equal(fix(1,21.14003),undefined);
 assert.equal(fix(2),undefined);
 for(let i=0;i<12;i++)assert.equal(fix(),undefined);
 assert.equal(fix(1,21.14,31000),undefined);
 for(let i=0;i<20;i++)assert.equal(fix(5),undefined);
});

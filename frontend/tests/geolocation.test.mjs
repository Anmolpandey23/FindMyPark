import {test} from 'node:test';
import assert from 'node:assert/strict';
import {locationError,requestPosition} from '../lib/geolocation.ts';
const allowed={permission:'granted',policyAllowed:true,secure:true,supported:true};
test('site permission granted is distinguished from a host or OS location block',()=>{
 assert.match(locationError(1,allowed),/Site permission is allowed/);
 assert.match(locationError(1,{...allowed,policyAllowed:false}),/browser view blocks/);
 assert.match(locationError(1,{...allowed,secure:false}),/HTTPS/);
 assert.match(locationError(1,{...allowed,permission:'denied'}),/This browser reports/);
 assert.match(locationError(2,allowed),/could not determine/);
 assert.match(locationError(3,allowed),/timed out/);
});
test('high accuracy failure retries with a genuine lower accuracy device fix',async()=>{
 const options=[];const actualFix={coords:{latitude:21,longitude:79,accuracy:400}};
 const geo={getCurrentPosition(ok,fail,option){options.push(option);if(options.length===1)fail({code:3});else ok(actualFix);}};
 assert.equal(await requestPosition(geo),actualFix);
 assert.deepEqual(options.map(o=>o.enableHighAccuracy),[true,false]);
});
test('permission denial never retries or manufactures coordinates',async()=>{
 let calls=0;
 const geo={getCurrentPosition(ok,fail){calls++;fail({code:1});}};
 await assert.rejects(requestPosition(geo),e=>e.code===1);
 assert.equal(calls,1);
});

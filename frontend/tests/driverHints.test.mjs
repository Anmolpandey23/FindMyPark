import {test} from 'node:test';
import assert from 'node:assert/strict';
import {activityHint,parkingStatus,displayStatus} from '../lib/availability.ts';
test('estimated vacancies are separate, time limited and require approval',()=>{
 const until=new Date(600000).toISOString();
 const zone={capacity:40,legal_status:'approved',open_now:true,driver_activity:{trends:[],estimate:{remaining:7,occupied:33,capacity:40,until,baseline_at:new Date(0).toISOString()}}};
 assert.equal(activityHint(zone,300000).badge,'≈7');
 assert.equal(parkingStatus(zone,300000).remaining,null);
 assert.equal(activityHint(zone,600000),null);
 zone.legal_status='unverified';
 assert.equal(activityHint(zone,300000),null);
 zone.driver_activity.trends=[{state:'left',until}];
 assert.equal(activityHint(zone,300000).badge,'↑');
 assert.equal(activityHint(zone,600000),null);
});
test('one space, full, reopen and expire without replacing measured values',()=>{
 const baseline_at=new Date(0).toISOString(),until=new Date(600000).toISOString();
 const e={capacity:10,occupied:9,remaining:1,baseline_at,until};
 const zone={capacity:10,legal_status:'approved',open_now:true,driver_activity:{trends:[],estimate:e},
  counts:{status:'fresh',observed_at:baseline_at,valid_until:new Date(120000).toISOString(),capacity:10,occupied:9,remaining:1}};
 assert.equal(displayStatus(zone,60000).state,'available');
 e.remaining=0;e.occupied=10;
 assert.equal(displayStatus(zone,60000).state,'full');
 assert.equal(activityHint(zone,60000).badge,'≈0');
 assert.equal(parkingStatus(zone,60000).remaining,1);
 e.remaining=1;e.occupied=9;
 assert.equal(displayStatus(zone,150000).state,'available');
 assert.equal(displayStatus(zone,600000).state,'unknown');
 e.occupied=3;
 assert.equal(displayStatus(zone,150000).state,'unknown');
});

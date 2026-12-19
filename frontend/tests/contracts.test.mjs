import {test} from 'node:test';
import assert from 'node:assert/strict';
import {probabilityLabel} from '../lib/availability.ts';
test('missing and invalid probabilities never imply availability',()=>{
 for(const input of [null,NaN,Infinity,-.1,1.01]) assert.equal(probabilityLabel(input),'Unknown');
});
test('zero and certainty retain their distinct meanings',()=>{
 assert.equal(probabilityLabel(0),'0%');assert.equal(probabilityLabel(1),'100%');assert.equal(probabilityLabel(.615),'62%');
});

test('rounding does not turn a prediction into certainty',()=>{assert.equal(probabilityLabel(.9999),'>99%');assert.equal(probabilityLabel(.0001),'<1%');});

import {parseCommand,instruction,metres} from '../lib/voice.ts';
test('multilingual commands query real features without manufacturing availability',()=>{
 assert.equal(parseCommand('Find car parking near me').kind,'nearby');
 assert.equal(parseCommand('मेरे आसपास पार्किंग').kind,'nearby');
 assert.equal(parseCommand('माझ्या जवळ दुचाकी पार्किंग').vehicle,'two_wheeler');
 assert.equal(parseCommand('रास्ता दिखाओ').kind,'directions');
 assert.equal(parseCommand('खाली जगह').kind,'availability');
 assert.equal(parseCommand('थांबा').kind,'stop');
 assert.equal(parseCommand('find legal parking near Sitabuldi Nagpur').approved,true);
});
test('guidance retains actual maneuver and never announces a vacant or legal bay',()=>{
 const message=instruction({distance:0,maneuver:{location:[79,21],type:'arrive'}},'en-IN');
 assert.match(message,/check parking permission and space/);
 assert.equal(metres([79,21],[79,21]),0);
 assert.ok(metres([79,21],[79,21.001])>110);
});

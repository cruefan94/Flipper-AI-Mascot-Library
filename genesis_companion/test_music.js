const assert=require('node:assert/strict');
const Tracker=require('./music.js');
const t=new Tracker();
for(let i=0;i<401;i++){const time=i*0.01;const pulse=(i%50)<3;t.sample(time,pulse?0.8:0.05)}
assert.ok(t.beats>=6);
assert.ok(Math.abs(t.bpm-120)<=2);
assert.ok(t.phase(4.0)>=0&&t.phase(4.0)<1);
assert.equal(t.phase(8),null);
t.reset();
for(let i=0;i<400;i++)t.sample(i*0.01,0.05);
assert.equal(t.bpm,null);
assert.equal(t.beats,0);
console.log('Beat estimator tests passed');

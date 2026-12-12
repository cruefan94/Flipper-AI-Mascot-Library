/* Browser audio onset estimator. No mic capture, recording, or network access. */
(function(root){
'use strict';
class BeatTracker {
 constructor(){this.reset()}
 reset(){this.mean=null;this.previous=0;this.lastBeat=null;this.intervals=[];this.bpm=null;this.beats=0;}
 sample(time,energy){
  if(!Number.isFinite(time)||!Number.isFinite(energy)||energy<0)return false;
  if(this.mean===null){this.mean=energy;this.previous=energy;return false}
  const threshold=Math.max(0.025,this.mean*1.45);
  const onset=energy>threshold&&energy>this.previous*1.20+0.005&&(this.lastBeat===null||time-this.lastBeat>=0.28);
  this.mean=this.mean*0.96+energy*0.04;
  this.previous=energy;
  if(!onset)return false;
  if(this.lastBeat!==null){
   const interval=time-this.lastBeat;
   if(interval>=0.30&&interval<=1.5){
    this.intervals.push(interval);if(this.intervals.length>8)this.intervals.shift();
    if(this.intervals.length>=3){const sorted=[...this.intervals].sort((a,b)=>a-b);const median=sorted[Math.floor(sorted.length/2)];this.bpm=Math.round(60/median)}
   }else{this.intervals=[];this.bpm=null}
  }
  this.lastBeat=time;this.beats++;return true
 }
 phase(time,beatsPerLoop=2){
  if(!this.bpm||this.lastBeat===null||time-this.lastBeat>2)return null;
  const period=60/this.bpm;
  const position=(this.beats-1)+(time-this.lastBeat)/period;
  return ((position%beatsPerLoop)+beatsPerLoop)%beatsPerLoop/beatsPerLoop
 }
}
if(typeof module!=='undefined'&&module.exports)module.exports=BeatTracker;
else root.GenesisBeatTracker=BeatTracker;
})(typeof globalThis!=='undefined'?globalThis:this);

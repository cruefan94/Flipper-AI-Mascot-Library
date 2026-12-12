(()=>{'use strict';
const $=id=>document.getElementById(id);
const player=$('replyaudio'), status=$('chatstatus'), message=$('chatmessage');
let history=[],character=null,busy=false,recording=null,starting=false,url=null,speechContext=null,speechAnalyser=null,talkTimer=null,talkQueue=Promise.resolve();
async function api(path,body,type='application/json'){
 const response=await fetch(path,body===undefined?{}:{method:'POST',headers:{'Content-Type':type},body:type==='application/json'?JSON.stringify(body):body});
 const data=await response.json();if(!response.ok)throw Error(data.error||'Request failed');return data;
}
function append(who,text){const p=document.createElement('p');p.textContent=who+': '+text;$('chatlog').append(p);while($('chatlog').children.length>24)$('chatlog').firstChild.remove()}
function controls(){$('chatsend').disabled=busy||starting||!!recording;$('micstart').disabled=busy||starting||!!recording;$('micstop').disabled=!recording;$('chatclear').disabled=busy}
function reset(){history=[];$('chatlog').replaceChildren()}
$('chatclear').onclick=reset;$('chathistory').onchange=()=>{if(!$('chathistory').checked)history=[]};
async function capability(){const d=await api('/api/chat/status');if(character!==d.character){reset();character=d.character}
 $('chatcap').textContent=d.name+' · Piper '+(d.voice_configured?(d.voice_enabled?'configured':'disabled'):'not configured')+' · Vosk '+(d.recognition_configured?'configured':'not configured');return d}
capability().catch(e=>status.textContent=e.message);
$('save').addEventListener('click',()=>setTimeout(()=>capability().catch(()=>{}),400));
function speechEvent(active){talkQueue=talkQueue.catch(()=>{}).then(()=>api('/api/events',active?{event:'talk',seconds:4}:{event:'clear',name:'talk'})).catch(()=>{})}
function stopSpeech(){clearInterval(talkTimer);talkTimer=null;$('mouthlevel').value=0;speechEvent(false);api('/api/display/mouth',{level:0}).catch(()=>{})}
for(const event of ['pause','ended','error','emptied'])player.addEventListener(event,stopSpeech);
player.addEventListener('play',async()=>{
 clearInterval(talkTimer);speechEvent(true);let last=performance.now(),lastMouth=0,mouthPending=false;
 try{if(!speechContext){speechContext=new AudioContext();speechAnalyser=speechContext.createAnalyser();speechAnalyser.fftSize=256;const source=speechContext.createMediaElementSource(player);source.connect(speechAnalyser);speechAnalyser.connect(speechContext.destination)}await speechContext.resume()}catch(e){status.textContent='Speech envelope unavailable: '+e.message}
 if(player.paused)return;
 const buffer=speechAnalyser?new Uint8Array(speechAnalyser.fftSize):null;
 talkTimer=setInterval(()=>{if(player.paused){stopSpeech();return}
 if(buffer){speechAnalyser.getByteTimeDomainData(buffer);let sum=0;for(const x of buffer)sum+=((x-128)/128)**2;$('mouthlevel').value=Math.min(1,Math.sqrt(sum/buffer.length)*4);if(!mouthPending&&performance.now()-lastMouth>=150){lastMouth=performance.now();mouthPending=true;api('/api/display/mouth',{level:Number($('mouthlevel').value)}).catch(()=>{}).finally(()=>{mouthPending=false})}}
 if(performance.now()-last>1500){last=performance.now();speechEvent(true)}
 },50)
});
function loadAudio(base64){player.pause();if(url)URL.revokeObjectURL(url);url=null;player.hidden=true;player.removeAttribute('src');player.load();
 if(base64){const data=Uint8Array.from(atob(base64),c=>c.charCodeAt(0));url=URL.createObjectURL(new Blob([data],{type:'audio/wav'}));player.src=url;player.hidden=false;player.play().catch(()=>{status.textContent+=' · Press play to hear response'})}}
$('chatsend').onclick=async()=>{
 const text=message.value.trim();if(!text||busy||recording||starting)return;
 busy=true;controls();player.pause();status.textContent='Contacting local AI…';
 try{const config=await capability();const useHistory=$('chathistory').checked;append('You',text);
 const d=await api('/api/chat',{character:config.character,message:text,history:useHistory?history:[]});
 append(d.name,d.text);if(useHistory&&$('chathistory').checked)history=[...history,{role:'user',content:text},{role:'assistant',content:d.text}].slice(-8);else history=[];
 message.value='';status.textContent=d.voice_error?'Text received · '+d.voice_error:'Response received';loadAudio(d.audio);
 }catch(e){status.textContent=e.message}
 finally{busy=false;controls()}
};
function encodeWav(samples){const buffer=new ArrayBuffer(44+samples.length*2),v=new DataView(buffer);const tag=(o,s)=>{for(let i=0;i<s.length;i++)v.setUint8(o+i,s.charCodeAt(i))};
 tag(0,'RIFF');v.setUint32(4,36+samples.length*2,true);tag(8,'WAVE');tag(12,'fmt ');v.setUint32(16,16,true);v.setUint16(20,1,true);v.setUint16(22,1,true);v.setUint32(24,16000,true);v.setUint32(28,32000,true);v.setUint16(32,2,true);v.setUint16(34,16,true);tag(36,'data');v.setUint32(40,samples.length*2,true);
 for(let i=0;i<samples.length;i++){let x=Math.max(-1,Math.min(1,samples[i]));v.setInt16(44+i*2,x<0?x*32768:x*32767,true)}return buffer
}
async function devices(){const all=await navigator.mediaDevices.enumerateDevices();const select=$('micdevice'),chosen=select.value;select.replaceChildren(new Option('Default microphone',''));for(const d of all.filter(x=>x.kind==='audioinput'&&x.deviceId&&x.deviceId!=='default'))select.append(new Option(d.label||'Microphone '+select.length,d.deviceId));if([...select.options].some(x=>x.value===chosen))select.value=chosen}
if(navigator.mediaDevices)devices().catch(()=>{});
$('micstart').onclick=async()=>{
 if(starting||busy||recording)return;starting=true;controls();let stream=null,ctx=null;
 try{
 const cap=await capability();if(!cap.recognition_configured)throw Error('Configure a local Vosk model first');
 if(!navigator.mediaDevices?.getUserMedia)throw Error('Microphone requires a supported local browser');
 player.pause();const id=$('micdevice').value;
 stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true,noiseSuppression:true,...(id?{deviceId:{exact:id}}:{})}});
 ctx=new AudioContext();await ctx.resume();const source=ctx.createMediaStreamSource(stream),node=ctx.createScriptProcessor(4096,1,1),mute=ctx.createGain();mute.gain.value=0;
 const rec={stream,ctx,source,node,mute,chunks:[],length:0,rate:ctx.sampleRate,timer:null};
 node.onaudioprocess=e=>{if(recording!==rec)return;const input=e.inputBuffer.getChannelData(0),remaining=Math.floor(rec.rate*20)-rec.length;if(remaining>0){const chunk=input.slice(0,remaining);rec.chunks.push(chunk);rec.length+=chunk.length}if(rec.length>=rec.rate*20)finish().catch(()=>{})};
 source.connect(node);node.connect(mute);mute.connect(ctx.destination);recording=rec;rec.timer=setTimeout(()=>finish().catch(()=>{}),20000);
 status.textContent='Recording locally (20-second limit)…';api('/api/events',{event:'listen',seconds:25}).catch(()=>{});devices().catch(()=>{});
 }catch(e){stream?.getTracks().forEach(t=>t.stop());if(ctx)await ctx.close().catch(()=>{});status.textContent=e.message}
 finally{starting=false;controls()}
};
async function finish(){
 const rec=recording;if(!rec)return;recording=null;busy=true;controls();clearTimeout(rec.timer);
 rec.node.onaudioprocess=null;rec.stream.getTracks().forEach(t=>t.stop());rec.source.disconnect();rec.node.disconnect();rec.mute.disconnect();await rec.ctx.close().catch(()=>{});
 try{
 if(!rec.length)throw Error('No audio recorded');
 status.textContent='Transcribing locally…';const samples=new Float32Array(rec.length);let off=0;for(const chunk of rec.chunks){samples.set(chunk,off);off+=chunk.length}
 const offline=new OfflineAudioContext(1,Math.max(1,Math.floor(rec.length*16000/rec.rate)),16000);
 const audio=offline.createBuffer(1,samples.length,rec.rate);audio.copyToChannel(samples,0);const source=offline.createBufferSource();source.buffer=audio;source.connect(offline.destination);source.start();
 const rendered=await offline.startRendering();const wav=encodeWav(rendered.getChannelData(0));const d=await api('/api/transcribe',wav,'audio/wav');message.value=d.text;status.textContent=d.text?'Transcribed. Review and press Send.':'No speech detected.';
 }catch(e){status.textContent=e.message}
 finally{api('/api/events',{event:'clear',name:'listen'}).catch(()=>{});busy=false;controls()}
}
$('micstop').onclick=()=>finish().catch(e=>status.textContent=e.message);
window.addEventListener('pagehide',()=>{if(recording){recording.stream.getTracks().forEach(t=>t.stop());clearTimeout(recording.timer)}});
controls();
})();

"use strict";
const $ = id => document.getElementById(id);
const ui = Object.fromEntries([...document.querySelectorAll("[id]")].map(node => [node.id,node]));
let exercises = [], configured = false, session = null, history = [], running = false, busy = false;
let stream = null, generation = 0, timer = null, inFlight = null;
const scratch = document.createElement("canvas");
const ctx = ui.overlay.getContext("2d");
const connections = [[11,12],[11,13],[13,15],[12,14],[14,16],[11,23],[12,24],[23,24],[23,25],[25,27],[24,26],[26,28],[27,29],[29,31],[28,30],[30,32]];
const phaseText = {find_start:"Finding starting position",ready:"Ready to count",return:"Waiting for return"};
function showError(message=""){ui.error.textContent=message;ui.error.hidden=!message;}
async function api(path,method="GET",body) {
  const opts={method,headers:{"X-FormCoach":"1"},credentials:"same-origin"};
  if(body!==undefined){opts.headers["Content-Type"]="application/json";opts.body=JSON.stringify(body);}
  const resp=await fetch("/api/"+path,opts);
  if(!resp.ok){let detail="Request failed ("+resp.status+").";try{const j=await resp.json();if(typeof j.detail==="string")detail=j.detail;}catch{}const e=new Error(detail);e.status=resp.status;throw e;}
  return resp.json();
}
function duration(seconds){return Math.floor(seconds/60).toString().padStart(2,"0")+":"+Math.floor(seconds%60).toString().padStart(2,"0");}
function titleCase(s){return s ? s.charAt(0).toUpperCase()+s.slice(1) : "—";}
function angle(v){return v==null?"—":v+"°";}
function plan(){return {exercise:ui.exercise.value,side:ui.side.value,sets:Number(ui.sets.value),reps:Number(ui.reps.value)};}
function updatePlan(){
  const ex=exercises.find(x=>x.key===ui.exercise.value);
  ui["exercise-view"].textContent=ex?.view||"";
  if(!session || session.finished){
    const {sets,reps}=plan();if(Number.isFinite(sets*reps)&&sets>0&&reps>0){
      ui["rep-target"].textContent=" / "+sets*reps;ui.progress.max=sets*reps;ui.progress.value=0;
      ui["rep-count"].textContent="0";ui["set-count"].textContent="0 / "+sets;ui["set-reps"].textContent="0 / "+reps;
    }
    ui["primary-label"].textContent=ex?.joint||"Joint angle";
  }
}
function controls(){
  const active=session&&!session.finished;
  for(const node of [ui.exercise,ui.side,ui.sets,ui.reps])node.disabled=busy||active||!exercises.length;
  ui["start-demo"].hidden=!!active;ui["start-demo"].disabled=busy||!exercises.length;
  ui["start-camera"].hidden=!!active;ui["start-camera"].disabled=busy||!configured||!navigator.mediaDevices?.getUserMedia||!exercises.length;
  ui.stop.hidden=!active;ui.stop.disabled=busy;
  ui.resume.hidden=!active||running;ui.resume.disabled=busy||(session?.mode==="camera"&&!configured);
  ui["clear-history"].disabled=busy||!!active;
}
function stageFor(mode){
  ui.placeholder.hidden=!!mode;ui.video.hidden=mode!=="camera";ui.overlay.hidden=!mode;
  ui["stage-label"].hidden=!mode;
  ui["stage-label"].textContent=mode==="demo"?"SYNTHETIC LANDMARKS · NO CAMERA":"LOCAL CAMERA";
  ui["mode-label"].textContent=mode==="demo"?"Synthetic demo · no model inference":mode==="camera"?"Camera mode · local model":"Camera off";
  ctx.clearRect(0,0,ui.overlay.width,ui.overlay.height);
}
function draw(points,w,h){
  if(!points?.length){ctx.clearRect(0,0,ui.overlay.width,ui.overlay.height);return;}
  ui.overlay.width=w;ui.overlay.height=h;
  const valid=p=>p&&p.visibility>=.65&&Number.isFinite(p.x)&&Number.isFinite(p.y);
  const pxy=p=>[p.x*w,p.y*h];
  ctx.lineWidth=Math.max(2,w/180);ctx.lineCap="round";ctx.strokeStyle="#ff965e";ctx.shadowColor="#000";ctx.shadowBlur=4;
  for(const [a,b] of connections)if(valid(points[a])&&valid(points[b])){
    ctx.beginPath();ctx.moveTo(...pxy(points[a]));ctx.lineTo(...pxy(points[b]));ctx.stroke();
  }
  ctx.shadowBlur=0;ctx.fillStyle="#fff8eb";
  for(const p of points)if(valid(p)){ctx.beginPath();ctx.arc(...pxy(p),Math.max(3,w/125),0,Math.PI*2);ctx.fill();}
}
function render(s){
  session=s;const t=s.tracking;
  ui["rep-count"].textContent=s.counted_reps;ui["rep-target"].textContent=" / "+s.target_sets*s.target_reps;
  ui.progress.max=s.target_sets*s.target_reps;ui.progress.value=s.counted_reps;
  ui["set-count"].textContent=s.completed_sets+" / "+s.target_sets;
  ui["set-reps"].textContent=(s.completed?s.target_reps:s.current_set_reps)+" / "+s.target_reps;
  ui["tracked-side"].textContent=titleCase(t.side);ui["primary-label"].textContent=t.primary_label;ui["primary-angle"].textContent=angle(t.primary_angle);
  ui["secondary-label"].textContent=t.secondary_label;ui["secondary-angle"].textContent=angle(t.secondary_angle);
  ui.elapsed.textContent=duration(s.duration_seconds);
  ui.phase.textContent=s.finished?(s.completed?"Target reached":"Session ended"):phaseText[t.phase]||"Tracking";
  ui["track-status"].textContent=s.finished?"Saved":t.tracked?"Pose tracked":"Waiting for pose";
  ui["track-status"].className="pill "+(s.finished?"finished":t.tracked?"tracked":"");
  const cue=s.finished?(s.completed?"Target reached. Summary saved.":"Session ended. Summary saved."):t.cue;
  if(ui.cue.textContent!==cue)ui.cue.textContent=cue;
  draw(s.landmarks,s.frame_width,s.frame_height);
  if(ui.voice.checked&&"speechSynthesis" in window&&(t.rep_added||s.finished)){
    speechSynthesis.cancel();
    const utterance=new SpeechSynthesisUtterance(s.finished?"Session saved.":"Repetition "+s.counted_reps+" counted.");
    speechSynthesis.speak(utterance);
  }
  controls();
}
function stopMedia(){if(stream){stream.getTracks().forEach(t=>t.stop());stream=null;}ui.video.srcObject=null;}
function halt(cancelSpeech=true){running=false;generation++;clearTimeout(timer);stopMedia();if(cancelSpeech&&"speechSynthesis" in window)speechSynthesis.cancel();}
function pauseWithError(message){halt();stageFor(null);ui["track-status"].textContent="Paused";ui["track-status"].className="pill";ui.phase.textContent="Session paused";showError(message);controls();}
async function camera(){
  if(!navigator.mediaDevices?.getUserMedia)throw Error("Camera access requires localhost or HTTPS and a supported browser.");
  stream=await navigator.mediaDevices.getUserMedia({video:{width:{ideal:640},height:{ideal:480},facingMode:"user"},audio:false});
  ui.video.srcObject=stream;ui.video.hidden=false;
  await ui.video.play();
}
async function encode(){
  if(!ui.video.videoWidth||!ui.video.videoHeight)return null;
  const scale=Math.min(1,640/Math.max(ui.video.videoWidth,ui.video.videoHeight));
  scratch.width=Math.max(1,Math.round(ui.video.videoWidth*scale));
  scratch.height=Math.max(1,Math.round(ui.video.videoHeight*scale));
  scratch.getContext("2d").drawImage(ui.video,0,0,scratch.width,scratch.height);
  const blob=await new Promise(resolve=>scratch.toBlob(resolve,"image/jpeg",.75));
  if(!blob)throw Error("Unable to encode the camera frame.");
  const data=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onerror=reject;reader.onload=()=>resolve(reader.result.split(",")[1]);reader.readAsDataURL(blob);});
  return {data};
}
async function tick(token){
  if(!running||token!==generation||!session)return;
  try{
    const mode=session.mode,id=session.id;
    const body=mode==="camera"?await encode():undefined;
    if(!running||token!==generation)return;
    if(mode==="camera"&&!body){timer=setTimeout(()=>tick(token),120);return;}
    inFlight=api("workouts/"+id+(mode==="demo"?"/demo-step":"/frame"),"POST",body);
    const snapshot=await inFlight;
    if(!running||token!==generation)return;
    render(snapshot);
    if(snapshot.finished){halt(false);stageFor(null);await loadHistory();controls();return;}
  }catch(e){
    if(token!==generation)return;
    if(e.status!==429){pauseWithError(e.message||"Tracking failed.");return;}
  }finally{inFlight=null;}
  if(running&&token===generation)timer=setTimeout(()=>tick(token),session.mode==="demo"?170:120);
}
function beginLoop(){stageFor(session.mode);running=true;generation++;controls();tick(generation);}
async function start(mode){
  if(busy||!ui.plan.reportValidity())return;
  busy=true;showError();controls();let created=false;
  try{
    if(mode==="camera")await camera();
    const s=await api("workouts","POST",{...plan(),mode});created=true;render(s);beginLoop();
  }catch(e){halt();stageFor(null);showError(e.message||"Could not start.");if(!created)await restoreActive();}
  finally{busy=false;controls();}
}
async function resume(){
  if(busy||!session||session.finished)return;
  busy=true;showError();controls();
  try{if(session.mode==="camera")await camera();beginLoop();}
  catch(e){pauseWithError(e.message||"Could not resume camera.");}
  finally{busy=false;controls();}
}
async function end(){
  if(busy||!session||session.finished)return;
  busy=true;const pending=inFlight;halt();stageFor(null);controls();
  try{if(pending)await pending.catch(()=>{});const s=await api("workouts/"+session.id+"/end","POST");render(s);draw([],1,1);showError();await loadHistory();}
  catch(e){showError(e.message||"Unable to save.");if(e.status===404){session=null;controls();await loadHistory();}}
  finally{busy=false;controls();}
}
function renderHistory(){
  const rows=history.filter(r=>ui["history-filter"].value==="all"||r.mode===ui["history-filter"].value);
  ui["history-body"].replaceChildren();ui["history-empty"].hidden=!!rows.length;
  ui["history-empty"].textContent=history.length?"No matching sessions.":"No sessions yet. Finish one to see it here.";
  for(const r of rows){
    const tr=document.createElement("tr"),name=exercises.find(x=>x.key===r.exercise)?.name||r.exercise;
    for(const value of [name,r.mode==="demo"?"Synthetic demo":"Camera",r.counted_reps+"/"+r.target_sets*r.target_reps,r.completed_sets+"/"+r.target_sets,duration(r.duration_seconds),new Date(r.ended_at).toLocaleString(),r.completed?"Target reached":"Ended early"]){
      const td=document.createElement("td");td.textContent=value;tr.append(td);
    }ui["history-body"].append(tr);
  }
}
async function loadHistory(){
  try{history=await api("history");renderHistory();ui["history-error"].hidden=true;}
  catch(e){ui["history-error"].textContent=e.message;ui["history-error"].hidden=false;}
}
async function restoreActive(){
  try{const s=await api("workouts/active");if(s){ui.exercise.value=s.exercise;ui.side.value=s.side;ui.sets.value=s.target_sets;ui.reps.value=s.target_reps;updatePlan();render(s);ui.phase.textContent="Paused · resume or end";ui["track-status"].textContent="Paused";}}
  catch(e){showError(e.message);}
  controls();
}
async function init(){
  controls();
  try{
    const [list,status]=await Promise.all([api("exercises"),api("status")]);exercises=list;configured=status.configured;
    for(const ex of list){const el=document.createElement("option");el.value=ex.key;el.textContent=ex.name;ui.exercise.append(el);}
    ui["model-status"].textContent=configured?"Pose model configured":"Demo ready · model optional";
    ui["model-status"].classList.add(configured?"ready":"limited");
    ui["camera-hint"].textContent=configured?(navigator.mediaDevices?.getUserMedia?"Camera requests permission when started.":"Camera requires localhost or HTTPS."):"Install pose dependencies and model (see README).";
    updatePlan();await restoreActive();await loadHistory();
  }catch(e){showError(e.message);ui["model-status"].textContent="Server unavailable";}
  controls();
}
ui.plan.addEventListener("submit",e=>e.preventDefault());
for(const node of [ui.exercise,ui.sets,ui.reps])node.addEventListener("change",updatePlan);
ui["start-demo"].addEventListener("click",()=>start("demo"));ui["start-camera"].addEventListener("click",()=>start("camera"));
ui.resume.addEventListener("click",resume);ui.stop.addEventListener("click",end);
ui["history-filter"].addEventListener("change",renderHistory);
ui["clear-history"].addEventListener("click",async()=>{if(!confirm("Delete all saved workout summaries for this browser?"))return;try{await api("history","DELETE");await loadHistory();}catch(e){ui["history-error"].textContent=e.message;ui["history-error"].hidden=false;}});
window.addEventListener("pagehide",()=>halt());
init();

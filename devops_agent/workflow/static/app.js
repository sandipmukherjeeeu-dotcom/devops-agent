"use strict";
const $=id=>document.getElementById(id);
const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=String(text);if(cls)n.className=cls;return n;};
const stages=[
 {id:"intake",name:"Feature request",kind:"Trigger",symbol:"IN",x:32,y:88},
 {id:"plan",name:"Product manager",kind:"Planning agent",symbol:"PM",x:258,y:88},
 {id:"develop",name:"Developer",kind:"Implementation agent",symbol:"DEV",x:484,y:88},
 {id:"qa",name:"QA engineer",kind:"Acceptance gate",symbol:"QA",x:710,y:88},
 {id:"ci",name:"GitHub Actions",kind:"CI verification gate",symbol:"CI",x:710,y:294},
 {id:"release",name:"DevOps engineer",kind:"Release review",symbol:"OPS",x:936,y:88},
 {id:"approve",name:"Independent approval",kind:"Human decision",symbol:"OK",x:1162,y:88},
 {id:"rework",name:"Revision required",kind:"Failure handoff",symbol:"↺",x:484,y:460}
];
const edges=[
 {from:"intake",to:"plan",points:[[222,134],[258,134]]},
 {from:"plan",to:"develop",points:[[448,134],[484,134]]},
 {from:"develop",to:"qa",points:[[674,134],[710,134]]},
 {from:"qa",to:"release",points:[[900,134],[936,134]]},
 {from:"release",to:"approve",points:[[1126,134],[1162,134]]},
 {from:"develop",to:"ci",points:[[579,180],[579,340],[710,340]],label:"CI observation",labelAt:[583,324]},
 {from:"ci",to:"release",points:[[900,340],[1031,340],[1031,181]],label:"CI success",labelAt:[911,325]},
 {from:"qa",to:"rework",points:[[805,180],[805,220],[691,220],[691,506],[674,506]],label:"QA failure",labelAt:[694,215],failure:true},
 {from:"ci",to:"rework",points:[[805,386],[805,420],[710,420],[710,530],[674,530]],label:"CI failure",labelAt:[716,408],failure:true},
 {from:"rework",to:"develop",points:[[484,506],[444,506],[444,209],[579,209],[579,181]],label:"Revise",labelAt:[449,420],rework:true}
];
const width=1430,height=610;
let token="",role="",ticket=null,tickets=[],events=[],selected="intake",zoom=1,pan={x:0,y:0},drag=null,busy=false,loadInFlight=false;
const text=(id,value)=>$(id).textContent=value;
const pretty=s=>String(s||"waiting").replaceAll("_"," ");
const status=(message,error=false)=>{text("notice",message);$("notice").className=error?"error":"";};
function gateStates(){
 const t=ticket||{};
 const linked=t.require_ci===true;
 const qa=t.qa||null,ci=t.ci||null;
 const qaBad=qa&&(qa.failed>0||!qa.reviewed_acceptance);
 const ciStale=linked&&ci?.state==="success"&&(!Number.isFinite(Date.parse(ci.checked_at))||Date.now()-Date.parse(ci.checked_at)>600000||Date.now()<Date.parse(ci.checked_at));
 const ciBad=linked&&ci&&(["failure","unavailable"].includes(ci.state)||ciStale);
 const ciOK=!linked||(ci?.state==="success"&&!ciStale);
 const releaseBlocked=t.release&&linked&&!ciOK;
 return {
 intake:t.id?["ok","Submitted"]:["idle","Awaiting request"],
 plan:t.role_handoffs?["ok","Scope prepared"]:t.state==="requested"?["ready","Ready to plan"]:["idle","Waiting"],
 develop:t.development?["ok","Revision recorded"]:t.state==="planned"?["ready","Ready"]:["idle","Waiting"],
 qa:qaBad?["bad","QA failed"]:qa?["ok",qa.passed+" tests passed"]:t.development?["ready","Ready for QA"]:["idle","Waiting"],
 ci:!linked?["skip","Not required"]:ciBad?["bad",ciStale?"Stale CI evidence":pretty(ci.state)]:ci?.state==="success"?["ok","Verified success"]:t.development?["ready",ci?pretty(ci.state):"Awaiting evidence"]:["idle","Waiting"],
 release:releaseBlocked?["bad","CI gate not satisfied"]:t.release?["ok","Manifest prepared"]:t.state==="qa_passed"&&ciOK?["ready","Ready for review"]:t.state==="qa_passed"&&!ciOK?["bad","Waiting for CI"]:["idle","Waiting"],
 approve:t.state==="approved_for_manual_release"?["ok","Manual release approved"]:t.state==="rejected"?["bad","Rejected"]:releaseBlocked?["bad","CI gate not satisfied"]:t.state==="release_ready"?["ready","Awaiting decision"]:["idle","Waiting"],
 rework:qaBad||ciBad?["bad","Investigation required"]:["idle","No active failure"]
 };
}
function drawEdges(states){
 const canvas=$("connections"),ctx=canvas.getContext("2d");
 ctx.clearRect(0,0,width,height);
 for(const edge of edges){
  const sourceState=states[edge.from][0],targetState=states[edge.to][0];
  const blocked=!!edge.failure&&(sourceState==="bad");
  const loop=edge.rework&&states.rework[0]==="bad";
  let color="#40536b";
  if(edge.failure||edge.rework)color=blocked||loop?"#ff9299":"#34465d";
  else if(sourceState==="ok")color="#77e0b7";
  else if(sourceState==="ready")color="#7596dc";
  const pts=edge.points;
  ctx.beginPath();ctx.strokeStyle=color;ctx.lineWidth=blocked||loop?2.5:2;
  ctx.lineJoin="round";ctx.lineCap="round";
  ctx.setLineDash(edge.failure||edge.rework||sourceState==="skip"?[6,5]:[]);
  ctx.moveTo(...pts[0]);for(const p of pts.slice(1))ctx.lineTo(...p);ctx.stroke();ctx.setLineDash([]);
  const last=pts.at(-1),prev=pts.at(-2),angle=Math.atan2(last[1]-prev[1],last[0]-prev[0]);
  ctx.beginPath();ctx.fillStyle=color;ctx.moveTo(...last);ctx.lineTo(last[0]-9*Math.cos(angle-.5),last[1]-9*Math.sin(angle-.5));ctx.lineTo(last[0]-9*Math.cos(angle+.5),last[1]-9*Math.sin(angle+.5));ctx.closePath();ctx.fill();
  if(edge.label){ctx.font="11px system-ui";ctx.fillStyle=blocked||loop?"#ffadb0":"#93a5bb";ctx.fillText(edge.label,...edge.labelAt);}
 }
}
function render(){
 const states=gateStates(), holder=$("nodes");holder.replaceChildren();
 for(const step of stages){
  const state=states[step.id];
  const node=el("button",undefined,"node "+state[0]+(step.id===selected?" selected":""));
  node.type="button";node.style.left=step.x+"px";node.style.top=step.y+"px";node.setAttribute("aria-label",step.name+": "+state[1]);
  const top=el("div",undefined,"node-top"),symbol=el("span",step.symbol,"symbol"),title=el("span",step.name,"name");title.append(el("span",step.kind,"kind"));top.append(symbol,title);node.append(top,el("div",state[1],"state"));
  node.onclick=()=>{selected=step.id;render();};holder.append(node);
 }
 drawEdges(states);drawInspector(states);
 const t=ticket;
 text("ticket-title",t?.title||"No ticket selected");
 text("stage",t?pretty(t.state):"—");
 text("qa-count",t?.qa?t.qa.passed+" passed / "+t.qa.failed+" failed":"—");
 text("ci-summary",t?(!t.require_ci?"Not required":pretty(t.ci?.state||"pending")):"—");
 text("observation",t?"Work item "+t.id.slice(0,8)+" · revision "+t.version:"Select a work item");
}
function fact(parent,key,value){
 if(value===null||value===undefined||value==="")return;
 const item=el("div",undefined,"fact");item.append(el("strong",key),el("span",Array.isArray(value)?value.join("\n"):typeof value==="object"?JSON.stringify(value,null,2):value));parent.append(item);
}
function action(parent,label,fn){
 const b=el("button",label);b.type="button";b.disabled=busy;
 b.onclick=async()=>{if(busy)return;busy=true;b.disabled=true;try{await fn();}catch(error){status(error.message,true);}finally{busy=false;render();}};
 parent.append(b);
}
function teamLink(parent,label){const a=el("a",label,"outline");a.href="/team";parent.append(a);}
function drawInspector(states){
 const e=$("evidence"),a=$("actions"),ev=$("events"),t=ticket,step=stages.find(s=>s.id===selected);
 text("selected-title",step.name);text("selected-state",states[selected][1]);$("selected-state").className="state-badge "+states[selected][0];
 e.replaceChildren();a.replaceChildren();ev.replaceChildren();
 if(!t){e.append(el("p","Connect and select a work item."));ev.append(el("p","No activity loaded."));return;}
 const handoff=roleName=>t.role_handoffs?.find(h=>h.role===roleName);
 const showHandoff=name=>{const h=handoff(name);if(h){fact(e,"Deliverable",h.deliverable);fact(e,"Handoff",h.items);if(h.advisory?.text)fact(e,"Optional AI advice",h.advisory.text);}};
 const advance=async(endpoint,body={})=>{await api("tickets/"+t.id+"/"+endpoint,body);await load(true);status("Workflow updated.");};
 if(selected==="intake"){fact(e,"Requirement",t.requirement);fact(e,"Acceptance criteria",t.acceptance);fact(e,"Mode",t.mode);}
 if(selected==="plan"){showHandoff("product_manager");if(role==="operator"&&t.state==="requested")action(a,"Run team planning",()=>advance("plan"));}
 if(selected==="develop"){
  showHandoff("developer");fact(e,"Recorded revision",t.development?.commit||t.development?.sha256);fact(e,"Implementation evidence",t.development?.change_summary);
  if(role==="operator"&&t.mode==="demo"&&t.state==="planned")action(a,"Prepare bundled feature",()=>advance("demo-develop"));
  if(role==="operator"&&t.mode==="project")teamLink(a,"Record or revise development evidence");
 }
 if(selected==="qa"){
  showHandoff("qa_engineer");if(t.qa){fact(e,"Evidence origin",t.qa.evidence_origin);fact(e,"Results",t.qa.passed+" passed / "+t.qa.failed+" failed");fact(e,"Acceptance reviewed",t.qa.reviewed_acceptance?"Yes":"No");fact(e,"Test cases",t.qa.tests?.map(x=>(x.passed?"PASS: ":"FAIL: ")+x.case));fact(e,"Notes",t.qa.notes);}
  if(role==="operator"&&t.mode==="demo"&&t.state==="developed")action(a,"Execute bundled QA tests",()=>advance("demo-qa"));
  if(role==="operator"&&t.mode==="project")teamLink(a,"Record QA evidence");
 }
 if(selected==="ci"){
  if(!t.require_ci)fact(e,"Policy","This ticket does not require GitHub CI verification.");
  else{fact(e,"Workflow",t.ci?.workflow);fact(e,"Repository",t.ci?.repo);fact(e,"Commit",t.ci?.commit||t.development?.commit);fact(e,"Result",pretty(t.ci?.state||"pending"));fact(e,"Observed at",t.ci?.checked_at);fact(e,"Run reference",t.ci?.run_url);fact(e,"Details",t.ci?.reason);}
  if(role==="operator"&&t.require_ci&&t.development&&["developed","qa_passed","qa_failed","release_ready"].includes(t.state))action(a,"Refresh GitHub CI evidence",()=>advance("refresh-ci"));
 }
 if(selected==="release"){
  showHandoff("devops_engineer");fact(e,"Release revision",t.release?.revision);fact(e,"Release notes",t.release?.notes);fact(e,"Rollback plan",t.release?.rollback_plan);
  fact(e,"Release policy","Requires accepted QA, any configured CI gate, and independent approval. No automatic deployment.");
  if(role==="operator")teamLink(a,"Prepare release review");
 }
 if(selected==="approve"){
  fact(e,"Release decision",t.decision?pretty(t.state):"Not yet decided");fact(e,"Review note",t.decision?.note);fact(e,"Reviewer",t.decision?.actor);
  if(role==="approver")teamLink(a,"Review approval in delivery team");
 }
 if(selected==="rework"){
  fact(e,"Gate status",states.rework[1]);fact(e,"QA status",t.qa?t.qa.failed+" failed":"No QA evidence");fact(e,"CI status",t.require_ci?pretty(t.ci?.state||"pending"):"Not required");
  fact(e,"Next step","Review failed evidence, record a corrected revision or repeat the relevant authorized checks.");if(role==="operator")teamLink(a,"Open work item for revision");
 }
 for(const item of events.slice(-6).reverse())fact(ev,pretty(item.stage),new Date(item.at).toLocaleString()+" · "+item.actor);
 if(!events.length)ev.append(el("p","No activity yet."));
}
async function api(path,body,base="/api/v1/team/"){
 const options={headers:{Authorization:"Bearer "+token}};
 if(body!==undefined){options.method="POST";options.headers["Content-Type"]="application/json";options.body=JSON.stringify(body);}
 const response=await fetch(base+path,options),data=await response.json();
 if(!response.ok)throw Error(typeof data.detail==="string"?data.detail:"Request failed");
 return data;
}
async function load(force=false){
 if(!token||loadInFlight)return;
 if(busy&&!force)return;
 loadInFlight=true;
 try{
  const selectedId=$("ticket").value||ticket?.id;
  const list=await api("tickets");
  tickets=list;ticket=tickets.find(t=>t.id===selectedId)||tickets[0]||null;
  const select=$("ticket");select.replaceChildren(new Option(tickets.length?"Select a work item":"No work items", ""));
  for(const t of tickets)select.append(new Option(t.title+" · "+pretty(t.state),t.id));
  select.value=ticket?.id||"";select.disabled=!role;
  events=ticket?await api("tickets/"+ticket.id+"/events"):[];
  render();
 }finally{loadInFlight=false;}
}
$("login").onsubmit=async event=>{
 event.preventDefault();token=$("token").value;$("token").value="";
 try{role=(await api("me",undefined,"/api/v1/")).role;text("identity",role);$("refresh").disabled=false;await load(true);status("Connected.");}
 catch(error){token="";role="";ticket=null;tickets=[];events=[];text("identity","Disconnected");$("refresh").disabled=true;$("ticket").replaceChildren(new Option("Connect to load work items",""));$("ticket").disabled=true;render();status(error.message,true);}
};
$("disconnect").onclick=()=>location.reload();
$("refresh").onclick=async()=>{try{await load(true);status("Evidence refreshed.");}catch(error){status(error.message,true);}};
$("ticket").onchange=async()=>{ticket=tickets.find(t=>t.id===$("ticket").value)||null;selected="intake";try{await load(true);}catch(error){status(error.message,true);}};
function transform(){$("world").style.transform="translate("+pan.x+"px, "+pan.y+"px) scale("+zoom+")";text("zoom-value",Math.round(zoom*100)+"%");}
function fit(){const v=$("viewport");zoom=Math.min(1,(v.clientWidth-24)/width,(v.clientHeight-24)/height);if(zoom<=0)zoom=.5;pan={x:(v.clientWidth-width*zoom)/2,y:(v.clientHeight-height*zoom)/2};transform();}
function changeZoom(factor){const v=$("viewport"),cx=v.clientWidth/2,cy=v.clientHeight/2;const next=Math.max(.25,Math.min(1.8,zoom*factor));pan={x:cx-(cx-pan.x)*next/zoom,y:cy-(cy-pan.y)*next/zoom};zoom=next;transform();}
$("fit").onclick=fit;$("zoom-in").onclick=()=>changeZoom(1.2);$("zoom-out").onclick=()=>changeZoom(1/1.2);
const viewport=$("viewport");viewport.addEventListener("pointerdown",ev=>{if(ev.target.closest(".node")||ev.button!==0)return;drag={x:ev.clientX,y:ev.clientY,pan:{...pan}};viewport.setPointerCapture(ev.pointerId);viewport.classList.add("panning");});
viewport.addEventListener("pointermove",ev=>{if(!drag)return;pan={x:drag.pan.x+ev.clientX-drag.x,y:drag.pan.y+ev.clientY-drag.y};transform();});
function endDrag(){drag=null;viewport.classList.remove("panning");}
viewport.addEventListener("pointerup",endDrag);viewport.addEventListener("pointercancel",endDrag);
window.addEventListener("resize",fit);setInterval(()=>{if(token&&!busy)load().catch(()=>status("Live refresh unavailable. Use Refresh.",true));},15000);
render();fit();

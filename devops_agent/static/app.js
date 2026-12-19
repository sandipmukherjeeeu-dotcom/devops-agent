"use strict";
let token = "", role = "", currentRuns = [];
const $ = (id) => document.getElementById(id);
const el = (tag, content, cls) => {const node=document.createElement(tag); if(content!==undefined) node.textContent=String(content); if(cls)node.className=cls;return node;};
function msg(text,err=false){$("message").textContent=text; $("message").className=err?"error":"";}
async function api(path,body){
  const opts={headers:{Authorization:"Bearer "+token}};
  if(body!==undefined){opts.method="POST";opts.headers["Content-Type"]="application/json";opts.body=JSON.stringify(body);}
  const res=await fetch("/api/v1/"+path,opts);const data=await res.json();
  if(!res.ok)throw Error(typeof data.detail==="string"?data.detail:"Request validation failed");
  return data;
}
function tag(value){return el("span",value.replaceAll("_"," "),"tag "+value);}
function item(title,state){const n=el("div",undefined,"item"),h=el("div",undefined,"title");h.append(el("span",title),tag(state));n.append(h);return n;}
function timestamp(t){return new Date(t).toLocaleString();}
function info(parent,text){parent.append(el("p",text));}
function button(parent,text,fn){const b=el("button",text,"secondary");b.type="button";b.onclick=async()=>{b.disabled=true;try{await fn();}catch(e){msg(e.message,true);}finally{b.disabled=false;}};parent.append(b);}
function showEvidence(run){
  const target=$("evidence");target.replaceChildren();
  if(!run){target.append(el("p","No assessment yet."));return;}
  const root=item(run.asset+" · "+run.task,run.status);
  info(root,"Observed "+timestamp(run.observed_at)+(run.stale?" · stale evidence":" · snapshot only"));
  const grid=el("div",undefined,"data-grid");
  for(const [key,val] of Object.entries(run.metrics)){grid.append(el("span",key.replaceAll("_"," ")),el("strong",val));}root.append(grid);
  if(!Object.keys(run.metrics).length)info(root,"No metrics for this task.");
  if(run.findings.length===0)info(root,"No threshold breaches in available evidence.");
  for(const f of run.findings){const card=item(f.code.replaceAll("_"," "),f.severity);info(card,f.detail);info(card,f.recommended_review);
    if(role==="operator"){const actions=el("div",undefined,"actions");button(actions,"Propose review",async()=>{await api("plans",{run_id:run.id,finding_code:f.code});await refresh();msg("Review proposal created.");});card.append(actions);}root.append(card);}
  if(run.ai_summary)info(root,"AI narrative (unverified): "+run.ai_summary);
  if(run.ai_status==="unavailable")info(root,"Local AI summary unavailable; deterministic diagnostics still complete.");
  if(run.missing_metrics.length)info(root,"Not observed: "+run.missing_metrics.join(", "));
  info(root,run.limitations[0]);target.append(root);
}
async function refresh(){
  const [assets,runs,plans,events]=await Promise.all(["assets","runs","plans","audit"].map(x=>api(x)));currentRuns=runs;
  $("assetCount").textContent=assets.length;$("runCount").textContent=runs.length;
  $("criticalCount").textContent=runs[0]?.findings.filter(f=>f.severity==="critical").length??0;
  $("pendingCount").textContent=plans.filter(p=>p.state==="pending").length;
  const old=$("asset").value;$("asset").replaceChildren(new Option("local · runtime","local"));
  for(const a of assets){if(a.asset!=="local")$("asset").append(new Option(a.asset+" · "+a.kind,a.asset));}
  if([...$("asset").options].some(o=>o.value===old))$("asset").value=old;
  const rs=$("runs");rs.replaceChildren();if(!runs.length)info(rs,"No assessments yet.");
  for(const run of runs.slice(0,15)){const n=item(run.asset+" · "+run.task,run.status);info(n,timestamp(run.created_at)+" · "+run.findings.length+" findings");button(n,"View evidence",()=>showEvidence(run));rs.append(n);}
  showEvidence(runs[0]);
  const ps=$("plans");ps.replaceChildren();if(!plans.length)info(ps,"No review proposals.");
  for(const p of plans){const n=item(p.asset+" · "+p.finding.code,p.state);info(n,p.finding.recommended_review);info(n,p.execution);
    if(p.state==="pending"&&role==="approver"){const note=el("input");note.placeholder="Decision note";note.maxLength=500;note.setAttribute("aria-label","Decision note");n.append(note);const actions=el("div",undefined,"actions");
      for(const approve of [true,false])button(actions,approve?"Approve review":"Reject",async()=>{if(!note.value.trim())throw Error("Enter a decision note.");await api("plans/"+p.id+"/decision",{approve,note:note.value});await refresh();msg("Review decision recorded.");});n.append(actions);
    }if(p.decision_note)info(n,p.decision_note);ps.append(n);}
  const au=$("audit");au.replaceChildren();if(!events.length)info(au,"No audit events.");
  for(const a of events.slice(0,20)){const n=el("div",undefined,"item");n.append(el("strong",a.event),el("p",timestamp(a.time)+" · "+a.actor+" · "+a.object_id));au.append(n);}
}
$("login").onsubmit=async(e)=>{e.preventDefault();token=$("token").value;$("token").value="";try{role=(await api("me")).role;$("identity").textContent=role;$("runBtn").disabled=role!=="operator";await refresh();msg("Connected.");}catch(err){token="";role="";$("identity").textContent="Disconnected";$("runBtn").disabled=true;msg(err.message,true);}};
$("logout").onclick=()=>{token="";location.reload();};
$("refresh").onclick=async()=>{try{await refresh();msg("Updated.");}catch(e){msg(e.message,true);}};
$("runForm").onsubmit=async(e)=>{e.preventDefault();$("runBtn").disabled=true;try{const body={asset:$("asset").value,ai_summary:$("ai").checked};const q=$("question").value.trim();const run=await api(q?"ask":"runs",q?{...body,question:q}:{...body,task:$("task").value});await refresh();showEvidence(run);msg("Assessment completed.");}catch(err){msg(err.message,true);}finally{$("runBtn").disabled=role!=="operator";}};

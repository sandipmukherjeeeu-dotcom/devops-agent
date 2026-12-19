"use strict";
let token="",role="",active=null,tickets=[];
const $=id=>document.getElementById(id);
const e=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=String(text);if(cls)n.className=cls;return n;};
function status(text,error=false){$("status").textContent=text;$("status").className=error?"error":"";}
async function api(path,body,base="/api/v1/team/"){
 const opts={headers:{Authorization:"Bearer "+token}};if(body!==undefined){opts.method="POST";opts.body=JSON.stringify(body);opts.headers["Content-Type"]="application/json";}
 const res=await fetch(base+path,opts),data=await res.json();if(!res.ok)throw Error(typeof data.detail==="string"?data.detail:"Validation failed");return data;
}
function info(parent,title,text){const n=e("div",undefined,"item");n.append(e("strong",title),e("p",text));parent.append(n);return n;}
function btn(parent,text,action){const b=e("button",text);b.type="button";b.onclick=async()=>{b.disabled=true;try{await action();}catch(err){status(err.message,true);}finally{b.disabled=false;}};parent.append(b);}
const stages=["requested","planned","developed","qa_passed","release_ready","approved_for_manual_release"];
function draw(t){
 const target=$("details"), actions=$("actions"), pipe=$("pipeline");target.replaceChildren();actions.replaceChildren();pipe.replaceChildren();
 $("ticket-title").textContent=t.title;$("state").textContent=t.state.replaceAll("_"," ");
 let index=stages.indexOf(t.state);if(t.state==="qa_failed")index=3;if(t.state==="rejected")index=5;
 for(let i=0;i<stages.length;i++)pipe.append(e("div",["Request","Plan","Development","QA","Release review","Approval"][i],"step "+(i<index?"done":i===index?"current":"")));
 info(target,"Requirement",t.requirement);for(const c of t.acceptance)info(target,"Acceptance criterion",c);
 for(const a of t.role_handoffs||[]){const n=info(target,a.role.replaceAll("_"," ")+" · "+a.deliverable,a.items.join(" • "));if(a.advisory)n.append(e("p","Optional AI advice: "+(a.advisory.text||"unavailable")));}
 if(t.development)info(target,"Development evidence",t.development.change_summary+" · "+(t.development.commit||t.development.sha256));
 if(t.require_ci){const ci=t.ci;const n=info(target,"GitHub CI gate",ci?ci.state+" · "+ci.workflow+" · "+ci.commit:"Waiting for recorded commit and GitHub evidence");if(ci?.run_url){const a=e("a","View GitHub run");a.href=ci.run_url;a.target="_blank";a.rel="noopener noreferrer";n.append(a);}if(ci?.reason)n.append(e("p",ci.reason));}
 if(t.qa){const q=info(target,t.qa.evidence_origin,t.qa.passed+" passed, "+t.qa.failed+" failed");for(const test of t.qa.tests||[])q.append(e("p",(test.passed?"PASS ":"FAIL ")+test.case,test.passed?"pass":"fail"));if(t.qa.notes)q.append(e("p",t.qa.notes));}
 if(t.release)info(target,"Release manifest",t.release.revision+" · "+t.release.passed+" passed · "+t.release.release_action+" · "+t.release.notes+" · Rollback: "+t.release.rollback_plan);
 if(t.decision)info(target,"Decision",t.decision.note);
 const step=async(path,body={})=>{active=await api("tickets/"+t.id+"/"+path,body);await refresh();status("Updated: "+active.state.replaceAll("_"," "));};
 const field=(form,label,name,type="text",value="")=>{const l=e("label",label),i=e(type==="textarea"?"textarea":"input");if(type!=="textarea")i.type=type;i.name=name;i.value=value;i.required=true;l.append(i);form.append(l);return i;};
 function form(label,build,submit){const f=e("form");const vals=build(f);const b=e("button",label);f.append(b);f.onsubmit=async ev=>{ev.preventDefault();b.disabled=true;try{await submit(vals);}catch(err){status(err.message,true);}finally{b.disabled=false;}};actions.append(f);}
 if(role==="operator"){
  if(t.require_ci&&t.development&&["developed","qa_passed","qa_failed","release_ready"].includes(t.state))btn(actions,"Refresh GitHub CI evidence",()=>step("refresh-ci"));
  if(t.state==="requested")btn(actions,"Run team planning",()=>step("plan"));
  if(t.state==="planned"&&t.mode==="demo")btn(actions,"Developer: prepare demo feature",()=>step("demo-develop"));
  if(t.state==="developed"&&t.mode==="demo")btn(actions,"QA: execute acceptance tests",()=>step("demo-qa"));
  if(["planned","qa_failed","developed","qa_passed","release_ready"].includes(t.state)&&t.mode==="project")form("Record development evidence",f=>({sha:field(f,"Reviewed commit (40 lowercase hex)","sha"),summary:field(f,"Change summary","summary","textarea")}),v=>step("develop",{commit:v.sha.value,change_summary:v.summary.value}));
  if(t.state==="developed"&&t.mode==="project")form("Record QA result",f=>{const v={ci:field(f,"CI run reference","ci"),pass:field(f,"Passed tests","passed","number","0"),fail:field(f,"Failed tests","failed","number","0"),notes:field(f,"QA evidence and limitations","notes","textarea")};const l=e("label","Acceptance criteria independently reviewed");v.review=e("input");v.review.type="checkbox";l.append(v.review);f.append(l);return v;},v=>step("qa",{commit:t.development.commit,ci_reference:v.ci.value,passed:Number(v.pass.value),failed:Number(v.fail.value),notes:v.notes.value,reviewed_acceptance:v.review.checked}));
  if(t.state==="qa_passed")form("DevOps: prepare release review",f=>({notes:field(f,"Release notes","notes","textarea",t.mode==="demo"?"Bundled demo passed acceptance checks.":""),rollback:field(f,"Rollback and verification plan","rollback","textarea",t.mode==="demo"?"No deployment. Retain the prior approved source and verify totals.":"")}),v=>step("release",{notes:v.notes.value,rollback_plan:v.rollback.value}));
 }
 if(t.state==="release_ready"&&role==="approver"){
  const note=e("textarea");note.placeholder="Independent review note";note.setAttribute("aria-label","Review note");actions.append(note);
  for(const yes of [true,false])btn(actions,yes?"Approve manual release":"Reject release",()=>{if(!note.value.trim())throw Error("Review note required");return step("decision",{approve:yes,note:note.value});});
 }
 if(t.mode==="demo"&&t.development)btn(actions,"Download tested demo source",async()=>{
  const res=await fetch("/api/v1/team/tickets/"+t.id+"/demo-source",{headers:{Authorization:"Bearer "+token}});if(!res.ok)throw Error("Source unavailable");
  const url=URL.createObjectURL(await res.blob());const a=e("a");a.href=url;a.download="order_quote.py";a.click();URL.revokeObjectURL(url);
 });
}
async function refresh(){
 tickets=await api("tickets");const list=$("tickets");list.replaceChildren();
 if(!tickets.length)list.append(e("p","No work items yet."));
 if(active)active=tickets.find(t=>t.id===active.id)||null;
 for(const t of tickets){const b=e("button",t.title,"ticket"+(active?.id===t.id?" active":""));b.append(e("small",t.state.replaceAll("_"," ")+" · "+t.mode));b.onclick=async()=>{active=t;try{await refresh();}catch(err){status(err.message,true);}};list.append(b);}
 if(active){draw(active);const events=await api("tickets/"+active.id+"/events");const a=$("activity");a.replaceChildren();for(const event of events)info(a,event.stage.replaceAll("_"," "),new Date(event.at).toLocaleString()+" · "+event.actor);}
}
$("login").onsubmit=async ev=>{ev.preventDefault();token=$("token").value;$("token").value="";try{role=(await api("me",undefined,"/api/v1/")).role;$("role").textContent=role;$("create").disabled=role!=="operator";await refresh();status("Connected.");}catch(err){token="";role="";$("role").textContent="Disconnected";$("create").disabled=true;status(err.message,true);}};
$("logout").onclick=()=>location.reload();
$("refresh").onclick=async()=>{try{await refresh();}catch(err){status(err.message,true);}};
$("mode").onchange=()=>$("project-fields").hidden=$("mode").value!=="project";
$("new-ticket").onsubmit=async ev=>{ev.preventDefault();$("create").disabled=true;try{const demo=$("mode").value==="demo";active=await api("tickets",{mode:$("mode").value,title:demo?"Bundled demo":$("title").value,requirement:demo?"Demonstrate the delivery pipeline":$("requirement").value,acceptance:demo?["Run acceptance tests"]:$("acceptance").value.split("\n").filter(x=>x.trim()),ai_advice:$("ai").checked,require_ci:!demo&&$("require-ci").checked});await refresh();status("Work item created.");}catch(err){status(err.message,true);}finally{$("create").disabled=role!=="operator";}};

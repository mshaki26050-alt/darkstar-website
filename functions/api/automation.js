const REPO="mshaki26050-alt/darkstar-website";
const headersFor=env=>({"Authorization":"Bearer "+env.GITHUB_TOKEN,"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28","User-Agent":"DARKSTAR-Automation-Dashboard"});
const json=(data,status=200)=>Response.json(data,{status,headers:{"Cache-Control":"no-store"}});
function authorized(request,env){const h=request.headers.get("Authorization")||"";const supplied=h.startsWith("Bearer ")?h.slice(7):"";return Boolean(env.DARKSTAR_AUTOMATION_KEY&&supplied&&supplied===env.DARKSTAR_AUTOMATION_KEY);}
export async function onRequest({request,env}){
 if(!["GET","POST"].includes(request.method))return json({error:"Method not allowed."},405);
 if(!authorized(request,env))return json({error:"Dashboard access key is missing or incorrect."},401);
 if(!env.GITHUB_TOKEN)return json({error:"GitHub token is not configured in Cloudflare Pages secrets."},503);
 const headers=headersFor(env),base="https://api.github.com/repos/"+REPO;
 try{
  if(request.method==="POST"){
   let body;try{body=await request.json();}catch{return json({error:"Invalid request body."},400);}
   if(body?.action!=="dispatch"||!Number.isInteger(body.workflow_id))return json({error:"Unsupported workflow action."},400);
   const workflowResponse=await fetch(base+"/actions/workflows/"+body.workflow_id,{headers});
   if(!workflowResponse.ok)return json({error:"Workflow not found or token cannot read workflow metadata."},502);
   const workflow=await workflowResponse.json();
   if(workflow.state!=="active")return json({error:"This workflow is disabled in GitHub Actions."},409);
   const r=await fetch(base+"/actions/workflows/"+body.workflow_id+"/dispatches",{method:"POST",headers:{...headers,"Content-Type":"application/json"},body:JSON.stringify({ref:"main"})});
   if(!r.ok){console.error("GitHub dispatch failed",r.status,(await r.text()).slice(0,400));return json({error:"GitHub rejected the run. Check token Actions write permission."},502);}
   return json({accepted:true,workflow:workflow.name,ref:"main"},202);
  }
  const [wr,rr]=await Promise.all([
   fetch(base+"/actions/workflows?per_page=100",{headers}),
   fetch(base+"/actions/runs?per_page=100",{headers})
  ]);
  if(!wr.ok||!rr.ok){console.error("GitHub workflow listing failed",wr.status,rr.status);return json({error:"Could not read GitHub Actions. Check token Actions read permission."},502);}
  const w=await wr.json(),r=await rr.json(),runs=r.workflow_runs||[];
  const workflows=(w.workflows||[]).map(item=>({id:item.id,name:item.name,path:item.path,state:item.state,runs:runs.filter(run=>run.workflow_id===item.id).slice(0,3).map(run=>({status:run.status,conclusion:run.conclusion,html_url:run.html_url,created_at:run.created_at}))}));
  return json({workflows});
 }catch(e){console.error("Automation API error",e?.message||"unknown");return json({error:"Automation service is temporarily unavailable."},503);}
}
const REPO="mshaki26050-alt/darkstar-website";
const WORKFLOW="news-engine.yml";
const headersFor=env=>({"Authorization":"Bearer "+env.GITHUB_TOKEN,"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28","User-Agent":"DARKSTAR-Automation-Dashboard"});
const json=(data,status=200)=>Response.json(data,{status,headers:{"Cache-Control":"no-store"}});
function authorized(request,env){const h=request.headers.get("Authorization")||"";const supplied=h.startsWith("Bearer ")?h.slice(7):"";return Boolean(env.DARKSTAR_AUTOMATION_KEY&&supplied&&supplied===env.DARKSTAR_AUTOMATION_KEY);}
export async function onRequest({request,env}){
 if(!["GET","POST"].includes(request.method))return json({error:"Method not allowed."},405);
 if(!authorized(request,env))return json({error:"Dashboard access key is missing or incorrect."},401);
 if(!env.GITHUB_TOKEN)return json({error:"GitHub token is not configured in Cloudflare Pages secrets."},503);
 const headers=headersFor(env);
 try{
  if(request.method==="POST"){
   let body;try{body=await request.json();}catch{return json({error:"Invalid request body."},400);}
   if(body?.action!=="run_news_engine")return json({error:"Unsupported workflow action."},400);
   const r=await fetch("https://api.github.com/repos/"+REPO+"/actions/workflows/"+WORKFLOW+"/dispatches",{method:"POST",headers:{...headers,"Content-Type":"application/json"},body:JSON.stringify({ref:"main"})});
   if(!r.ok){console.error("GitHub dispatch failed",r.status,(await r.text()).slice(0,400));return json({error:"GitHub rejected the run. Check token access and Actions write permission."},502);}
   return json({accepted:true,workflow:WORKFLOW,ref:"main"},202);
  }
  const [wr,rr]=await Promise.all([
   fetch("https://api.github.com/repos/"+REPO+"/actions/workflows/"+WORKFLOW,{headers}),
   fetch("https://api.github.com/repos/"+REPO+"/actions/workflows/"+WORKFLOW+"/runs?per_page=5",{headers})
  ]);
  if(!wr.ok||!rr.ok){console.error("GitHub status read failed",wr.status,rr.status);return json({error:"Could not read GitHub Actions. Check token Actions read permission."},502);}
  const w=await wr.json(),d=await rr.json();
  return json({workflow:{state:w.state,name:w.name},runs:(d.workflow_runs||[]).map(x=>({id:x.id,display_title:x.display_title||x.name,status:x.status,conclusion:x.conclusion,html_url:x.html_url,created_at:x.created_at}))});
 }catch(e){console.error("Automation API error",e?.message||"unknown");return json({error:"Automation service is temporarily unavailable."},503);}
}
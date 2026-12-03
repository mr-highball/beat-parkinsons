// Maintainer-owned Node22+ browser gate. No npm packages or desktop profiles.
import {spawn} from 'node:child_process';
import {createHash,randomUUID} from 'node:crypto';
import {createServer} from 'node:http';
import {access,mkdir,readFile,writeFile,stat,realpath,readdir} from 'node:fs/promises';
import {constants} from 'node:fs';
import path from 'node:path';
import {pathToFileURL,fileURLToPath} from 'node:url';
import {parseArgs} from 'node:util';

export const SOURCE_HASH='7658fb3288d0d83c19cb50d45dd27ebf11fe113e';
export const TRUSTED_MASTER='cfd091baea45e595f08a715b40ddd5591bdb0aac';
export const ORIGINAL_PR_HEAD='7bd581cf8f11d377f91b4a327bb9bc076f82c6f3';
export const ASSETS=['app.js','rtl.js','index.html','oracle.css','recipes.json'];
export const RECIPES=[
 {id:'cantaloupe-breakfast-chia-parfait',name:'cantaloupe',key:'almond milk',amount:1.25,quantity:'5/8',unit:'cup',words:'almond milk'},
 {id:'arugula-smoothie-orange-cantaloupe-turmeric-glow',name:'arugula',key:'black pepper',amount:0.0625,quantity:'1/32',unit:'tsp',words:'tiny pinch of freshly cracked black pepper'},
];
class Blocked extends Error {}
const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms));
const digest=data=>createHash('sha256').update(data).digest('hex');
const fullSha=value=>typeof value==='string'&&/^[a-f0-9]{40}$/i.test(value);
function assert(ok,message){if(!ok)throw new Error(message);}
export function within(child,root){
 const rel=path.relative(path.resolve(root),path.resolve(child));
 return rel===''||(!rel.startsWith('..'+path.sep)&&rel!=='..'&&!path.isAbsolute(rel));
}
export function optionsFrom(argv){
 const definitions=Object.fromEntries(['bundle','output','browser','pdfinfo','pdftoppm','pdftotext','manifest','scratch'].map(name=>[name,{type:'string'}]));
 definitions.help={type:'boolean'};
 const {values}=parseArgs({args:argv,options:definitions,strict:true,allowPositionals:false});
 if(values.help)return values;
 for(const name of ['bundle','output','browser','pdfinfo','pdftoppm','manifest'])
  assert(values[name]&&path.isAbsolute(values[name]),'--'+name+' must be an absolute path');
 values.pdftotext||=path.join(path.dirname(values.pdfinfo),'pdftotext'+(process.platform==='win32'?'.exe':''));
 assert(path.isAbsolute(values.pdftotext),'--pdftotext must be absolute');
 if(values.scratch)assert(path.isAbsolute(values.scratch),'--scratch must be absolute');
 return values;
}
export function validateManifest(m){
 assert(m?.freshlyCompiled===true,'Fresh trusted compilation manifest required');
 assert(m.sourceHash===SOURCE_HASH,'Manifest must certify owner correction7658');
 assert(m.trustedMaster===TRUSTED_MASTER&&m.originalPrHead===ORIGINAL_PR_HEAD,'Unexpected revision provenance');
 assert(typeof m.certification==='string'&&/OWNER CORRECTION/i.test(m.certification),'Owner-correction label required');
 assert(fullSha(m.candidateCommit)&&fullSha(m.fixtureHeadSHA),'Candidate and fixture full SHAs required');
 if(m.workflowCommit)assert(fullSha(m.workflowCommit),'Invalid workflowCommit');
 for(const name of ASSETS){
  const value=m.assets?.[name];
  assert(value&&Number.isSafeInteger(value.bytes)&&value.bytes>0&&/^[a-f0-9]{64}$/i.test(value.sha256),'Invalid asset record:'+name);
 }
 return m;
}
export function textHasAmount(text,recipe){
 const normalized=String(text).normalize('NFKC').replace(/\u2044/g,'/').replace(/\r\n?/g,'\n');
 const escape=value=>value.replace(/[.*+?^$()|[\]{}\\]/g,'\\$&');
 const quantity=recipe.quantity.split('/').map(escape).join('[ \\t]*/[ \\t]*');
 const words=recipe.words.split(/\s+/).map(escape).join('\\s+');
 const prefix='(?:^|\\n)[ \\t]*(?:[-\\u2022\\u2610\\u2611\\u25a1][ \\t]+)?';
 return new RegExp(prefix+quantity+'\\s+'+escape(recipe.unit)+'s?\\s+'+words,'i').test(normalized);
}
export function pdfHasToolbar(text){
 return /\b(?:Print\s+recipe|Copy\s+ingredients|Copy\s+link|Cook\s+mode|Large\s+text)\b|\bCopied!/i.test(text);
}
function printToolbarState(){
 const controls=[...document.querySelectorAll('button,[role="button"]')]
  .filter(e=>/^(Print recipe|Copy ingredients|Copied!|Copy link|Cook mode(?:: On)?|Large text)$/.test(e.textContent.trim()));
 const visible=controls.filter(e=>e.getClientRects().length>0&&getComputedStyle(e).visibility!=='hidden');
 return {found:controls.length,visible:visible.map(e=>e.textContent.trim()),pass:controls.length===5&&visible.length===0};
}
export function browserClosedFromEvidence(state){
 return state.spawned===false||(state.spawned===true&&state.debuggerConnected===true&&
  state.closeSent===true&&state.unreachableAfterClose===true);
}
export function validateRoots({runner,bundle,output,scratch}){
 assert(within(output,runner)&&output!==runner,'Output must be under RUNNER_TEMP');
 assert(within(scratch,runner)&&scratch!==runner,'Scratch must be under RUNNER_TEMP');
 for(const [a,b] of [[bundle,output],[bundle,scratch],[output,scratch]])
  assert(!within(a,b)&&!within(b,a),'Bundle, public output and private scratch must be disjoint');
}
export async function prospectivePhysical(candidate,resolve=realpath){
 let current=path.resolve(candidate);const suffix=[];
 for(;;){
  try{return path.join(await resolve(current),...suffix.reverse());}
  catch(error){
   if(error.code!=='ENOENT')throw error;
   const parent=path.dirname(current);if(parent===current)throw error;
   suffix.push(path.basename(current));current=parent;
  }
 }
}
export function publicReceipt(report,roots){
 const pairs=[];
 for(const [token,root] of Object.entries(roots)){
  if(!root)continue;
  for(const value of new Set([root,root.replace(/\\/g,'/'),pathToFileURL(root).href]))
   pairs.push([value,'<'+token+'>']);
 }
 pairs.sort((a,b)=>b[0].length-a[0].length);
 function clean(value){
  if(typeof value==='string'){for(const [from,to] of pairs)value=value.replaceAll(from,to);return value;}
  if(Array.isArray(value))return value.map(clean);
  if(value&&typeof value==='object')return Object.fromEntries(Object.entries(value).map(([k,v])=>[k,clean(v)]));
  return value;
 }
 const copy=clean({...report,commands:report.commands.map(item=>({...item,executable:path.basename(item.executable)}))});
 copy.privateDiagnostics='Detailed paths and browser stderr stay in private scratch, outside uploaded artifacts';
 return copy;
}
export function parsePdfInfo(text){
 const pages=/^Pages:\s+(\d+)\s*$/m.exec(text);
 const size=/^Page size:\s+([\d.]+)\s+x\s+([\d.]+)\s+pts\b/m.exec(text);
 assert(pages&&size,'pdfinfo omitted pages/dimensions');
 const value={pages:Number(pages[1]),widthPoints:Number(size[1]),heightPoints:Number(size[2])};
 assert(value.pages===1,'PDF must have exactly one page');
 assert(Math.abs(value.widthPoints-595.28)<=3&&Math.abs(value.heightPoints-841.89)<=3,'PDF must be A4 within3pt');
 return value;
}
export function pngDimensions(bytes){
 assert(bytes.length>=24&&bytes.subarray(0,8).equals(Buffer.from([137,80,78,71,13,10,26,10])),'PNG required');
 return {width:bytes.readUInt32BE(16),height:bytes.readUInt32BE(20)};
}
export function validateRecipeModel(model,count=6470,cores=129){
 assert(Array.isArray(model?.recipes),'Production recipe model required');
 const ids=new Set(model.recipes.map(r=>r.id)),ingredients=new Set(model.recipes.map(r=>r.core_ingredient));
 assert(model.recipes.length===count&&ids.size===count&&ingredients.size===cores,'Incomplete/duplicate recipe catalog');
 for(const item of RECIPES){
  const recipe=model.recipes.find(r=>r.id===item.id);
  assert(recipe?.ingredient_details?.find(d=>d.key===item.key)?.amount===item.amount,'Real recipe input differs:'+item.id);
 }
 return {recipes:ids.size,coreIngredients:ingredients.size};
}
async function safeFile(root,relative){
 assert(typeof relative==='string'&&!relative.includes('\\')&&!relative.includes(':')&&!relative.split('/').includes('..')&&!path.isAbsolute(relative),'Unsafe relative asset');
 const lexical=path.resolve(root,relative);assert(within(lexical,root),'Asset escapes bundle');
 const physical=await realpath(lexical);assert(within(physical,root),'Asset link escapes bundle');
 const info=await stat(physical);assert(info.isFile()&&info.size>0,'Missing/empty regular asset:'+relative);return physical;
}
export async function verifyAssets(bundle,manifest){
 const assets={};
 for(const name of ASSETS){
  const bytes=await readFile(await safeFile(bundle,name));assets[name]={bytes:bytes.length,sha256:digest(bytes)};
  assert(assets[name].bytes===manifest.assets[name].bytes&&assets[name].sha256.toLowerCase()===manifest.assets[name].sha256.toLowerCase(),'Asset differs from fresh manifest:'+name);
 }
 return assets;
}
async function verifyImages(bundle,model){
 let next=0;
 await Promise.all(Array.from({length:16},async()=>{
  while(next<model.recipes.length){const recipe=model.recipes[next++];assert(recipe.image,'Recipe image missing');await safeFile(bundle,'recipes/images/'+recipe.image);}
 }));
 return model.recipes.length;
}
function childEnvironment(runtime){
 const env={};
 for(const name of ['PATH','Path','SystemRoot','SYSTEMROOT','WINDIR','COMSPEC','PATHEXT','ProgramFiles','ProgramFiles(x86)','ProgramW6432','LD_LIBRARY_PATH'])
  if(process.env[name])env[name]=process.env[name];
 return Object.assign(env,{TEMP:path.join(runtime,'tmp'),TMP:path.join(runtime,'tmp'),TMPDIR:path.join(runtime,'tmp'),
  SQLITE_TMPDIR:path.join(runtime,'tmp'),HOME:path.join(runtime,'home'),USERPROFILE:path.join(runtime,'home'),
  XDG_CACHE_HOME:path.join(runtime,'cache'),XDG_CONFIG_HOME:path.join(runtime,'config'),NODE_COMPILE_CACHE:path.join(runtime,'node-cache'),
  NO_PROXY:'127.0.0.1,localhost',LC_ALL:'C',LANG:'C',CI:'true'});
}
async function command(executable,args,env,report,timeout=30000){
 const row={executable,args,timeoutMs:timeout};report.commands.push(row);
 return new Promise((resolve,reject)=>{
  const child=spawn(executable,args,{env,windowsHide:true,shell:false,stdio:['ignore','pipe','pipe']});
  let stdout='',stderr='',failure,done=false,forceTimer,stopTimer;
  const finish=(error,result)=>{
   if(done)return;done=true;clearTimeout(timer);clearTimeout(forceTimer);clearTimeout(stopTimer);
   error?reject(error):resolve(result);
  };
  const abort=reason=>{
   if(done||failure)return;failure=new Error(reason);row.aborted=reason;child.kill('SIGTERM');
   forceTimer=setTimeout(()=>{if(child.exitCode===null)child.kill('SIGKILL');},1000);
   stopTimer=setTimeout(()=>{
    row.terminationUnconfirmed=child.exitCode===null;
    child.stdout.destroy();child.stderr.destroy();child.unref();
    finish(failure);
   },3000);
  };
  const timer=setTimeout(()=>abort(path.basename(executable)+' exceeded deadline'),timeout);
  child.stdout.on('data',b=>{if(failure)return;stdout+=b.toString();if(stdout.length>8*1024*1024)abort('Tool stdout limit exceeded');});
  child.stderr.on('data',b=>{if(failure)return;stderr+=b.toString();if(stderr.length>1024*1024)abort('Tool stderr limit exceeded');});
  child.once('error',error=>finish(error));
  child.once('close',(code,signal)=>{
   row.exitCode=code;row.signal=signal;
   if(failure)finish(failure);
   else if(code!==0)finish(new Error(path.basename(executable)+' failed:'+JSON.stringify({code,signal,stderr})));
   else finish(null,{stdout,stderr});
  });
 });
}
class CDP{
 constructor(url){
  this.ws=new WebSocket(url);this.next=0;this.pending=new Map();this.handlers=new Map();this.closed=false;
  this.ready=new Promise((resolve,reject)=>{
   const timer=setTimeout(()=>reject(new Error('Debugger open timed out')),10000);
   this.ws.addEventListener('open',()=>{clearTimeout(timer);resolve();},{once:true});
   this.ws.addEventListener('error',()=>{clearTimeout(timer);reject(new Error('Debugger connection failed'));},{once:true});
  });
  this.ws.addEventListener('message',event=>{
   const m=JSON.parse(event.data);
   if(m.id){const p=this.pending.get(m.id);if(!p)return;clearTimeout(p.timer);this.pending.delete(m.id);m.error?p.reject(new Error(JSON.stringify(m.error))):p.resolve(m.result);}
   else for(const handler of this.handlers.get(m.method)||[])handler(m.params);
  });
  this.ws.addEventListener('close',()=>this.finish());
 }
 finish(){this.closed=true;for(const p of this.pending.values()){clearTimeout(p.timer);p.reject(new Error('Debugger closed'));}this.pending.clear();}
 close(){this.finish();this.ws.close();}
 on(name,fn){this.handlers.set(name,[...(this.handlers.get(name)||[]),fn]);}
 async send(method,params={},onSent){
  await this.ready;assert(!this.closed,'Debugger closed');const id=++this.next;
  const result=new Promise((resolve,reject)=>{const timer=setTimeout(()=>{this.pending.delete(id);reject(new Error(method+' timed out'));},15000);this.pending.set(id,{resolve,reject,timer});});
  this.ws.send(JSON.stringify({id,method,params}));if(onSent)onSent();return result;
 }
}
function instrumentation(){
 window.__pr11Copy=[];window.__pr11PrintCalls=0;
 const originalPrint=window.print.bind(window);
 window.print=function(...args){window.__pr11PrintCalls++;return originalPrint(...args);};
 if(navigator.clipboard?.writeText){
  const original=navigator.clipboard.writeText.bind(navigator.clipboard);
  navigator.clipboard.writeText=function(text){
   const record={method:'clipboard.writeText',text,status:'pending'};window.__pr11Copy.push(record);
   return original(text).then(value=>{record.status='resolved';return value;},error=>{record.status='rejected';record.error=String(error);throw error;});
  };
 }
 const original=document.execCommand.bind(document);
 document.execCommand=function(name,...args){
  if(name!=='copy')return original(name,...args);
  const area=[...document.querySelectorAll('textarea')].find(e=>e===document.activeElement);
  const record={method:'execCommand(copy)',text:area?area.value:String(getSelection()),status:'pending'};window.__pr11Copy.push(record);
  const ok=original(name,...args);record.status=ok?'resolved':'false';return ok;
 };
}
function snapshot(){
 const rows=[...document.querySelectorAll('button[aria-label^="Check off "],button[aria-label^="Uncheck "]')];
 return {title:document.title,text:document.body.innerText,width:innerWidth,clientWidth:document.documentElement.clientWidth,scrollWidth:document.documentElement.scrollWidth,
  ingredients:rows.map(e=>{const r=e.getBoundingClientRect();return{text:e.innerText,left:r.left,right:r.right,width:r.width,height:r.height};}),
  photos:[...document.images].map(i=>({src:i.getAttribute('src'),complete:i.complete,naturalWidth:i.naturalWidth,naturalHeight:i.naturalHeight})),
  copy:window.__pr11Copy||[],printCalls:window.__pr11PrintCalls||0};
}
async function evaluate(client,fn,...args){
 const expression='('+fn.toString()+')('+args.map(a=>JSON.stringify(a)).join(',')+')';
 const result=await client.send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});
 if(result.exceptionDetails)throw new Error(result.exceptionDetails.exception?.description||result.exceptionDetails.text);
 return result.result.value;
}
async function waitFor(test,label,timeout=20000){
 const end=Date.now()+timeout;while(Date.now()<end){if(await test())return;await pause(150);}throw new Error('Timed out:'+label);
}
async function click(client,label){
 const box=await evaluate(client,function(text){
  const items=[...document.querySelectorAll('button,[role="button"]')].filter(e=>e.textContent.trim()===text);
  if(items.length!==1)throw new Error('Expected unique observed button '+text+'; got '+items.length);
  items[0].scrollIntoView({block:'center'});const r=items[0].getBoundingClientRect();return{x:r.left+r.width/2,y:r.top+r.height/2,width:r.width,height:r.height};
 },label);
 assert(box.width>0&&box.height>0,'Observed control hidden:'+label);
 await client.send('Input.dispatchMouseEvent',{type:'mousePressed',button:'left',clickCount:1,x:box.x,y:box.y});
 await client.send('Input.dispatchMouseEvent',{type:'mouseReleased',button:'left',clickCount:1,x:box.x,y:box.y});
}
async function screenshot(client,filename){
 const metrics=await client.send('Page.getLayoutMetrics'),size=metrics.cssContentSize||metrics.contentSize;
 const result=await client.send('Page.captureScreenshot',{format:'png',captureBeyondViewport:true,clip:{x:0,y:0,width:size.width,height:size.height,scale:1}});
 const bytes=Buffer.from(result.data,'base64');await writeFile(filename,bytes);return{...pngDimensions(bytes),sha256:digest(bytes)};
}
async function photoReady(client,imagePath){
 await evaluate(client,async function(){if(document.fonts)await document.fonts.ready;});
 await waitFor(()=>evaluate(client,function(expectedPath){
  const expected=new URL(expectedPath,location.href).href;
  const image=[...document.images].find(item=>item.src===expected);
  return !!image&&image.complete&&image.naturalWidth>0&&
   [...document.images].every(item=>item.complete&&item.naturalWidth>0);
 },imagePath),'expected production photo after layout/rerender');
}
async function makeServer(bundle){
 const sockets=new Set(),mime={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.json':'application/json; charset=utf-8','.jpg':'image/jpeg','.jpeg':'image/jpeg','.png':'image/png','.webp':'image/webp','.svg':'image/svg+xml'};
 const server=createServer(async(req,res)=>{
  try{
   const url=new URL(req.url,'http://127.0.0.1');
   if(url.pathname==='/api/oracle'){res.writeHead(404).end('Standalone recipe fixture has no Oracle API');return;}
   if(req.method!=='GET'&&req.method!=='HEAD'){res.writeHead(405).end();return;}
   const pathname=decodeURIComponent(url.pathname),relative=pathname==='/'?'index.html':pathname.replace(/^\/+/,'');
   const file=await safeFile(bundle,relative),bytes=await readFile(file);
   res.writeHead(200,{'Content-Type':mime[path.extname(file)]||'application/octet-stream','Content-Length':bytes.length,'Cache-Control':'no-store'});res.end(req.method==='HEAD'?undefined:bytes);
  }catch{res.writeHead(404).end('Not found');}
 });
 server.on('connection',socket=>{sockets.add(socket);socket.on('close',()=>sockets.delete(socket));});
 await new Promise((resolve,reject)=>{server.once('error',reject);server.listen(0,'127.0.0.1',resolve);});
 return{server,sockets,origin:'http://127.0.0.1:'+server.address().port};
}
export async function run(options){
 assert(Number(process.versions.node.split('.')[0])>=22&&typeof fetch==='function'&&typeof WebSocket==='function','Node22+ fetch/WebSocket required');
 const runnerTemp=process.env.RUNNER_TEMP;assert(runnerTemp&&path.isAbsolute(runnerTemp),'RUNNER_TEMP required');
 const runnerPhysical=await realpath(runnerTemp),bundlePhysical=await realpath(options.bundle);
 const output=await prospectivePhysical(options.output);
 const scratch=await prospectivePhysical(options.scratch||path.join(runnerPhysical,'pr11-browser-scratch-'+randomUUID()));
 validateRoots({runner:runnerPhysical,bundle:bundlePhysical,output,scratch});
 await mkdir(output,{recursive:true});await mkdir(scratch,{recursive:true});
 const outputPhysical=await realpath(output),scratchPhysical=await realpath(scratch);
 assert(outputPhysical===output&&scratchPhysical===scratch,'Output/scratch path changed during creation');
 validateRoots({runner:runnerPhysical,bundle:bundlePhysical,output:outputPhysical,scratch:scratchPhysical});
 assert((await readdir(output)).length===0,'Output must be fresh/empty');
 const runtime=path.join(scratchPhysical,'run-'+randomUUID()),profile=path.join(runtime,'empty-profile');
 for(const name of ['tmp','home','cache','config','node-cache','empty-profile','crashes'])await mkdir(path.join(runtime,name),{recursive:true});
 const env=childEnvironment(runtime);
 const report={status:'blocked',startedAt:new Date().toISOString(),output,runtime,profile,commands:[],certification:'OWNER CORRECTION7658 only; not original PR head',
  recipes:[],exceptions:[],consoleErrors:[],failedResponses:[],blockedRequests:[],protocolErrors:[],
  limitations:['Standalone /api/oracle404 recorded; full Oracle API/search not certified.','Clipboard forwards actual writes and checks acceptance, without reading/pasting existing OS clipboard.','Rasters retained for human review; no automatic pixel-based visual approval.'],
  cleanup:{browserClosed:false,serverClosed:false,closeRequested:false,debuggerConnected:false}};
 const publicRoots={scratch:runtime,output,bundle:bundlePhysical,manifest:path.resolve(options.manifest),
  runnerTemp:runnerPhysical,harness:path.dirname(fileURLToPath(import.meta.url)),
  browserBin:path.dirname(options.browser),popplerBin:path.dirname(options.pdfinfo)};
 const checkpoint=async()=>{
  await writeFile(path.join(runtime,'private-result.json'),JSON.stringify(report,null,2)+'\n');
  const visible=publicReceipt(report,publicRoots);
  await writeFile(path.join(output,'result.json'),JSON.stringify(visible,null,2)+'\n');return visible;
 };
 let browser,page,browserProcess,service,endpoint,browserStderr='',closing=false,debuggerConnected=false;
 try{
  const raw=await readFile(options.manifest),manifest=validateManifest(JSON.parse(raw.toString('utf8').replace(/^\uFEFF/,'')));
  report.provenance={manifest:path.resolve(options.manifest),manifestSha256:digest(raw),candidateCommit:manifest.candidateCommit,fixtureHeadSHA:manifest.fixtureHeadSHA,workflowCommit:manifest.workflowCommit||null,trustedMaster:manifest.trustedMaster,originalPrHead:manifest.originalPrHead,sourceHash:manifest.sourceHash,freshlyCompiled:true,harnessSha256:digest(await readFile(fileURLToPath(import.meta.url)))};
  for(const name of ['browser','pdfinfo','pdftoppm','pdftotext']){
   try{await access(options[name],constants.R_OK|(process.platform==='win32'?0:constants.X_OK));}catch{throw new Blocked('Required preinstalled executable unavailable:--'+name);}
  }
  const bundle=await realpath(options.bundle);assert(bundle===bundlePhysical,'Bundle path changed');report.bundle=bundle;report.assetsBefore=await verifyAssets(bundle,manifest);
  const model=JSON.parse((await readFile(path.join(bundle,'recipes.json'))).toString('utf8'));
  report.catalog=validateRecipeModel(model);report.catalog.images=await verifyImages(bundle,model);report.tools={node:process.version};
  for(const name of ['pdfinfo','pdftoppm','pdftotext']){const version=await command(options[name],['-v'],env,report);report.tools[name]=(version.stdout+version.stderr).trim();}
  service=await makeServer(bundle);report.origin=service.origin;
  const args=['--headless=new','--disable-gpu','--no-first-run','--no-default-browser-check','--disable-background-networking','--disable-component-update','--disable-sync','--disable-extensions','--lang=en-US',
   '--remote-debugging-address=127.0.0.1','--remote-debugging-port=0','--user-data-dir='+profile,'--disk-cache-dir='+path.join(runtime,'cache'),'--crash-dumps-dir='+path.join(runtime,'crashes'),'about:blank'];
  report.commands.push({executable:options.browser,args});
  browserProcess=spawn(options.browser,args,{env,windowsHide:true,shell:false,stdio:['ignore','ignore','pipe']});report.launcherPid=browserProcess.pid;
  let launchError;browserProcess.once('error',e=>{launchError=e;});browserProcess.stderr.on('data',b=>{if(browserStderr.length<1024*1024)browserStderr+=b.toString();});
  let debuggerPath;
  await waitFor(async()=>{
   if(launchError)throw new Blocked('Browser launch failed:'+launchError.message);
   try{const lines=(await readFile(path.join(profile,'DevToolsActivePort'),'utf8')).trim().split(/\r?\n/);if(!/^\d+$/.test(lines[0])||!lines[1]?.startsWith('/devtools/browser/'))return false;endpoint='http://127.0.0.1:'+lines[0];debuggerPath=lines[1];return true;}catch{return false;}
  },'new task-profile debugger',30000);
  const version=await(await fetch(endpoint+'/json/version',{signal:AbortSignal.timeout(5000)})).json(),expected=endpoint.replace('http:','ws:')+debuggerPath;
  assert(version.webSocketDebuggerUrl===expected,'Debugger mismatch for new profile');
  browser=new CDP(expected);report.tools.browser=await browser.send('Browser.getVersion');debuggerConnected=true;await checkpoint();
  await browser.send('Browser.grantPermissions',{origin:service.origin,permissions:['clipboardReadWrite','clipboardSanitizedWrite']});
  for(const recipe of RECIPES){
   const target=await browser.send('Target.createTarget',{url:'about:blank'}),list=await(await fetch(endpoint+'/json/list',{signal:AbortSignal.timeout(5000)})).json(),own=list.find(item=>item.id===target.targetId);
   assert(own?.webSocketDebuggerUrl?.startsWith(endpoint.replace('http:','ws:')+'/'),'Own page target missing');
   const client=new CDP(own.webSocketDebuggerUrl);page=client;
   await client.send('Page.enable');await client.send('Runtime.enable');await client.send('Network.enable');await client.send('Page.bringToFront');
   client.on('Runtime.exceptionThrown',e=>report.exceptions.push(e.exceptionDetails.exception?.description||e.exceptionDetails.text));
   client.on('Runtime.consoleAPICalled',e=>{if(e.type==='error')report.consoleErrors.push(e.args.map(a=>a.value||a.description||a.type));});
   client.on('Network.responseReceived',e=>{if(e.response.status>=400)report.failedResponses.push({url:e.response.url,status:e.response.status});});
   client.on('Fetch.requestPaused',e=>{
    const local=new URL(e.request.url).origin===service.origin,action=local?'Fetch.continueRequest':'Fetch.failRequest';
    if(!local)report.blockedRequests.push(e.request.url);
    client.send(action,{requestId:e.requestId,...(!local?{errorReason:'BlockedByClient'}:{})}).catch(error=>{if(!closing&&!client.closed)report.protocolErrors.push(String(error));});
   });
   await client.send('Fetch.enable',{patterns:[{urlPattern:'*'}]});await client.send('Page.addScriptToEvaluateOnNewDocument',{source:'('+instrumentation.toString()+')()'});
   await client.send('Emulation.setDeviceMetricsOverride',{width:1280,height:900,deviceScaleFactor:1,mobile:false});
   await client.send('Page.navigate',{url:service.origin+'/?recipe='+encodeURIComponent(recipe.id)});
   await waitFor(()=>evaluate(client,function(){return[...document.querySelectorAll('button,[role="button"]')].some(e=>e.textContent.trim()==='\u00bd\u00d7');}),recipe.id+' controls');
   const expectedImage='recipes/images/'+model.recipes.find(item=>item.id===recipe.id).image;
   await photoReady(client,expectedImage);
   const result={id:recipe.id,name:recipe.name,before:await evaluate(client,snapshot)};
   await click(client,'\u00bd\u00d7');
   await waitFor(async()=>(await evaluate(client,snapshot)).ingredients.some(row=>textHasAmount(row.text,recipe)),'scaled ingredient row');
   await photoReady(client,expectedImage);result.half=await evaluate(client,snapshot);
   result.displayPass=result.half.ingredients.some(row=>textHasAmount(row.text,recipe));
   result.desktopScreenshot=await screenshot(client,path.join(output,recipe.name+'-desktop-half.png'));
   const clipboardSentinel='PR11 clipboard sentinel '+recipe.id;
   const clipboardBefore=await evaluate(client,async function(text){await navigator.clipboard.writeText(text);return await navigator.clipboard.readText();},clipboardSentinel);
   assert(clipboardBefore===clipboardSentinel,'Could not initialize actual browser clipboard');
   await click(client,'Copy ingredients');await waitFor(async()=>(await evaluate(client,snapshot)).copy.some(item=>item.status==='resolved'&&textHasAmount(item.text,recipe)),'real clipboard acceptance');
   result.afterCopy=await evaluate(client,snapshot);
   result.clipboardReadback=await evaluate(client,async function(){return await navigator.clipboard.readText();});
   const completedCopy=result.afterCopy.copy.findLast(item=>item.status==='resolved'&&textHasAmount(item.text,recipe));
   const normalizedClipboard=text=>String(text).replace(/\r\n?/g,'\n');
   result.copyPayloadMatchesClipboard=!!completedCopy&&normalizedClipboard(result.clipboardReadback)===normalizedClipboard(completedCopy.text);
   result.copyPass=result.copyPayloadMatchesClipboard&&textHasAmount(result.clipboardReadback,recipe)&&result.clipboardReadback!==clipboardSentinel;
   assert(result.copyPass,'Actual browser clipboard readback does not contain the scaled quantity');
   await writeFile(path.join(output,recipe.name+'-clipboard.json'),JSON.stringify(result.afterCopy.copy,null,2)+'\n');
   await client.send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:false});await evaluate(client,function(){scrollTo(0,0);});await pause(200);
   await photoReady(client,expectedImage);result.narrow=await evaluate(client,snapshot);
   result.narrowPass=result.narrow.width===390&&result.narrow.scrollWidth<=result.narrow.clientWidth+1&&result.narrow.ingredients.length>0&&result.narrow.ingredients.every(r=>r.left>=-1&&r.right<=result.narrow.clientWidth+1&&r.height>0);
   result.narrowScreenshot=await screenshot(client,path.join(output,recipe.name+'-narrow-half.png'));
   await client.send('Emulation.setDeviceMetricsOverride',{width:1280,height:900,deviceScaleFactor:1,mobile:false});
   const printBefore=await evaluate(client,function(){return window.__pr11PrintCalls;});
   await click(client,'Print recipe');
   const printAfter=await evaluate(client,function(){return window.__pr11PrintCalls;});
   result.actualPrintButtonPass=printBefore===0&&printAfter===printBefore+1;
   assert(result.actualPrintButtonPass,'Real Print recipe button did not invoke the browser print entrypoint');
   await client.send('Emulation.setEmulatedMedia',{media:'print'});await pause(100);
   await photoReady(client,expectedImage);result.print=await evaluate(client,snapshot);
   result.printToolbar=await evaluate(client,printToolbarState);
   const pdf=await client.send('Page.printToPDF',{printBackground:true,preferCSSPageSize:true,displayHeaderFooter:false,paperWidth:8.27,paperHeight:11.69});
   const pdfPath=path.join(output,recipe.name+'-half.pdf'),pdfBytes=Buffer.from(pdf.data,'base64');await writeFile(pdfPath,pdfBytes);result.pdf={sha256:digest(pdfBytes),bytes:pdfBytes.length};
   const info=await command(options.pdfinfo,[pdfPath],env,report);await writeFile(path.join(output,recipe.name+'-pdfinfo.txt'),info.stdout+info.stderr);result.pdf.info=parsePdfInfo(info.stdout);
   const textPath=path.join(output,recipe.name+'-pdf-text.txt');
   await command(options.pdftotext,['-layout','-enc','UTF-8',pdfPath,textPath],env,report);
   const pdfText=await readFile(textPath,'utf8');
   result.pdf.textPass=textHasAmount(pdfText,recipe);
   result.pdf.toolbarHidden=!pdfHasToolbar(pdfText);
   const prefix=path.join(output,recipe.name+'-pdf');await command(options.pdftoppm,['-f','1','-singlefile','-scale-to','1400','-png',pdfPath,prefix],env,report);
   const png=await readFile(prefix+'.png');result.pdf.raster={...pngDimensions(png),sha256:digest(png)};
   assert(Math.abs(result.pdf.raster.width/result.pdf.raster.height-595.28/841.89)<0.015,'Unexpected PDF raster dimensions');
   result.printScreenshot=await screenshot(client,path.join(output,recipe.name+'-print-layout.png'));
   await client.send('Emulation.setEmulatedMedia',{media:'screen'});
   result.pass=result.displayPass&&result.copyPass&&result.narrowPass&&result.printToolbar.pass&&result.pdf.textPass&&result.pdf.toolbarHidden&&result.actualPrintButtonPass;
   report.recipes.push(result);
   await writeFile(path.join(output,recipe.name+'-observations.json'),JSON.stringify(result,null,2)+'\n');await checkpoint();
   await browser.send('Target.closeTarget',{targetId:target.targetId});client.close();page=undefined;
  }
  report.assetsAfter=await verifyAssets(bundle,manifest);
  const failures=report.failedResponses.filter(item=>{const url=new URL(item.url);return!(url.origin===service.origin&&url.pathname==='/api/oracle'&&item.status===404);});
  assert(report.recipes.length===2&&report.recipes.every(r=>r.pass),'Production recipe gate failed');
  assert(!report.exceptions.length&&!report.consoleErrors.length&&!report.protocolErrors.length,'Browser runtime errors recorded');
  assert(!report.blockedRequests.length&&!failures.length,'Unexpected network failure/request');report.status='pass';
 }catch(error){
  report.status=error instanceof Blocked?'blocked':'fail';report.error=String(error.stack||error);
  if(page){try{report.failureSnapshot=await evaluate(page,snapshot);await screenshot(page,path.join(output,'failure.png'));}catch{}}
 }finally{
  closing=true;
  if(browser&&debuggerConnected){
   try{await browser.send('Browser.close',{},()=>{report.cleanup.closeRequested=true;});}
   catch(error){report.cleanup.closeError=String(error);}
  }
  if(page)page.close();if(browser)browser.close();
  let unreachableAfterClose=false;
  if(endpoint&&debuggerConnected&&report.cleanup.closeRequested){
   for(let n=0;n<30;n++){
    try{await fetch(endpoint+'/json/version',{signal:AbortSignal.timeout(500)});}
    catch{unreachableAfterClose=true;break;}
    await pause(200);
   }
  }
  const evidence=()=>({spawned:Boolean(browserProcess?.pid),debuggerConnected,
   closeSent:report.cleanup.closeRequested,unreachableAfterClose});
  report.cleanup.debuggerConnected=debuggerConnected;
  report.cleanup.browserClosed=browserClosedFromEvidence(evidence());
  report.cleanup.browserCloseScope='Matching CDP close sent, then own debugger unreachable; no global process-scan claim';
  if(browserProcess?.pid&&!report.cleanup.browserClosed)
   report.cleanup.noDebuggerState='unknown/incomplete; launcher exit or access failure is not shutdown proof';
  if(!report.cleanup.browserClosed&&browserProcess&&browserProcess.exitCode===null){
   browserProcess.kill('SIGTERM');report.cleanup.ownedLauncherTerminationRequested=true;await pause(500);
   if(endpoint&&debuggerConnected&&report.cleanup.closeRequested){
    try{await fetch(endpoint+'/json/version',{signal:AbortSignal.timeout(500)});}
    catch{unreachableAfterClose=true;}
    report.cleanup.browserClosed=browserClosedFromEvidence(evidence());
   }
  }
  if(service){await new Promise(resolve=>{const timer=setTimeout(()=>{for(const socket of service.sockets)socket.destroy();},3000);service.server.close(()=>{clearTimeout(timer);report.cleanup.serverClosed=true;resolve();});service.server.closeIdleConnections();});}
  else report.cleanup.serverClosed=true;
  report.cleanup.toolTerminationUnconfirmed=report.commands.some(item=>item.terminationUnconfirmed);
  if(!report.cleanup.browserClosed||!report.cleanup.serverClosed||report.cleanup.toolTerminationUnconfirmed){report.status='fail';report.cleanup.incomplete=true;}
  report.finishedAt=new Date().toISOString();report.browserStderr={bytes:Buffer.byteLength(browserStderr),sha256:digest(browserStderr)};
  await writeFile(path.join(runtime,'browser.stderr.log'),browserStderr);await checkpoint();
 }
 return publicReceipt(report,publicRoots);
}
const invoked=process.argv[1]&&import.meta.url===pathToFileURL(path.resolve(process.argv[1])).href;
if(invoked){
 try{
  const options=optionsFrom(process.argv.slice(2));
  if(options.help)console.log('Node22+ production-browser.mjs --bundle ABS --output ABS --browser ABS --pdfinfo ABS --pdftoppm ABS --pdftotext ABS --manifest ABS --scratch ABS');
  else{const report=await run(options);console.log(JSON.stringify({status:report.status,provenance:report.provenance,recipes:report.recipes.map(r=>({id:r.id,pass:r.pass})),cleanup:report.cleanup,error:report.error},null,2));process.exitCode=report.status==='pass'?0:report.status==='blocked'?2:1;}
 }catch(error){
  let message=String(error.message||error);
  const roots=[path.dirname(fileURLToPath(import.meta.url)),process.env.RUNNER_TEMP,
   ...process.argv.slice(2).filter(value=>path.isAbsolute(value))].filter(Boolean);
  for(const root of roots)for(const value of new Set([root,root.replace(/\\/g,'/'),pathToFileURL(root).href]))
   message=message.replaceAll(value,'<configured-path>');
  console.error(JSON.stringify({status:'blocked',error:message}));process.exitCode=2;
 }
}

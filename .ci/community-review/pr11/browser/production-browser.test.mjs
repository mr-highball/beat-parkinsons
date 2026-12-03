import test from 'node:test';
import {runInNewContext} from 'node:vm';
import assert from 'node:assert/strict';
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {createHash,randomUUID} from 'node:crypto';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {ASSETS,RECIPES,SOURCE_HASH,TRUSTED_MASTER,ORIGINAL_PR_HEAD,
 optionsFrom,validateManifest,textHasAmount,pdfHasToolbar,parsePdfInfo,pngDimensions,
 validateRecipeModel,verifyAssets,within,validateRoots,prospectivePhysical,publicReceipt,browserClosedFromEvidence} from './production-browser.mjs';
const hash=bytes=>createHash('sha256').update(bytes).digest('hex');
function manifest(){
 return {certification:'OWNER CORRECTION; not original PR head',freshlyCompiled:true,
  trustedMaster:TRUSTED_MASTER,sourceHash:SOURCE_HASH,originalPrHead:ORIGINAL_PR_HEAD,
  candidateCommit:'1'.repeat(40),fixtureHeadSHA:TRUSTED_MASTER,workflowCommit:'2'.repeat(40),
  assets:Object.fromEntries(ASSETS.map(name=>[name,{bytes:1,sha256:'a'.repeat(64)}]))};
}
test('fresh owner manifest preserves three separate revision identities',()=>{
 const m=manifest();assert.equal(validateManifest(m),m);
 assert.notEqual(m.candidateCommit,m.fixtureHeadSHA);assert.notEqual(m.candidateCommit,m.workflowCommit);
});
test('stale build and original formatter cannot pass',()=>{
 assert.throws(()=>validateManifest({...manifest(),freshlyCompiled:false}));
 assert.throws(()=>validateManifest({...manifest(),sourceHash:'01ac4cfc4ade43e1114567d232770ced39e9c224'}));
 assert.throws(()=>validateManifest({...manifest(),candidateCommit:'short'}));
 const m=manifest();delete m.assets['app.js'];assert.throws(()=>validateManifest(m));
});
test('actual requested quantities need their ingredient identity',()=>{
 assert(textHasAmount('5/8 cup almond milk',RECIPES[0]));
 assert(textHasAmount('\u215d cup almond\nmilk',RECIPES[0]));
 assert(!textHasAmount('5/8 cup different food',RECIPES[0]));
 assert(!textHasAmount('0.6 cup almond milk',RECIPES[0]));
 assert(!textHasAmount('15/8 cup almond milk',RECIPES[0]));
 assert(!textHasAmount('1 5/8 cup almond milk',RECIPES[0]));
 assert(!textHasAmount('-5/8 cup almond milk',RECIPES[0]));
 assert(textHasAmount('- 5/8 cup almond milk',RECIPES[0]));
 assert(textHasAmount('1/32 tsp tiny pinch of freshly cracked\nblack pepper',RECIPES[1]));
 assert(!textHasAmount('1/3 tsp tiny pinch of freshly cracked black pepper',RECIPES[1]));
 assert(!textHasAmount('11/32 tsp tiny pinch of freshly cracked black pepper',RECIPES[1]));
});
test('PDF must actually declare one A4 page',()=>{
 assert.deepEqual(parsePdfInfo('Pages: 1\nPage size: 595.92 x 841.92 pts (A4)\n'),
  {pages:1,widthPoints:595.92,heightPoints:841.92});
 assert.throws(()=>parsePdfInfo('Pages: 2\nPage size: 595.92 x 841.92 pts\n'));
 assert.throws(()=>parsePdfInfo('Pages: 1\nPage size: 612 x 792 pts (letter)\n'));
 assert.throws(()=>parsePdfInfo('Title: Not page evidence'));
});
test('PNG dimensions are read from the actual signature/header',()=>{
 const png=Buffer.alloc(24);Buffer.from([137,80,78,71,13,10,26,10]).copy(png);
 png.writeUInt32BE(375,16);png.writeUInt32BE(2500,20);
 assert.deepEqual(pngDimensions(png),{width:375,height:2500});
 assert.throws(()=>pngDimensions(Buffer.alloc(24)));
});
test('catalog checks reject duplicate IDs or changed source ingredient amounts',()=>{
 const recipes=RECIPES.map(r=>({id:r.id,core_ingredient:r.name,ingredient_details:[{key:r.key,amount:r.amount}]}));
 assert.deepEqual(validateRecipeModel({recipes},2,2),{recipes:2,coreIngredients:2});
 assert.throws(()=>validateRecipeModel({recipes:[recipes[0],recipes[0]]},2,2));
 const changed=structuredClone(recipes);changed[1].ingredient_details[0].amount=0;
 assert.throws(()=>validateRecipeModel({recipes:changed},2,2));
});
test('CLI is explicit, accepts separate private scratch, and infers only the sibling text tool',()=>{
 const root=path.resolve(process.env.TEST_ARTIFACT_DIR||'.');
 const args=['--bundle',path.join(root,'web'),'--output',path.join(root,'public','browser'),
  '--browser',path.join(root,'browser'),'--pdfinfo',path.join(root,'poppler','pdfinfo'),
  '--pdftoppm',path.join(root,'poppler','pdftoppm'),'--manifest',path.join(root,'fresh.json'),
  '--scratch',path.join(root,'private')];
 const options=optionsFrom(args);
 assert.equal(options.scratch,path.join(root,'private'));
 assert.equal(options.pdftotext,path.join(root,'poppler','pdftotext'+(process.platform==='win32'?'.exe':'')));
 assert.throws(()=>optionsFrom(['--unknown','x']));
 assert.throws(()=>optionsFrom(['--bundle','relative']));
});
test('path containment rejects siblings and traversal',()=>{
 const root=path.resolve(process.env.TEST_ARTIFACT_DIR||'.');
 assert(within(path.join(root,'inside'),root));assert(!within(root+'-sibling',root));
 assert(!within(path.join(root,'..','outside'),root));
});
test('fresh manifest asset hashes detect same-size mutation using E/runner fixtures only',async()=>{
 const root=process.env.TEST_ARTIFACT_DIR;
 assert(root&&path.isAbsolute(root),'Set TEST_ARTIFACT_DIR explicitly');
 const folder=path.join(root,'assets-'+randomUUID());await mkdir(folder,{recursive:true});
 const m=manifest();
 for(const name of ASSETS){const data=Buffer.from(name);await writeFile(path.join(folder,name),data);
  m.assets[name]={bytes:data.length,sha256:hash(data)};}
 assert.equal(Object.keys(await verifyAssets(folder,m)).length,ASSETS.length);
 const name='app.js';await writeFile(path.join(folder,name),Buffer.alloc(m.assets[name].bytes,120));
 await assert.rejects(verifyAssets(folder,m),/differs/);
});
test('adapter keeps sandbox enabled and scopes clipboard permission to its own test origin',async()=>{
 const source=await readFile(fileURLToPath(new URL('./production-browser.mjs',import.meta.url)),'utf8');
 for(const item of source.matchAll(/from\s+['"]([^'"]+)['"]/g))assert(item[1].startsWith('node:'));
 assert(!source.includes('--no-sandbox'));assert(!source.includes('shell:true'));
 const grants=[...source.matchAll(/Browser\.grantPermissions'[^\n]+/g)];
 assert.equal(grants.length,1);
 assert.equal(grants[0][0],"Browser.grantPermissions',{origin:service.origin,permissions:['clipboardReadWrite','clipboardSanitizedWrite']});");
 assert(source.includes('navigator.clipboard.readText()'));
 assert(source.includes("server.listen(0,'127.0.0.1'"),'Clipboard permission origin must be the owned loopback service');
 assert(!/[A-Z]:\\/.test(source),'No desktop drive paths in portable source');
});

test('bundle, public artifacts and private scratch are disjoint before writes',()=>{
 const root=path.resolve(process.env.TEST_ARTIFACT_DIR||'.');
 const roots={runner:root,bundle:path.join(root,'web'),output:path.join(root,'public','browser'),scratch:path.join(root,'private')};
 assert.doesNotThrow(()=>validateRoots(roots));
 assert.throws(()=>validateRoots({...roots,bundle:root}));
 assert.throws(()=>validateRoots({...roots,scratch:path.join(roots.output,'profile')}));
 assert.throws(()=>validateRoots({...roots,output:path.join(root,'..','escaped')}));
});
test('prospective physical resolution exposes redirected ancestors without creating paths',async()=>{
 const root=path.resolve(process.env.TEST_ARTIFACT_DIR||'.'),outside=path.join(path.parse(root).root,'redirected-test');
 const candidate=path.join(root,'new','leaf');
 const resolved=await prospectivePhysical(candidate,async current=>{
  if(current===root)return outside;
  const error=new Error('not yet created');error.code='ENOENT';throw error;
 });
 assert.equal(resolved,path.join(outside,'new','leaf'));
 assert.throws(()=>validateRoots({runner:root,bundle:path.join(root,'web'),output:resolved,scratch:path.join(root,'private')}));
});
test('public receipt removes private roots and full executable paths',()=>{
 const root=path.resolve(process.env.TEST_ARTIFACT_DIR||'.'),runtime=path.join(root,'private','run');
 const value=publicReceipt({commands:[{executable:path.join(root,'bin','chrome'),args:['--user-data-dir='+runtime]}],
  profile:path.join(runtime,'profile'),error:'failed '+runtime,provenance:{manifest:path.join(root,'public','fresh.json')}},
  {scratch:runtime,manifest:path.join(root,'public','fresh.json'),runnerTemp:root});
 assert.equal(value.commands[0].executable,'chrome');
 assert(!value.profile.includes(root));assert(!value.error.includes(root));
 assert.equal(value.provenance.manifest,'<manifest>');
 assert(value.commands[0].args[0].includes('<scratch>'));
});

test('cleanup never treats a failed pre-connection fetch or launcher handoff as browser shutdown',()=>{
 assert.equal(browserClosedFromEvidence({spawned:false}),true);
 assert.equal(browserClosedFromEvidence({}),false);
 assert.equal(browserClosedFromEvidence({spawned:true,debuggerConnected:false,closeSent:false,unreachableAfterClose:true}),false);
 assert.equal(browserClosedFromEvidence({spawned:true,debuggerConnected:true,closeSent:false,unreachableAfterClose:true}),false);
 assert.equal(browserClosedFromEvidence({spawned:true,debuggerConnected:true,closeSent:true,unreachableAfterClose:false}),false);
 assert.equal(browserClosedFromEvidence({spawned:true,debuggerConnected:true,closeSent:true,unreachableAfterClose:true}),true);
});

test('print PDF rejects visible toolbar labels and accepts ordinary ingredients',()=>{
 assert.equal(pdfHasToolbar('1/32 tsp tiny pinch of freshly cracked black pepper'),false);
 for(const label of ['Print recipe','Copy ingredients','Copy link','Cook mode: On','Large text','Copied!'])assert.equal(pdfHasToolbar(label),true);
 assert.equal(pdfHasToolbar('Copy\ningredients'),true);
});

test('print observer forwards the bound browser entrypoint before CDP PDF generation',async()=>{
 const source=await readFile(fileURLToPath(new URL('./production-browser.mjs',import.meta.url)),'utf8');
 const start=source.indexOf('function instrumentation(){');
 const end=source.indexOf('\nfunction snapshot(){',start);
 assert(start>=0&&end>start,'Production instrumentation function is required');
 const calls=[];
 const browserWindow={print(...args){calls.push({receiver:this,args});return 'browser-print-result';}};
 const context={window:browserWindow,navigator:{},document:{execCommand(){return false;}}};
 runInNewContext('('+source.slice(start,end)+')()',context);
 assert.equal(browserWindow.print('fixture'),'browser-print-result');
 assert.equal(calls.length,1);
 assert.equal(calls[0].receiver,browserWindow);
 assert.deepEqual(calls[0].args,['fixture']);
 assert.equal(browserWindow.__pr11PrintCalls,1);
 const click=source.indexOf("await click(client,'Print recipe');");
 const pdf=source.indexOf("const pdf=await client.send('Page.printToPDF'");
 assert(click>=0&&pdf>click,'The real button must be exercised before PDF generation');
});

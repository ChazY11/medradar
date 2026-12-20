// Render public Chinese flagship PDF reports from deployed product pages via Chrome CDP printToPDF.
// Usage: node tools/ops/render_flagship_pdf_reports.mjs [BASE_URL] [OUT_DIR] [CHROME_PATH] [CDP_PORT] [START] [END]
// Outputs A4 PDFs with clickable source links, product image (when verified asset exists), page footer numbers,
// and sanitized user-facing text (removes vendor/fact/unknown/internal schema labels from rendered text nodes).
import fs from 'node:fs/promises'; import path from 'node:path'; import {spawn} from 'node:child_process';
const baseUrl=(process.argv[2]||'https://medradar.icu').replace(/\/$/,'');
const outRoot=process.argv[3]||'docs/flagship-001';
const chromePath=process.argv[4]||'C:/Program Files/Google/Chrome/Application/chrome.exe';
const port=process.argv[5]||'9761';
const start=parseInt(process.argv[6]||'0'); const end=parseInt(process.argv[7]||'10');
await fs.mkdir(outRoot,{recursive:true});
const products=[
 ['farawave-31mm','FARAWAVE-01/FARAWAVE-31mm-report.pdf'],
 ['intellivue-mx850','06-INTELLIVUE-MX850/intellivue-mx850-report.pdf'],
 ['micra-av2','02-MICRA-AV2/micra-av2-report.pdf'],
 ['triclip-g4','03-TRICLIP-G4/triclip-g4-report.pdf'],
 ['evoque','04-EVOQUE/evoque-report.pdf'],
 ['voluson-signature-20','05-VOLUSON-SIGNATURE-20/voluson-signature-20-report.pdf'],
 ['evita-v800','07-EVITA-V800/evita-v800-report.pdf'],
 ['hugo-ras','08-HUGO-RAS/hugo-ras-report.pdf'],
 ['harmonic-1100','09-HARMONIC-1100/harmonic-1100-report.pdf'],
 ['masimo-root','10-MASIMO-ROOT/masimo-root-report.pdf']
];
async function pdfPrep(){
 var secs=document.querySelectorAll('.fp-section'); for(var i=0;i<secs.length;i++) secs[i].hidden=false;
 var st=document.createElement('style'); st.id='pdf-print-style';
 st.textContent='@media print{.fp-mode,.fp-actions,.fp-findings,.fp-hero-thumbs,.fp-share,.fp-filter,.mr-product-follow,.fp-skip{display:none!important}.fp-hero-media{display:block!important;margin:10px 0 14px!important;page-break-inside:avoid}.fp-hero-media img{display:block!important;max-height:240px!important;width:auto!important;max-width:100%!important;margin:0 auto!important;background:#f7f7f7!important}.fp-section{break-inside:auto!important}.fp-section>h2,.fp-section>h3{break-after:avoid}.fp-table tr{break-inside:avoid}table{page-break-inside:auto}.fp-param-table{min-width:0!important}}';
 if(!document.getElementById('pdf-print-style')) document.head.appendChild(st);
 var imgs=Array.prototype.slice.call(document.querySelectorAll('.fp img'));
 imgs.forEach(function(i){ try{ i.loading='eager'; i.decoding='sync'; }catch(e){} });
 await Promise.all(imgs.map(function(i){ if(i.complete&&i.naturalWidth) return Promise.resolve(); return new Promise(function(res){ var t=setTimeout(res,30000); i.addEventListener('load',function(){clearTimeout(t);res();}); i.addEventListener('error',function(){clearTimeout(t);res();}); }); }));
 var reps=[
  [/fact\s*\(vendor\)/gi,'厂商声明（待核实）'],
  [/fact\s+from\b/gi,'依据：'],
  [/fact\s*\(([^)]+)\)/gi,'事实（$1）'],
  [/\bno verified head-to-head data in this round\b/gi,'本轮无经核实的头对头数据'],
  [/\bdo not use vendor claims without same-caliber evidence\b/gi,'未经同等证据等级核实，不采用厂商声明'],
  [/\bvendor claim pending full-page verification\b/gi,'厂商声明，待全文核实'],
  [/\bvendor\s+brochure\s+snippet\b/gi,'厂商宣传册摘录'],
  [/\bvendor\s+snippet\b/gi,'厂商资料摘录'],
  [/\bvendor specs via snippets\b/gi,'厂商规格摘录'],
  [/\bvendor\/academic spec snippets\b/gi,'厂商/学术规格摘录'],
  [/\(vendor\)/gi,'（厂商）'],
  [/\bvendor\b/gi,'厂商资料'],
  [/\bfact\b/gi,'已披露事实'],
  [/\bunknown\b/gi,'未公开'],
  [/\bkey_parameters\b/gi,'关键参数'],
  [/\bresearch-package(?:-v1)?\b/gi,'研究资料'],
  [/\bFLAGSHIP-00[12]\b/g,'旗舰技术档案'],
  [/\bschema_version\b/gi,'数据结构版本']
 ];
 var root=document.querySelector('.fp'); if(root){
  var w=document.createTreeWalker(root,NodeFilter.SHOW_TEXT,null,false); var nodes=[]; while(w.nextNode()) nodes.push(w.currentNode);
  nodes.forEach(function(n){ var p=n.parentElement; if(!p) return; if(/^(SCRIPT|STYLE|TEXTAREA|NOSCRIPT)$/.test(p.tagName)) return; if(p.closest('.fp-url,.fp-json')) return; var v=n.nodeValue; for(var k=0;k<reps.length;k++) v=v.replace(reps[k][0],reps[k][1]); if(v!==n.nodeValue) n.nodeValue=v; });
 }
 document.querySelectorAll('details').forEach(function(d){ d.open=false; });
 var hero=Array.prototype.slice.call(document.querySelectorAll('.fp-hero-media img'));
 return {secs:secs.length,links:document.querySelectorAll('.fp-ev-primary').length,heroImages:hero.map(function(i){return {src:i.getAttribute('src'),ok:i.complete&&i.naturalWidth>0,w:i.naturalWidth};})};
}
const os=await import('node:os'); const profile=path.join(os.tmpdir(),'chrome-pdf-'+port); await fs.rm(profile,{recursive:true,force:true}).catch(()=>{}); await fs.mkdir(profile,{recursive:true});
const chrome=spawn(chromePath,['--headless=new','--disable-gpu','--no-sandbox','--no-proxy-server','--user-data-dir='+profile,'--remote-debugging-port='+port,'about:blank'],{stdio:'ignore'});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
try{
 for(let i=0;i<80;i++){ try{ if((await fetch('http://127.0.0.1:'+port+'/json/version')).ok) break; }catch(e){} await sleep(250); }
 const t=await(await fetch('http://127.0.0.1:'+port+'/json/new?url=about:blank',{method:'PUT'})).json(); const ws=new WebSocket(t.webSocketDebuggerUrl); await new Promise((r,j)=>{ws.onopen=r;ws.onerror=j;});
 let id=0; const pend=new Map();
 ws.onmessage=e=>{ const m=JSON.parse(e.data); if(m.id&&pend.has(m.id)){ const p=pend.get(m.id); pend.delete(m.id); m.error?p.reject(new Error(JSON.stringify(m.error))):p.resolve(m.result); } };
 const send=(method,params={})=>new Promise((resolve,reject)=>{ const i=++id; pend.set(i,{resolve,reject}); ws.send(JSON.stringify({id:i,method,params})); });
 const ev=async e=>{ const r=await send('Runtime.evaluate',{expression:e,returnByValue:true,awaitPromise:true}); if(r.exceptionDetails) throw new Error('eval '+(r.exceptionDetails.exception&&r.exceptionDetails.exception.description||r.exceptionDetails.text||'')); return r.result?r.result.value:null; };
 await send('Page.enable'); await send('Runtime.enable');
 for(let idx=start; idx<end && idx<products.length; idx++){
  const [slug,rel]=products[idx]; let ok=false;
  for(let attempt=1; attempt<=3 && !ok; attempt++){
   try{
    await send('Page.navigate',{url:baseUrl+'/flagship/'+slug});
    let ready=false; for(let i=0;i<180;i++){ if(await ev("document.readyState!=='loading' && !!document.querySelector('.fp-param-table') && document.title.indexOf('MedRadar')>=0")){ ready=true; break; } await sleep(250); }
    if(!ready) throw new Error('page not ready');
    await sleep(1200);
    const prep=await ev('('+pdfPrep.toString()+')()');
    if(prep&&prep.heroImages){ for(const hi of prep.heroImages.filter(function(x){return !x.ok&&x.src;})){ try{ const u=hi.src.indexOf('http')===0?hi.src:baseUrl+hi.src; const rr=await fetch(u,{headers:{'User-Agent':'Mozilla/5.0'},signal:AbortSignal.timeout(60000)}); if(rr.ok){ const ab=Buffer.from(await rr.arrayBuffer()); const mime=hi.src.toLowerCase().slice(-4)==='.png'?'image/png':'image/jpeg'; const data='data:'+mime+';base64,'+ab.toString('base64'); await ev('(function(){var i=document.querySelector(".fp-hero-media img"); if(i) i.src='+JSON.stringify(data)+'; return !!i;})()'); await sleep(900); } }catch(e){} } }
    const r=await send('Page.printToPDF',{printBackground:true,preferCSSPageSize:false,paperWidth:8.27,paperHeight:11.69,marginTop:0.4,marginBottom:0.5,marginLeft:0.4,marginRight:0.4,displayHeaderFooter:true,headerTemplate:'<span></span>',footerTemplate:'<div style="width:100%;font-size:8px;text-align:center;color:#666">第 <span class="pageNumber"></span> 页 / 共 <span class="totalPages"></span> 页</div>'});
    const buf=Buffer.from(r.data,'base64'); if(buf.length<20000||buf.slice(0,5).toString()!=='%PDF-') throw new Error('bad pdf '+buf.length);
    const dest=outRoot+'/'+rel; await fs.mkdir(path.dirname(dest),{recursive:true}); await fs.writeFile(dest,buf);
    console.log(slug,'OK',buf.length,'secs',prep&&prep.secs,'primary',prep&&prep.links,'hero',JSON.stringify(prep&&prep.heroImages||[])); ok=true;
   }catch(e){ console.log(slug,'try',attempt,'FAIL',String(e.message||e).slice(0,180)); await sleep(1500); }
  }
  if(!ok) console.log(slug,'FINAL_FAIL');
 }
}finally{ try{chrome.kill()}catch(e){} }

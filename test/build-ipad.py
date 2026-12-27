#!/usr/bin/env python3
"""Builds test/ipad/index.html: a practice copy of entry/index.html, to try voice counting without touching the real inventory.
Run from the repo root. entry/index.html is only read, never changed.
The copy reads the real data once, then keeps every change in the page's own memory, so nothing it does reaches the database."""
import os
s = open('entry/index.html', encoding='utf-8', newline='').read()

def sub(a, b, n=1):
    global s
    assert s.count(a) == n, (s.count(a), a[:120])
    s = s.replace(a, b)

# ---- practice mode: its own storage, and a database that forgets ----
s = s.replace('localStorage.', 'practiceStore.')
sub('const sb = supabase.createClient(SUPABASE_URL, SUPABASE_ANON);', r'''const realSb = supabase.createClient(SUPABASE_URL, SUPABASE_ANON);
const practiceStore={getItem:k=>localStorage.getItem('practice_'+k),setItem:(k,v)=>localStorage.setItem('practice_'+k,v),removeItem:k=>localStorage.removeItem('practice_'+k)};
// Reads the real rows once, then answers everything from memory. Nothing here can write to the real tables.
const PT={};
const ptLoad=t=>PT[t]=PT[t]||(async()=>{const out=[];for(let f=0;;f+=1000){const r=await realSb.from(t).select('*').range(f,f+999);if(r.error)throw r.error;out.push(...r.data);if(r.data.length<1000)return out;}})();
const ptId=()=>crypto.randomUUID?crypto.randomUUID():'p'+Math.random().toString(36).slice(2);
function ptFrom(t){
  const f=[],q={};let op='read',val=null,one=false,rg=null,ord=null,conf=null;
  q.select=()=>q;q.eq=(k,v)=>{f.push(r=>r[k]===v);return q;};q.in=(k,v)=>{f.push(r=>v.includes(r[k]));return q;};
  q.order=(k,o)=>{ord=[k,o&&o.ascending===false?-1:1];return q;};q.range=(a,b)=>{rg=[a,b];return q;};q.limit=n=>{rg=[0,n-1];return q;};
  q.single=q.maybeSingle=()=>{one=true;return q;};
  q.insert=v=>{op='insert';val=v;return q;};q.update=v=>{op='update';val=v;return q;};q.upsert=(v,o)=>{op='upsert';val=v;conf=((o&&o.onConflict)||(t==='user_prefs'?'user_id':'id')).split(',');return q;};q.delete=()=>{op='delete';return q;};
  q.then=(ok,no)=>(async()=>{try{
    if(t==='voice_tests'&&op==='insert'){realSb.from(t).insert({...val,run:'copy'}).then(()=>{},()=>{});return{data:null,error:null};}
    if(t==='mic_log'&&op==='insert'){realSb.from(t).insert({...val,outcome:'practice: '+val.outcome}).then(()=>{},()=>{});return{data:null,error:null};} // microphone timings only
    const all=await ptLoad(t);let r;
    if(op==='insert'){r=[].concat(val).map(v=>({id:ptId(),created_at:new Date().toISOString(),...v}));all.push(...r);}
    else if(op==='upsert'){const v=val,x=all.find(a=>conf.every(k=>a[k]===v[k]));if(x){Object.assign(x,v);r=[x];}else{r=[{id:ptId(),created_at:new Date().toISOString(),...v}];all.push(r[0]);}}
    else{r=all.filter(a=>f.every(g=>g(a)));if(op==='update')r.forEach(a=>Object.assign(a,val));if(op==='delete')PT[t]=Promise.resolve(all.filter(a=>!r.includes(a)));}
    if(ord&&op==='read')r=[...r].sort((a,b)=>{const x=a[ord[0]],y=b[ord[0]];return x===y?0:(x==null?1:y==null?-1:x<y?-1:1)*ord[1];});
    if(rg)r=r.slice(rg[0],rg[1]+1);r=r.map(x=>({...x}));
    return{data:one?r[0]||null:r,error:null};
  }catch(e){return{data:null,error:{message:e.message||String(e)}};}})().then(ok,no);
  return q;
}
const sb={auth:realSb.auth,from:ptFrom,channel:()=>({on(){return this;},subscribe(){return this;}}),removeChannel(){},
  functions:{invoke:async(n,o)=>{const a=o&&o.body&&o.body.action; // only the lookups that save nothing
    return n==='voice-parse'||n==='fragrance-comments'||(n==='fragrance-price'&&!a)?realSb.functions.invoke(n,o):{data:null,error:{message:'not in the practice copy'}};}}};
''')
sub('<title>SoapDock · Make Soap</title>', '<title>SoapDock · Practice copy</title>\n<meta name="robots" content="noindex">')
sub('  <header>\n', '  <div style="background:var(--warn);color:#1a1200;text-align:center;font-weight:700;font-size:15px;padding:9px 14px">Practice copy. Nothing here changes the real inventory. Reload to start over.</div>\n  <header>\n')
sub("  if(tell)toast('Looking for it at '+a.supplier+'…');\n", "  return; // practice copy: the lookup saves to the real list, so it is off here\n")

# ---- open on the counting screen ----
sub("\ninit();\n", "\ninit();\n{const t=setInterval(()=>{if(ADDIN.length){clearInterval(t);document.querySelector('nav.tabs button[data-v=inv]').click();invGoCat('frag');}},200);}\n")
os.makedirs('test/ipad', exist_ok=True)
open('test/ipad/index.html', 'w', encoding='utf-8', newline='').write(s)
print('built', len(s))

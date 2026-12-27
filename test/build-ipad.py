#!/usr/bin/env python3
"""Builds test/ipad/index.html: a practice copy of entry/index.html with Claude helping the voice counting.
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
sub('  <header>\n', '  <div style="background:var(--warn);color:#1a1200;text-align:center;font-weight:700;font-size:15px;padding:9px 14px">Practice copy with Claude. Nothing here changes the real inventory. Reload to start over.</div>\n  <header>\n')
sub("  if(tell)toast('Looking for it at '+a.supplier+'…');\n", "  return; // practice copy: the lookup saves to the real list, so it is off here\n")

# ---- Claude steps in only when the plain matching isn't enough ----
sub("function invTake(text){\n", r'''const AI_FIX=/^(?:no|nope|wait|actually|correction|oops|sorry|scratch|change)\b|\bmake (?:that|it)\b|\bi meant\b|\binstead\b|\bonly (?:got|have)\b/i;
const AI_TALK=/\b(?:i've|i have|we've|we have|i got|there's|there is|this is|these are|about|bottle|half of|quarter of|left|almost|nearly|maybe|little)\b/i;
function aiWanted(text){
  if(AI_FIX.test(text)||AI_TALK.test(text)||text.trim().split(/\s+/).length>11)return true;
  const got=parseSpeech(text);if(!got.length)return true;
  return got.some(g=>{const m=matchOils(g.name,g.supplier,'frag');return !m.list.length||m.supMiss||(!m.pick&&nameScore(invKey(g.name),invKey(m.list[0].name))<.8);});
}
let aiSeq=0,lastUndo=null,aiAsk=null;
// "4 ounces" right after "What size is the bottle?" is the answer, not a new amount: read both phrases together
function aiAnswer(text){
  const q=aiAsk;aiAsk=null;if(!q||Date.now()-q.at>90000||!invCards.some(c=>q.ids.includes(c.id)))return null;
  if(text.toLowerCase().replace(/[^a-z ]/g,' ').split(/\s+/).some(w=>w&&!/^(it|its|s|is|was|a|an|the|in|that|thats|bottle|one|two|three|four|five|six|eight|ten|sixteen|twelve|ounces?|oz|size|about|i|think|yes|yeah|probably|pound)$/.test(w)))return null;
  invCards=invCards.filter(c=>!q.ids.includes(c.id));return q.text+'. The bottle size is: '+text;
}
// what "that" means: the card still waiting, or else the newest thing saved today
function aiLast(){
  const c=invCards.find(x=>x.cat==='frag'&&!x.old);if(c){const a=c.pick&&itemOf(c.pick,'frag');return{card:c,name:a?a.name:c.name,supplier:a?a.supplier:c.supplier,ounces:c.oz===''?null:+c.oz};}
  const r=onHandOf('frag').sort((a,b)=>b.created_at.localeCompare(a.created_at))[0];if(!r||localDay(r.created_at)!==localDay(new Date()))return null;
  const b=Array.isArray(r.bottles)&&r.bottles.length?r.bottles:[r.oz];return{row:r,name:r.name,supplier:r.supplier,ounces:num(b[b.length-1])};
}
async function aiTake(text){
  const seq=++aiSeq,last=aiLast(),t0=Date.now();invStatus('“'+text+'” Working it out…');
  let r=null;try{const x=await Promise.race([sb.functions.invoke('voice-parse',{body:{text,mode:'think',last:last&&{name:last.name,supplier:last.supplier,ounces:last.ounces}}}),new Promise(z=>setTimeout(()=>z({error:{message:'slow'}}),7000))]);if(!x.error&&x.data&&!x.data.error)r=x.data;}catch(e){}
  if(seq!==aiSeq||invCat!=='frag')return;
  const note=o=>{realSb.from('voice_tests').insert({run:'copy',said:text,got:o,score:'live',ms:Date.now()-t0,usage:r&&r.usage}).then(()=>{},()=>{});};
  if(!r||!(r.items||[]).length){note({fallback:true,say:r&&r.say});if(r&&r.say&&r.action==='unclear'){invStatus(r.say);return;}invTakePlain(text);return;}
  note({action:r.action,items:r.items.map(i=>({...i,oils:i.oils.map(o=>o.name+' | '+o.supplier)}))});
  const toAdd=o=>ADDIN.find(a=>a.id===o.id);
  if(r.action==='change_last'&&last&&r.items.length===1){
    const i=r.items[0],same=i.oils.find(o=>o.name===last.name&&o.supplier===(i.supplier||last.supplier)),o=same||(i.sure&&i.oils[0]),a=o&&toAdd(o),oz=i.ounces!=null?i.ounces:last.ounces;
    if(a&&oz!=null){
      if(last.card){const c=last.card;Object.assign(c,{name:a.name,supplier:a.supplier,pick:a.id,list:[a,...c.list.filter(x=>x.id!==a.id)],oz,guess:!!i.guessed,unit:'oz',supMiss:false,isNew:false});invStatus('Changed: '+a.name+', '+oz+' oz. Tap Save if that is right.');renderInvCards();return;}
      await aiChange(last,a,oz,text);return;}
  }
  const fresh=r.items.map(i=>{let list=i.oils.map(toAdd).filter(Boolean);const n=list[0];if(!n&&i.new_name)list=matchOils(i.new_name,i.supplier,'frag').list; // nothing fits: still show the nearest ones
    return{id:newCardId(),cat:'frag',heard:text,name:n?n.name:i.new_name||text,supplier:i.supplier,oz:i.ounces==null?'':i.ounces,guess:!!i.guessed,unit:'oz',list,pick:i.sure&&n?n.id:null,supMiss:!!(i.supplier&&n&&!list.some(x=>x.supplier===i.supplier)),isNew:false};});
  flyClose();document.querySelectorAll('.lrow.on').forEach(e=>e.classList.remove('on'));placeCards(fresh,text,'frag');
  if(r.say&&fresh.some(c=>c.oz==='')){invStatus(r.say);aiAsk={text,ids:fresh.map(c=>c.id),at:Date.now()};}
}
async function aiChange(last,a,oz,text){ // correct something already saved, with an Undo
  const r=last.row,had=[...r.left],k=had.lastIndexOf(last.ounces),added=[],removed=[];if(k>=0)had.splice(k,1);else had.pop();
  const put=async(it,bottles)=>{const {data,error}=await cntInsert({cat:'frag',addin_id:it.id,name:it.name,supplier:it.supplier||null,oz:r2(bottles.reduce((t,x)=>t+x,0)),bottles,heard:text});if(error)throw error;FCOUNT.push(data);added.push(data);};
  try{
    if(a.id===r.addin_id)await put(a,oz>0?[...had,oz]:had);
    else{ // it was a different oil: take it off the wrong one first
      const old=itemOf(r.addin_id,'frag');
      if(had.length&&old)await put(old,had);else{const rows=FCOUNT.filter(x=>countKey(x)===countKey(r));for(const x of rows){const d=await sb.from('fragrance_counts').delete().eq('id',x.id);if(d.error)throw d.error;removed.push(x);}FCOUNT=FCOUNT.filter(x=>!rows.includes(x));}
      const cur=invCurrent(a.id,'frag');await new Promise(z=>setTimeout(z,5));await put(a,[...(cur?cur.left:[]),...(oz>0?[oz]:[])]);}
  }catch(e){toast('Not saved: '+e.message);return;}
  lastUndo={id:added[added.length-1].id,was:last.name+', '+last.ounces+' oz',go:async()=>{
    for(const x of added)await sb.from('fragrance_counts').delete().eq('id',x.id);FCOUNT=FCOUNT.filter(x=>!added.includes(x));
    for(const x of removed){const {cat,...rec}=x;await sb.from('fragrance_counts').insert(rec);FCOUNT.push(x);}
    lastUndo=null;toast('Put back');renderInvCards();renderInvList();}};
  invStatus('Heard: “'+text+'”');toast('Changed: '+a.name+', '+oz+' oz');renderInvCards();renderInvList();invTop();vanFill([a.id]);
}
window.aiUndo=()=>lastUndo&&lastUndo.go();
function invTake(text){const both=(invCat||'frag')==='frag'&&aiAnswer(text);if(both){aiTake(both);return;}if((invCat||'frag')==='frag'&&aiWanted(text)){aiTake(text);return;}aiSeq++;invTakePlain(text);}
function invTakePlain(text){
''')
sub("  // the newest goes on top. A leftover card goes away", "  placeCards(fresh,text,cat);\n}\nfunction placeCards(fresh,text,cat){\n  // the newest goes on top. A leftover card goes away")
sub("""<div style="font-size:14px;font-weight:600;color:var(--good)">✓ Saved</div>""", """<div style="font-size:14px;font-weight:600;color:var(--good)">${lastUndo&&lastUndo.id===c.id?'✓ Changed <span class="dim" style="font-weight:400">from '+esc(lastUndo.was)+'</span>':'✓ Saved'}</div>""")
sub("""<div style="display:flex;gap:10px;margin-top:14px"><button type="button" class="bigbtn inv-ghost" style="${b}" onclick="invLastEdit()">""", """<div style="display:flex;gap:10px;margin-top:14px">${lastUndo&&lastUndo.id===c.id?`<button type="button" class="bigbtn inv-ghost" style="${b};color:var(--warn)" onclick="aiUndo()">Undo</button>`:''}<button type="button" class="bigbtn inv-ghost" style="${b}" onclick="invLastEdit()">""")

# ---- once an oil is picked, don't lay out the others like a question ----
sub("      ${opts?`<div style=\"margin-top:16px;border-top", "      ${c.pick&&c.list.length>1&&!c.open&&!c.isNew?`<button type=\"button\" onclick=\"invOpenList('${c.id}')\" style=\"background:none;border:none;color:var(--accent);font-family:var(--sans);font-size:16px;padding:14px 0 4px;cursor:pointer\">Not that one? See ${c.list.length-1} more</button>`:opts?`<div style=\"margin-top:16px;border-top")
sub("window.invPick=(id,a)=>{const c=invCard(id),off=c.pick===a;c.pick=off?null:a;", "window.invOpenList=id=>{invCard(id).open=true;renderInvCards();};\nwindow.invPick=(id,a)=>{const c=invCard(id),off=c.pick===a;c.pick=off?null:a;c.open=false;")

# ---- an amount judged by eye is marked as a guess until she types over it ----
sub("<label>${lbl}</label><div style=\"display:flex;gap:10px\"><input id=\"oz-", "<label>${lbl}</label>${c.guess?`<div class=\"warn\" id=\"gs-${c.id}\" style=\"margin:0 0 10px\">That is a guess from how you described it. Change it if it looks off.</div>`:''}<div style=\"display:flex;gap:10px\"><input id=\"oz-")
sub("const c=invCard(id);c.oz=v;cardBtns(c);", "const c=invCard(id);c.oz=v;if(c.guess){c.guess=false;const g=document.getElementById('gs-'+id);if(g)g.remove();}cardBtns(c);")
sub("!c.pick?'Which one is it?':'';", "!c.pick?(frag&&c.list.length>1&&c.list.filter(a=>invKey(a.name)===invKey(c.list[0].name)).length>1?'Which supplier is it from?':'Which one is it?'):'';")

# ---- open on the counting screen ----
sub("\ninit();\n", "\ninit();\n{const t=setInterval(()=>{if(ADDIN.length){clearInterval(t);document.querySelector('nav.tabs button[data-v=inv]').click();invGoCat('frag');}},200);}\n")
os.makedirs('test/ipad', exist_ok=True)
open('test/ipad/index.html', 'w', encoding='utf-8', newline='').write(s)
print('built', len(s))

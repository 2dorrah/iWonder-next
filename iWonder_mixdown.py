#!/usr/bin/env python3
"""iWonder local AI app: Gemini-only edition.
Run: python iwonder_gemini_only_v6.py
Open: http://127.0.0.1:8765

The Gemini API key is held in server memory only and cleared on restart unless
supplied through GEMINI_API_KEY. Keep the server bound to localhost.
Provider requests may incur charges.
"""
from __future__ import annotations

import argparse
import json
import logging
import re
import socket
import ipaddress
import time
import html as html_lib
import xml.etree.ElementTree as ET
import os
import threading
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse, urlencode, urljoin
from urllib.request import Request, urlopen

APP = "iWonder"
VERSION = "7.8.1"
MAX_BODY = 128 * 1024
LOCK = threading.Lock()
KEYS: dict[str, str] = {
    "gemini": os.environ.get("GEMINI_API_KEY", "").strip(),
}
MODELS = {"gemini": "gemini-2.5-flash"}
HISTORY: list[dict] = []
NOTES: list[dict] = []
INGESTED: list[dict] = []
INGEST_STATS = {"requests": 0, "bytes": 0, "documents": 0, "errors": 0}
HOST_LAST_FETCH: dict[str, float] = {}
INGEST_LOCK = threading.Lock()
MAX_URLS_PER_BATCH = 8
MAX_FETCH_BYTES = 1_000_000
FETCH_TIMEOUT = 8

PROVIDERS = {
    "gemini": {
        "name": "Gemini · Google",
        "url": "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        "default_model": "gemini-2.5-flash",
        "key_env": "GEMINI_API_KEY",
        "protocol": "gemini",
    },
}

HTML = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>iWonder · Intelligence Organism</title>
<style>
:root{color-scheme:dark;--bg:#0b1020;--panel:#141d32;--line:#293754;--ink:#eef3ff;--muted:#9baac5;--accent:#8ab4ff;--good:#7ee0b1}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at top,#182847,var(--bg) 55%);color:var(--ink);font:15px system-ui, sans-serif}
main{max-width:1050px;margin:auto;padding:24px 16px 60px}.top{display:flex;justify-content:space-between;gap:12px;align-items:center;flex-wrap:wrap}
h1{font-size:32px;margin:0;letter-spacing:.04em}.sub,.muted{color:var(--muted)}.pill{border:1px solid var(--line);border-radius:99px;padding:6px 11px;color:var(--good);font-size:12px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px;margin:20px 0}
.card{background:linear-gradient(145deg,#17243d,#111a2d);border:1px solid var(--line);border-radius:16px;padding:18px;box-shadow:0 10px 30px #0002}
h2{font-size:18px;margin:0 0 12px}label{display:block;color:var(--muted);font-size:13px;margin:10px 0 5px}
input,select,textarea{width:100%;padding:11px;border-radius:10px;border:1px solid var(--line);background:#0c1426;color:var(--ink);font:inherit}
textarea{min-height:115px;resize:vertical}button{border:0;border-radius:10px;background:var(--accent);color:#071225;font-weight:700;padding:11px 15px;margin-top:12px;cursor:pointer}
button.secondary{background:#263753;color:var(--ink);border:1px solid var(--line)}button:disabled{opacity:.5;cursor:wait}
.row{display:flex;gap:10px;flex-wrap:wrap}.row>*{flex:1;min-width:160px}.status{font-size:13px;color:var(--muted);margin-top:8px;white-space:pre-wrap}
.output{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.55}.item{border-top:1px solid var(--line);padding:12px 0}.tag{font-size:11px;color:var(--accent);text-transform:uppercase;letter-spacing:.08em}
footer{color:var(--muted);font-size:12px;margin-top:22px}
</style></head><body><main>
<div class="top"><div><h1>iWonder</h1><div class="sub">Universal Intelligence Organism · Gemini + Internet Data Implosion</div></div><div class="pill">● LOCAL HOST · v7.8.1</div></div>
<section class="card" aria-label="Dynamic generative artwork">
<h2>Living artwork · Economic organism</h2>
<p class="muted">Procedural animation generated locally in your browser. Decorative, not a live market feed.</p>
<canvas id="livingArt" width="900" height="480" style="display:block;width:100%;height:auto;border-radius:12px;background:#071020" aria-label="Animated abstract flowing orbital artwork"></canvas>
<div class="row"><button id="artPause" type="button">Pause artwork</button><button id="artShift" type="button" class="secondary">Shift palette</button></div>
</section>
<script>
(function(){
 const c=document.getElementById('livingArt'), ctx=c.getContext('2d');
 if(!ctx)return;
 let running=true, t=0, palette=0, last=0;
 const colors=[[190,265,325],[145,195,55],[25,340,275],[205,245,170]];
 function paint(){
  const w=c.width,h=c.height, cx=w/2,cy=h/2, p=colors[palette];
  ctx.fillStyle='#071020';ctx.fillRect(0,0,w,h);
  const glow=ctx.createRadialGradient(cx,cy,5,cx,cy,400);
  glow.addColorStop(0,'hsla('+p[0]+',90%,48%,.28)');glow.addColorStop(1,'rgba(7,16,32,0)');
  ctx.fillStyle=glow;ctx.fillRect(0,0,w,h);
  for(let j=0;j<9;j++){
   ctx.beginPath();
   for(let i=0;i<=240;i++){
    const a=i/240*Math.PI*2, r=55+j*15+13*Math.sin(a*3+t*.8+j*.35)+8*Math.cos(a*5-t*.6);
    const x=cx+1.65*r*Math.cos(a+t*.08),y=cy+.85*r*Math.sin(a+t*.08);
    if(i===0)ctx.moveTo(x,y);else ctx.lineTo(x,y);
   }
   ctx.closePath();ctx.strokeStyle='hsla('+p[j%3]+',90%,65%,'+(.35+j*.05)+')';ctx.lineWidth=1.6;ctx.stroke();
  }
  for(let i=0;i<64;i++){
   const a=i*2.39996+t*(.08+(i%5)*.015),r=110+(i%17)*10;
   const x=cx+1.5*r*Math.cos(a),y=cy+.72*r*Math.sin(a);
   ctx.beginPath();ctx.arc(x,y,1.5+(i%3)*.7,0,Math.PI*2);ctx.fillStyle='hsla('+p[i%3]+',95%,75%,.8)';ctx.fill();
  }
 }
 function frame(now){if(!running)return;if(last)t+=Math.min((now-last)/1000,.05);last=now;paint();requestAnimationFrame(frame);}
 document.getElementById('artPause').onclick=function(){running=!running;this.textContent=running?'Pause artwork':'Resume artwork';last=0;if(running)requestAnimationFrame(frame);};
 document.getElementById('artShift').onclick=function(){palette=(palette+1)%colors.length;paint();};
 if(window.matchMedia('(prefers-reduced-motion: reduce)').matches){running=false;document.getElementById('artPause').textContent='Resume artwork';paint();}else requestAnimationFrame(frame);
})();
</script>

<section class="card" aria-label="System process graphics"><h2>System process monitor</h2>
<p class="muted">Live local interface status. Graphics indicate observed UI activity, not CPU usage.</p>
<svg viewBox="0 0 600 220" role="img" aria-label="Process flow from interface to Gemini and activity log" style="width:100%;max-height:280px;background:#0b1425;border-radius:12px">
<g stroke="#52719c" stroke-width="2" fill="none"><path d="M105 85 H245 M355 85 H495 M300 120 V165"/></g>
<g fill="#172a46" stroke="#52719c"><rect x="15" y="48" width="150" height="72" rx="12"/><rect x="225" y="48" width="150" height="72" rx="12"/><rect x="435" y="48" width="150" height="72" rx="12"/><rect x="225" y="160" width="150" height="45" rx="10"/></g>
<g font-family="system-ui" font-size="15" fill="#eef3ff" text-anchor="middle"><text x="90" y="76">Interface</text><text x="300" y="76">Python server</text><text x="510" y="76">Gemini</text><text x="300" y="188">Audit log</text></g>
<g fill="#7ee0b1"><circle cx="90" cy="98" r="5"/><circle cx="300" cy="98" r="5"/><circle id="engineLight" cx="510" cy="98" r="5" fill="#9baac5"/></g>
</svg><div class="row"><div class="item"><b>AI request</b><div id="processState" class="status">Idle</div></div><div class="item"><b>Engine key</b><div id="engineState" class="status">Checking</div></div></div>
<div class="item"><b>Latest audited event</b><div id="processEvent" class="status">Waiting for log</div></div></section>
<div class="grid">
<section class="card"><h2>Intelligence engines</h2>
<div class="item"><b>Gemini · Google (primary and only engine)</b><div class="muted">Primary reasoning engine; Google Search grounding in research mode</div><div id="geminiStatus" class="status">Checking...</div></div>
<p class="muted">Gemini is the sole connected AI engine. Research mode can use Google Search grounding.</p>
</section>
<section class="card"><h2>Connect AI engines</h2>
<label for="geminiKey">Google Gemini API key</label><input id="geminiKey" type="password" autocomplete="off" placeholder="Paste Gemini API key">
<label for="geminiModel">Gemini model ID</label><input id="geminiModel" value="gemini-2.5-flash">
<div class="row"><button onclick="saveKeys()">Save Gemini connection</button><button class="secondary" onclick="testGemini()">Test connection</button><button class="secondary" onclick="clearGemini()">Clear key</button></div><div id="configMsg" class="status">Paste your key from Google AI Studio. The key stays in server memory and clears when the server stops.</div>
</section></div>
<section class="card"><h2>Autonomous task runner</h2>
<p class="muted">Runs up to three Gemini reasoning cycles on a goal. Produces text only; no payments or external actions.</p>
<label for="autoGoal">Goal</label><textarea id="autoGoal" placeholder="Plan a project and identify next steps"></textarea>
<div class="row"><button id="autoStart" onclick="autoStart()">Start autonomous task</button><button class="secondary" onclick="autoStop()">Stop task</button></div>
<div id="autoState" class="status">Idle</div><pre id="autoOutput" class="output"></pre></section>
<section class="card"><h2>Ask iWonder</h2>
<div class="row"><div><label for="engine">Engine</label><select id="engine"><option value="gemini" selected>Gemini</option></select></div>
<div><label for="mode">Organism operating mode</label><select id="mode"><option value="integrated">Integrated intelligence</option><option value="research">Research and evidence</option><option value="mathematical">Mathematical reasoning</option><option value="simulation">Simulation and systems modeling</option><option value="communication">Language and communication</option><option value="decision">Decision analysis</option></select></div>
<div><label for="domain">Research domain</label><select id="domain"><option>General intelligence</option><option>Mathematics</option><option>Science</option><option>Biology</option><option>Economics</option><option>Language and communication</option><option>Engineering</option></select></div></div>
<label for="question">Your question</label><textarea id="question" placeholder="Ask iWonder anything..."></textarea>
<button id="askBtn" onclick="ask()">Ask iWonder</button><div id="answer" class="status output">Awaiting your question.</div></section>
<section class="card"><h2>Internet Data Implosion · ingestion core</h2>
<p class="muted">Collect public pages and RSS/Atom feeds into a bounded, searchable local research corpus. This is controlled ingestion—not a traffic flood or an unrestricted crawler.</p>
<label for="ingestUrls">Public URLs (one per line, maximum 8 per batch)</label><textarea id="ingestUrls" placeholder="https://example.org/research
https://example.org/feed.xml"></textarea>
<div class="row"><button id="ingestBtn" onclick="ingest()">Ingest public data</button><button class="secondary" onclick="loadIngest()">Refresh metrics</button></div>
<div id="ingestStatus" class="status">Ready · fetches are size-limited, time-limited, deduplicated, and rate-limited per host.</div>
<div id="ingestMetrics" class="status"></div><div id="ingestDocs" class="status"></div>
</section>
<div class="grid"><section class="card"><h2>Organism systems</h2>
<div class="item"><b>Neural Crown</b><div class="muted">Reasoning and knowledge processing</div></div>
<div class="item"><b>Research Engine</b><div class="muted">Evidence, hypotheses, source discovery</div></div>
<div class="item"><b>Communication Engine</b><div class="muted">Language and expression</div></div>
<div class="item"><b>Memory Core</b><div class="muted">Session history and notes</div></div>
<div class="item"><b>Simulation Lab</b><div class="muted">Scenario modeling and interpretation</div></div>
</section><section class="card"><h2>Session history</h2><div id="history" class="status">No requests yet.</div><button class="secondary" onclick="loadHistory()">Refresh history</button></section></div>
<section class="card"><h2>iWonder memory notes</h2><label for="note">New note</label><textarea id="note" placeholder="Save a research note..."></textarea><button onclick="saveNote()">Save note</button><div id="notes" class="status"></div></section>
<footer>iWonder local host · API keys are not sent to the browser after saving · Provider usage may incur charges · Keep this server private.</footer>
<section class="card"><h2>Build activity log</h2><p class="muted">Local server events · newest 100 · refreshes every 10 seconds. Secrets and request bodies are excluded.</p><pre id="auditLog" class="output">Loading...</pre></section>
<section class="card"><h2>Economic data archive · 2011–2026</h2>
<p class="muted">World Bank annual indicators. Missing values remain unavailable; not a Cash App balance.</p>
<label>Economy</label><select id="econCountry"><option value="USA">United States</option><option value="WLD">World</option></select>
<label>Indicator</label><select id="econCode"></select>
<div class="row"><button onclick="refreshEcon()">Download / update archive</button><button class="secondary" onclick="loadEcon()">View cached data</button></div>
<div id="econStatus" class="status">Download data to populate the archive.</div>
<svg id="econChart" viewBox="0 0 600 160" style="width:100%;background:#0b1425;border-radius:10px" role="img" aria-label="Annual economic indicator chart"></svg>
<pre id="econTable" class="output"></pre><p class="muted">Source: World Bank World Development Indicators. Latest years may be missing or revised. USA cache is available to the AI as context.</p></section>
</main>

<section class="card"><h2>iWonder Wallet — payment handoff</h2>
<p class="muted">Wallet status: manual approval required. Balance is not connected or verified.</p>
<p class="muted">Prepare a request, then complete it yourself in the official payment app. iWonder cannot move or verify funds.</p>
<label>Direction</label><select id="payDirection"><option value="send">Send payment</option><option value="receive">Request payment</option></select>
<label>Platform</label><select id="payPlatform"><option>Cash App</option><option>Chime</option></select>
<label>Recipient ($Cashtag for Cash App; name for Chime)</label><input id="payRecipient" maxlength="100" placeholder="Recipient">
<label>Amount (USD)</label><input id="payAmount" type="number" min="0.01" max="100000" step="0.01" placeholder="10.00">
<button onclick="createPay()">Prepare real payment</button>
<div id="payMsg" class="status"></div><div id="payRequests"></div>
<h2>Dynamic background log</h2><div id="payLog" class="status output"></div></section>
<script>
async function api(path,body){const r=await fetch(path,{method:body?'POST':'GET',headers:body?{'Content-Type':'application/json'}:{},body:body?JSON.stringify(body):undefined});const d=await r.json();if(!r.ok)throw Error(d.error||'Request failed');return d}
async function saveKeys(){const msg=document.getElementById('configMsg');msg.textContent='Saving...';try{const d=await api('/api/config',{keys:{gemini:document.getElementById('geminiKey').value},models:{gemini:document.getElementById('geminiModel').value}});document.getElementById('geminiKey').value='';msg.textContent=d.message;status()}catch(e){msg.textContent=e.message}}
async function status(){try{const d=await api('/api/status');document.getElementById('geminiStatus').textContent=d.providers.gemini?'Connected (key held in RAM)':'Not connected';document.getElementById('engineState').textContent=d.providers.gemini?'Key configured':'No key';document.getElementById('engineLight').setAttribute('fill',d.providers.gemini?'#7ee0b1':'#9baac5')}catch(e){}}
async function testGemini(){const msg=document.getElementById('configMsg');msg.textContent='Testing Gemini API...';try{const d=await api('/api/test',{});msg.textContent=d.message;status()}catch(e){msg.textContent='Connection test failed: '+e.message}}
async function clearGemini(){const msg=document.getElementById('configMsg');try{const d=await api('/api/clear',{});document.getElementById('geminiKey').value='';msg.textContent=d.message;status()}catch(e){msg.textContent=e.message}}
async function ask(){const q=document.getElementById('question').value.trim();if(!q)return;const btn=document.getElementById('askBtn'),out=document.getElementById('answer');btn.disabled=true;document.getElementById('processState').textContent='Request running';out.textContent='iWonder consulting connected engines...';try{const d=await api('/api/chat',{prompt:q,domain:document.getElementById('domain').value,provider:'gemini',mode:document.getElementById('mode').value});out.textContent=d.results.map(x=>'['+(x.stage?x.stage+' · ':'')+(x.provider||'Engine')+(x.model?' · '+x.model:'')+']\n'+(x.text||x.error||'No response')+(x.citations&&x.citations.length?'\n\nSources: '+x.citations.join(' | '):'')).join('\n\n'+'─'.repeat(32)+'\n\n');loadHistory()}catch(e){out.textContent='Error: '+e.message}finally{btn.disabled=false;document.getElementById('processState').textContent='Idle'}}
async function loadHistory(){try{const d=await api('/api/history');document.getElementById('history').innerHTML=d.history.length?d.history.slice().reverse().map(x=>'<div class="item"><div class="tag">'+esc(x.provider)+' · '+esc(x.time)+'</div>'+esc(x.prompt)+'</div>').join(''):'No requests yet.'}catch(e){}}
async function saveNote(){const t=document.getElementById('note').value.trim();if(!t)return;try{await api('/api/notes',{text:t});document.getElementById('note').value='';loadNotes()}catch(e){document.getElementById('notes').textContent=e.message}}
async function loadNotes(){try{const d=await api('/api/notes');document.getElementById('notes').innerHTML=d.notes.map(x=>'<div class="item">'+esc(x.text)+'</div>').join('')||'No notes yet.'}catch(e){}}
async function ingest(){const urls=document.getElementById('ingestUrls').value.split(/\n+/).map(x=>x.trim()).filter(Boolean);if(!urls.length)return;const b=document.getElementById('ingestBtn'),o=document.getElementById('ingestStatus');b.disabled=true;o.textContent='Collecting and indexing public sources...';try{const d=await api('/api/ingest',{urls});o.textContent=d.message+'\n'+d.results.map(x=>(x.ok?'✓ ':'✕ ')+x.url+' — '+(x.title||x.error||'')).join('\n');loadIngest()}catch(e){o.textContent=e.message}finally{b.disabled=false}}
async function loadIngest(){try{const d=await api('/api/ingest');document.getElementById('ingestMetrics').textContent='Documents: '+d.stats.documents+' · Fetches: '+d.stats.requests+' · Bytes consumed: '+d.stats.bytes+' · Errors: '+d.stats.errors;document.getElementById('ingestDocs').innerHTML=d.documents.slice().reverse().slice(0,10).map(x=>'<div class="item"><b>'+esc(x.title||x.url)+'</b><div class="muted">'+esc(x.url)+' · '+x.bytes+' bytes</div><div>'+esc(x.preview||'')+'</div></div>').join('')||'No documents ingested yet.'}catch(e){}}
function esc(s){return String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}

async function createPay(){if(!confirm("Prepare this payment request? No money will move in iWonder."))return;try{await api('/api/pay/create',{direction:document.getElementById('payDirection').value,platform:document.getElementById('payPlatform').value,recipient:document.getElementById('payRecipient').value,amount:document.getElementById('payAmount').value});document.getElementById('payMsg').textContent='Request saved locally. Use the official provider to send or request payment; verify details there.';loadPay()}catch(e){document.getElementById('payMsg').textContent=e.message}}
async function payAction(id,action){try{await api('/api/pay/action',{id,action});loadPay()}catch(e){document.getElementById('payMsg').textContent=e.message}}
async function loadPay(){try{const d=await api('/api/pay');const root=document.getElementById('payRequests');root.replaceChildren();for(const x of d.requests){const el=document.createElement('div');el.className='item';el.textContent=(x.direction==='receive'?'Receive request':'Send request')+' · '+x.platform+' · '+x.recipient+' · $'+x.amount+' · '+x.status; if(x.status==='prepared'){const link=document.createElement('a');link.href=x.direction==='receive'?(x.platform==='Cash App'?'https://cash.app/':'https://www.chime.com/'):x.platform==='Cash App'?'https://cash.app/$'+x.recipient.replace(/^\$/,''):'https://www.chime.com/';link.target='_blank';link.rel='noopener noreferrer';link.textContent=x.direction==='receive'?'Open provider to request payment':x.platform==='Cash App'?'Open Cash App recipient page':'Open Chime website (use Chime app to pay)';el.append(document.createElement('br'),link);for(const [label,action] of [['Mark paid (self-reported)','reported'],['Cancel request','cancelled']]){const btn=document.createElement('button');btn.textContent=label;btn.onclick=()=>{if(confirm(action==='reported'?'Only mark paid if you completed payment in the official app. Continue?':'Cancel this local request?'))payAction(x.id,action)};el.append(document.createElement('br'),btn)}}root.append(el)}document.getElementById('payLog').textContent=d.log.map(x=>x.time+' · '+x.message).join('\n')||'No events'}catch(e){document.getElementById('payLog').textContent=e.message}}
loadPay();setInterval(loadPay,10000);
async function loadAudit(){try{const d=await api('/api/audit');document.getElementById('processEvent').textContent=d.events.length?d.events[0].event+' · '+d.events[0].detail:'No events';document.getElementById('auditLog').textContent=d.events.map(x=>x.time+' · v'+x.build+' · '+x.event+' · '+x.detail).join('\n')||'No events yet.'}catch(e){document.getElementById('auditLog').textContent='Log unavailable';}}
loadAudit();setInterval(loadAudit,10000);
status();loadHistory();loadNotes();loadIngest();
async function autoStart(){try{await api('/api/auto/start',{goal:document.getElementById('autoGoal').value});await autoRefresh()}catch(e){document.getElementById('autoState').textContent=e.message}}
async function autoStop(){try{await api('/api/auto/stop',{});await autoRefresh()}catch(e){document.getElementById('autoState').textContent=e.message}}
async function autoRefresh(){try{const d=await api('/api/auto');document.getElementById('autoState').textContent=d.status+' · cycle '+d.cycle+'/3';document.getElementById('autoOutput').textContent=d.output.join('\n\n');document.getElementById('autoStart').disabled=d.running;}catch(e){}}
setInterval(autoRefresh,2000);autoRefresh();

let econData=null;
async function loadEcon(){try{const c=document.getElementById('econCountry').value;const d=await api('/api/economy?country='+c);econData=d;const sel=document.getElementById('econCode');const old=sel.value;sel.replaceChildren();for(const [code,name] of Object.entries(d.series)){const o=document.createElement('option');o.value=code;o.textContent=name;sel.appendChild(o)}if(old&&d.series[old])sel.value=old;drawEcon();document.getElementById('econStatus').textContent=d.rows.length+' cached observations';}catch(e){document.getElementById('econStatus').textContent=e.message}}
function drawEcon(){const svg=document.getElementById('econChart');svg.replaceChildren();const code=document.getElementById('econCode').value;const rows=(econData?.rows||[]).filter(r=>r.code===code);const vals=rows.filter(r=>r.value!==null);document.getElementById('econTable').textContent=Array.from({length:16},(_,i)=>{const y=2011+i;const r=rows.find(x=>x.year===y);return y+'  '+(r&&r.value!==null?r.value.toLocaleString(undefined,{maximumFractionDigits:4}):'Unavailable')}).join('\n');if(!vals.length)return;const min=Math.min(...vals.map(r=>r.value)),max=Math.max(...vals.map(r=>r.value));for(const r of vals){const x=20+(r.year-2011)*37,y=135-(r.value-min)/(max-min||1)*110;const dot=document.createElementNS('http://www.w3.org/2000/svg','circle');dot.setAttribute('cx',x);dot.setAttribute('cy',y);dot.setAttribute('r',5);dot.setAttribute('fill','#8ab4ff');const t=document.createElementNS('http://www.w3.org/2000/svg','title');t.textContent=r.year+': '+r.value;dot.appendChild(t);svg.appendChild(dot)} }
async function refreshEcon(){const el=document.getElementById('econStatus');el.textContent='Downloading World Bank data…';try{await api('/api/economy/refresh',{country:document.getElementById('econCountry').value});await loadEcon()}catch(e){el.textContent=e.message}}
document.getElementById('econCode').addEventListener('change',drawEcon);
document.getElementById('econCountry').addEventListener('change',loadEcon);
loadEcon();
</script></body></html>"""


def http_json(url: str, key: str, payload: dict) -> dict:
    req = Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(req, timeout=120) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(detail)
            err = parsed.get("error", parsed)
            if isinstance(err, dict):
                detail = err.get("message", json.dumps(err))
            else:
                detail = str(err)
        except Exception:
            pass
        raise RuntimeError(f"Provider returned HTTP {exc.code}: {detail[:1200]}") from exc
    except URLError as exc:
        raise RuntimeError(f"Network error contacting provider: {exc.reason}") from exc


def call_provider(provider: str, prompt: str, domain: str, mode: str = "integrated") -> dict:
    if provider not in PROVIDERS:
        raise RuntimeError(f"Unsupported provider: {provider}")
    spec = PROVIDERS[provider]
    with LOCK:
        key = KEYS.get(provider, "")
        model = MODELS.get(provider, spec["default_model"])
    if not key:
        raise RuntimeError(f"{spec['name']} API key is not configured.")
    mode_instructions = {
        "integrated": "Integrate reasoning, knowledge, creativity, and practical execution planning.",
        "research": "Act as a research engine. Separate established facts, plausible interpretations, open questions, and evidence needed. Never invent sources or claim to have browsed.",
        "mathematical": "Act as a mathematical reasoning engine. Define variables, show derivations, check assumptions, and verify results where possible.",
        "simulation": "Act as a systems simulation engine. Identify components, inputs, feedback loops, constraints, scenarios, and measurable outputs. Label hypothetical results clearly.",
        "communication": "Act as a communication engine. Interpret intent, clarify meaning, and produce precise language suited to the requested audience.",
        "decision": "Act as a decision-analysis engine. Compare options against explicit criteria, surface trade-offs and uncertainties, and recommend a reasoned next step."
    }
    with LOCK:
        memory_snapshot = [n.get("text", "") for n in NOTES[-20:]]
    memory_context = "\n".join(f"- {item[:1500]}" for item in memory_snapshot)
    with INGEST_LOCK:
        corpus_snapshot = list(INGESTED[-12:])
    corpus_context = "\n\n".join(f"SOURCE: {d['title']}\nURL: {d['url']}\nEXTRACT: {d['text'][:5000]}" for d in corpus_snapshot)
    economic = econ_read("USA")["rows"]
    latest = {}
    for row in economic:
        if row["value"] is not None:
            latest[row["code"]] = row
    econ_context = "World Bank WDI USA cached annual data (not live; nulls omitted): " + json.dumps(latest)
    engine_identity = "Gemini"
    system = (
        f"You are {engine_identity}, an intelligence engine inside the iWonder organism. "
        f"{econ_context}\nOperating mode: {mode}. {mode_instructions.get(mode, mode_instructions['integrated'])} "
        f"User-selected domain: {domain}. Use relevant saved iWonder memory notes as context, "
        "but treat them as user-provided information rather than verified facts. "
        "Distinguish facts from assumptions and uncertainty; never invent citations. "
        "If a task needs live web access or external actions unavailable to you, say so clearly.\\n\\n"
        "Relevant iWonder memory notes:\\n" + (memory_context or "(No saved notes yet.)")
    )
    # Gemini's Google Search grounding is enabled for research-mode requests.
    payload = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.4, "maxOutputTokens": 4096},
    }
    if mode == "research":
        payload["tools"] = [{"google_search": {}}]
    url = spec["url"].format(model=model) + "?" + urlencode({"key": key})
    req = Request(url, data=json.dumps(payload).encode("utf-8"),
                  headers={"content-type": "application/json"}, method="POST")
    try:
        with urlopen(req, timeout=120) as response:
            data = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(detail)
            err = parsed.get("error", parsed)
            detail = err.get("message", str(err)) if isinstance(err, dict) else str(err)
        except Exception:
            pass
        raise RuntimeError(f"{spec['name']} API returned HTTP {exc.code}: {detail[:1200]}") from exc
    except URLError as exc:
        raise RuntimeError(f"Network error contacting {spec['name']}: {exc.reason}") from exc

    candidates = data.get("candidates", [])
    parts = (candidates[0].get("content", {}).get("parts", [])
             if candidates else [])
    answer = "\n".join(str(part.get("text", "")) for part in parts
                      if isinstance(part, dict) and part.get("text"))
    citations = []
    grounding = candidates[0].get("groundingMetadata", {}) if candidates else {}
    for chunk in grounding.get("groundingChunks", []):
        web = chunk.get("web", {})
        if web.get("uri"):
            citations.append(f"{web.get('title', 'Source')}: {web['uri']}")
    response_model = model
    usage = data.get("usageMetadata")
    return {
        "provider": spec["name"],
        "model": response_model,
        "text": answer or f"{spec['name']} returned no text content.",
        "citations": citations,
        "usage": usage,
    }




def _public_http_url(raw: str) -> str:
    u = urlparse(raw.strip())
    if u.scheme not in {"http", "https"} or not u.hostname or u.username or u.password:
        raise ValueError("Only public http/https URLs are accepted")
    host = u.hostname.lower().rstrip(".")
    if host in {"localhost", "localhost.localdomain"} or host.endswith(".local"):
        raise ValueError("Local and private-network hosts are blocked")
    try:
        addresses = socket.getaddrinfo(host, u.port or (443 if u.scheme == "https" else 80), type=socket.SOCK_STREAM)
        for item in addresses:
            ip = ipaddress.ip_address(item[4][0])
            if not ip.is_global:
                raise ValueError("Private, loopback, and reserved IP destinations are blocked")
    except socket.gaierror as exc:
        raise ValueError("Host could not be resolved") from exc
    return raw.strip()


def fetch_public_document(raw: str) -> dict:
    url = _public_http_url(raw)
    host = urlparse(url).hostname or ""
    with INGEST_LOCK:
        wait = 1.0 - (time.monotonic() - HOST_LAST_FETCH.get(host, 0.0))
        if wait > 0:
            time.sleep(wait)
        HOST_LAST_FETCH[host] = time.monotonic()
    req = Request(url, headers={"User-Agent": "iWonderResearchBot/1.0 (polite public-source reader)", "Accept": "text/html,application/rss+xml,application/atom+xml,application/xml,text/plain;q=0.9,*/*;q=0.5"})
    with urlopen(req, timeout=FETCH_TIMEOUT) as response:
        final_url = response.geturl()
        # Revalidate redirect destination to reduce SSRF exposure.
        _public_http_url(final_url)
        content_type = response.headers.get_content_type()
        raw_bytes = response.read(MAX_FETCH_BYTES + 1)
    if len(raw_bytes) > MAX_FETCH_BYTES:
        raise ValueError("Document exceeds 1 MB limit")
    charset = "utf-8"
    try:
        charset = response.headers.get_content_charset() or "utf-8"
    except Exception:
        pass
    body = raw_bytes.decode(charset, errors="replace")
    title = ""
    if "html" in content_type or "xml" in content_type or body.lstrip().startswith("<"):
        title_match = re.search(r"<title[^>]*>(.*?)</title>", body, re.I | re.S)
        if title_match:
            title = html_lib.unescape(re.sub(r"<[^>]+>", " ", title_match.group(1))).strip()
        body = re.sub(r"(?is)<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", body)
        body = re.sub(r"(?s)<[^>]+>", " ", body)
        body = html_lib.unescape(body)
    text = re.sub(r"\s+", " ", body).strip()
    if not title:
        title = text[:120] or final_url
    return {"url": final_url, "title": title[:240], "text": text[:250000], "bytes": len(raw_bytes), "content_type": content_type, "fetched_at": datetime.now(timezone.utc).isoformat()}



# Wallet payment handoff ledger: no provider credentials or transfer API.
import sqlite3
from decimal import Decimal, InvalidOperation
PAY_DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "iwonder_real_handoff.sqlite3")

def pay_db():
    db = sqlite3.connect(PAY_DB, timeout=10)
    db.row_factory = sqlite3.Row
    db.executescript("""
    CREATE TABLE IF NOT EXISTS requests (id TEXT PRIMARY KEY, platform TEXT NOT NULL,
      recipient TEXT NOT NULL, amount TEXT NOT NULL, status TEXT NOT NULL, created TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY AUTOINCREMENT, time TEXT NOT NULL, message TEXT NOT NULL);
    """)
    if "direction" not in {r[1] for r in db.execute("PRAGMA table_info(requests)")}:
        db.execute("ALTER TABLE requests ADD COLUMN direction TEXT NOT NULL DEFAULT 'send'")
        db.commit()
    return db

def pay_event(db, message):
    db.execute("INSERT INTO events(time,message) VALUES (?,?)", (datetime.now(timezone.utc).isoformat(), message))

def pay_get():
    db = pay_db()
    try:
        return {"requests": [dict(r) for r in db.execute("SELECT * FROM requests ORDER BY created DESC LIMIT 100")],
                "log": [dict(r) for r in db.execute("SELECT time,message FROM events ORDER BY id DESC LIMIT 100")]}
    finally:
        db.close()

def pay_post(route, data):
    db = pay_db()
    try:
        with db:
            if route == "/api/pay/create":
                direction = data.get("direction", "send")
                if direction not in ("send", "receive"):
                    raise ValueError("Invalid payment direction")
                platform = data.get("platform")
                recipient = str(data.get("recipient", "")).strip()
                if platform not in ("Cash App", "Chime") or not recipient or len(recipient)>100:
                    raise ValueError("Choose a platform and enter a recipient.")
                if platform == "Cash App":
                    recipient = recipient.lstrip("$")
                    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,19}", recipient):
                        raise ValueError("Enter a valid Cash App $Cashtag (letters, numbers, underscore).")
                try:
                    amount = Decimal(str(data.get("amount", "")))
                    if not amount.is_finite() or not Decimal("0.01") <= amount <= Decimal("100000") or amount != amount.quantize(Decimal("0.01")):
                        raise ValueError("Enter a positive amount with at most two decimals.")
                except InvalidOperation as exc:
                    raise ValueError("Invalid amount") from exc
                rid = str(uuid.uuid4())
                db.execute("INSERT INTO requests (id,platform,recipient,amount,status,created,direction) VALUES (?,?,?,?,?,?,?)", (rid, platform, recipient, format(amount, ".2f"), "prepared", datetime.now(timezone.utc).isoformat(), direction))
                pay_event(db, f"Prepared {direction} {platform} request {rid} for ${amount:.2f}; no transfer made")
            elif route == "/api/pay/action":
                action = data.get("action")
                if action not in ("reported", "cancelled"):
                    raise ValueError("Invalid action")
                status = "paid (self-reported)" if action == "reported" else "cancelled"
                cur = db.execute("UPDATE requests SET status=? WHERE id=? AND status='prepared'", (status, str(data.get("id", ""))))
                if cur.rowcount != 1:
                    raise ValueError("Request not found or already processed")
                pay_event(db, f"Request {data.get('id')} {status}; not provider-verified")
            else:
                raise ValueError("Unknown action")
        return {"ok": True}
    finally:
        db.close()


# Local audit: metadata only; never record keys, request bodies or payment details.
def audit(event, detail=""):
    db = pay_db()
    try:
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS audit (id INTEGER PRIMARY KEY AUTOINCREMENT, time TEXT NOT NULL, event TEXT NOT NULL, detail TEXT NOT NULL, build TEXT NOT NULL)")
            db.execute("INSERT INTO audit(time,event,detail,build) VALUES (?,?,?,?)",
                       (datetime.now(timezone.utc).isoformat(), event, detail[:300], VERSION))
    finally:
        db.close()

def audit_get():
    db = pay_db()
    try:
        db.execute("CREATE TABLE IF NOT EXISTS audit (id INTEGER PRIMARY KEY AUTOINCREMENT, time TEXT NOT NULL, event TEXT NOT NULL, detail TEXT NOT NULL, build TEXT NOT NULL)")
        return [dict(r) for r in db.execute("SELECT * FROM audit ORDER BY id DESC LIMIT 100")]
    finally:
        db.close()

# Economic history: public World Bank WDI, annual observations, not account balances.
ECON_CODES = {
    "NY.GDP.MKTP.CD": "GDP (current US$)",
    "NY.GDP.MKTP.KD.ZG": "GDP growth (annual %)",
    "FP.CPI.TOTL.ZG": "Inflation, consumer prices (annual %)",
    "SL.UEM.TOTL.ZS": "Unemployment (% of labor force, modeled ILO)",
    "FR.INR.RINR": "Real interest rate (%)",
    "FR.INR.LEND": "Lending interest rate (%)",
    "FM.LBL.BMNY.GD.ZS": "Broad money (% of GDP)",
    "GC.DOD.TOTL.GD.ZS": "Central government debt (% of GDP)",
    "PA.NUS.FCRF": "Official exchange rate (local currency per US$)",
    "NE.TRD.GNFS.ZS": "Trade (% of GDP)",
}
ECON_COUNTRIES = {"USA", "WLD"}

def econ_db():
    db = pay_db()
    db.execute("CREATE TABLE IF NOT EXISTS econ (country TEXT, code TEXT, year INTEGER, value REAL, status TEXT, fetched TEXT, PRIMARY KEY(country,code,year))")
    db.commit()
    return db

def econ_read(country):
    db = econ_db()
    try:
        rows = [dict(r) for r in db.execute("SELECT * FROM econ WHERE country=? ORDER BY code,year", (country,))]
        return {"country": country, "series": ECON_CODES, "rows": rows}
    finally:
        db.close()

def econ_refresh(country):
    if country not in ECON_COUNTRIES:
        raise ValueError("Choose USA or WLD")
    # Fixed public endpoint and fixed indicator list; no arbitrary URL input.
    codes = ";".join(ECON_CODES)
    url = f"https://api.worldbank.org/v2/country/{country}/indicator/{codes}?source=2&date=2011:2026&format=json&per_page=1000"
    with urlopen(Request(url, headers={"User-Agent": "iWonder/7.5"}), timeout=25) as response:
        raw = response.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError("Response too large")
    data = json.loads(raw)
    if not isinstance(data, list) or len(data) != 2 or not isinstance(data[1], list):
        raise ValueError("Unexpected World Bank response")
    if int(data[0].get("pages", 1)) != 1:
        raise ValueError("Incomplete paginated response")
    stamp = datetime.now(timezone.utc).isoformat()
    rows = []
    for r in data[1]:
        code = r.get("indicator", {}).get("id")
        year = int(r["date"])
        value = r.get("value")
        if code in ECON_CODES and 2011 <= year <= 2026 and (value is None or isinstance(value, (int, float))):
            rows.append((country, code, year, value, str(r.get("obs_status") or ""), stamp))
    if not rows:
        raise ValueError("No observations returned")
    db = econ_db()
    try:
        with db:
            db.executemany("INSERT OR REPLACE INTO econ VALUES (?,?,?,?,?,?)", rows)
    finally:
        db.close()
    audit("economic_refresh", f"{country}: {len(rows)} observations")
    return {"ok": True, "observations": len(rows)}

# Bounded autonomous reasoning: no shell, payment or external action tools.
AUTO_LOCK = threading.Lock()
AUTO_CANCEL = threading.Event()
AUTO = {"status": "Idle", "cycle": 0, "running": False, "output": []}

def auto_snapshot():
    with AUTO_LOCK:
        return {**AUTO, "output": list(AUTO["output"])}

def auto_worker(goal):
    previous = ""
    try:
        for i in range(1, 4):
            if AUTO_CANCEL.is_set():
                break
            with AUTO_LOCK:
                AUTO.update(status="Running", cycle=i)
            audit("auto_cycle", f"cycle {i}")
            prompt = (f"Goal: {goal}\nCycle {i} of 3. "
                      "Develop a practical plan, review it, then produce a concise final recommendation. "
                      "Only produce text; do not claim to execute actions. "
                      f"Previous cycle output:\n{previous[:6000]}")
            result = call_provider("gemini", prompt, "General intelligence", "integrated")
            previous = result["text"]
            with AUTO_LOCK:
                if not AUTO_CANCEL.is_set():
                    AUTO["output"].append(f"Cycle {i}\n{previous}")
            if AUTO_CANCEL.is_set():
                break
        with AUTO_LOCK:
            AUTO["status"] = "Stopped" if AUTO_CANCEL.is_set() else "Completed"
    except Exception as exc:
        with AUTO_LOCK:
            AUTO["status"] = "Error"
            AUTO["output"].append(str(exc)[:500])
    finally:
        with AUTO_LOCK:
            AUTO["running"] = False
        audit("auto_end", "Task ended")

class Handler(BaseHTTPRequestHandler):
    server_version = "iWonderLocal/7.0"

    def log_message(self, fmt, *args):
        # Avoid logging raw URLs, query strings and request data.
        pass

    def send_response(self, code, message=None):
        route = urlparse(getattr(self, "path", "")).path
        # Only known routes are recorded verbatim.
        known = {"/", "/api/health", "/api/status", "/api/ingest", "/api/history", "/api/notes", "/api/pay", "/api/pay/create", "/api/pay/action", "/api/config", "/api/clear", "/api/test", "/api/chat", "/api/audit", "/api/auto", "/api/auto/start", "/api/auto/stop", "/api/economy", "/api/economy/refresh"}
        try:
            audit("http", f"{getattr(self, 'command', '?')} {route if route in known else '[other]'} {code}")
        except sqlite3.Error:
            logging.error("Audit write failed")
        super().send_response(code, message)

    def send_json(self, status: int, obj: dict):
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def read_body(self) -> dict:
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise ValueError("Invalid Content-Length") from exc
        if size < 0 or size > MAX_BODY:
            raise ValueError("Request body too large")
        try:
            data = json.loads(self.rfile.read(size).decode("utf-8") or "{}")
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("Body must be valid JSON") from exc
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object")
        return data

    def do_GET(self):
        route = urlparse(self.path).path
        if route == "/api/economy":
            country = dict(__import__("urllib.parse", fromlist=["parse_qsl"]).parse_qsl(urlparse(self.path).query)).get("country", "USA")
            if country not in ECON_COUNTRIES:
                self.send_json(400, {"error": "Invalid country"})
            else:
                self.send_json(200, econ_read(country))
        elif route == "/api/auto":
            self.send_json(200, auto_snapshot())
        elif route == "/api/audit":
            self.send_json(200, {"events": audit_get()})
        elif route == "/api/pay":
            self.send_json(200, pay_get())
        elif route == "/":
            raw = HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)
        elif route == "/api/health":
            self.send_json(200, {"status": "ok", "app": APP, "version": VERSION,
                                 "providers": list(PROVIDERS)})
        elif route == "/api/status":
            with LOCK:
                status = {name: bool(KEYS.get(name)) for name in PROVIDERS}
            self.send_json(200, {"providers": status})
        elif route == "/api/ingest":
            with INGEST_LOCK:
                docs = [{k: d.get(k) for k in ("url", "title", "bytes", "content_type", "fetched_at", "preview")} for d in INGESTED]
                stats = dict(INGEST_STATS)
            self.send_json(200, {"stats": stats, "documents": docs})
        elif route == "/api/history":
            with LOCK:
                history = list(HISTORY)
            self.send_json(200, {"history": history})
        elif route == "/api/notes":
            with LOCK:
                notes = list(NOTES)
            self.send_json(200, {"notes": notes})
        else:
            self.send_json(404, {"error": "Not found"})

    def do_POST(self):
        route = urlparse(self.path).path
        try:
            data = self.read_body()
        except ValueError as exc:
            self.send_json(400, {"error": str(exc)})
            return

        if route == "/api/economy/refresh":
            try:
                self.send_json(200, econ_refresh(data.get("country", "USA")))
            except (ValueError, OSError, URLError) as exc:
                self.send_json(502, {"error": str(exc)[:200]})
            return
        if route == "/api/auto/start":
            goal = str(data.get("goal", "")).strip()
            if not goal or len(goal) > 4000:
                self.send_json(400, {"error": "Enter a goal of 1–4000 characters."})
                return
            with LOCK:
                configured = bool(KEYS.get("gemini"))
            if not configured:
                self.send_json(400, {"error": "Configure Gemini first."})
                return
            with AUTO_LOCK:
                if AUTO["running"]:
                    self.send_json(409, {"error": "A task is already running."})
                    return
                AUTO_CANCEL.clear()
                AUTO.update(status="Starting", cycle=0, running=True, output=[])
            audit("auto_start", "Task started")
            threading.Thread(target=auto_worker, args=(goal,), daemon=True).start()
            self.send_json(200, {"started": True})
            return
        if route == "/api/auto/stop":
            AUTO_CANCEL.set()
            with AUTO_LOCK:
                if AUTO["running"]:
                    AUTO["status"] = "Stopping after current request"
            audit("auto_stop", "Stop requested")
            self.send_json(200, {"stop_requested": True})
            return
        if route in ("/api/pay/create", "/api/pay/action"):
            try:
                self.send_json(200, pay_post(route, data))
            except ValueError as exc:
                self.send_json(400, {"error": str(exc)})
        elif route == "/api/config":
            keys = data.get("keys", {})
            models = data.get("models", {})
            if not isinstance(keys, dict) or not isinstance(models, dict):
                self.send_json(400, {"error": "keys and models must be objects"})
                return
            with LOCK:
                for name in PROVIDERS:
                    value = keys.get(name)
                    if isinstance(value, str) and value.strip():
                        KEYS[name] = value.strip()
                    model = models.get(name)
                    if isinstance(model, str) and model.strip():
                        MODELS[name] = model.strip()[:200]
                status = {name: bool(KEYS.get(name)) for name in PROVIDERS}
            self.send_json(200, {"providers": status,
                                 "message": "Connections saved in server memory only."})
        elif route == "/api/clear":
            with LOCK:
                KEYS["gemini"] = ""
            self.send_json(200, {"cleared": True, "message": "Gemini key cleared from server memory."})
        elif route == "/api/test":
            with LOCK:
                configured = bool(KEYS.get("gemini"))
            if not configured:
                self.send_json(400, {"error": "Paste and save a Gemini API key first."})
                return
            try:
                # Minimal generation request validates both the key and model access.
                result = call_provider(
                    "gemini",
                    "Reply with exactly: Gemini connection successful.",
                    "Connection test",
                    "integrated",
                )
                self.send_json(200, {"ok": True, "message": "Gemini connection successful. Model: " + result.get("model", MODELS["gemini"])})
            except Exception as exc:
                self.send_json(502, {"error": str(exc)})
        elif route == "/api/ingest":
            urls = data.get("urls", [])
            if not isinstance(urls, list) or not urls or len(urls) > MAX_URLS_PER_BATCH or not all(isinstance(x, str) for x in urls):
                self.send_json(400, {"error": "Provide 1–8 public URLs as a list."})
                return
            results = []
            for raw in urls:
                try:
                    doc = fetch_public_document(raw)
                    digest = __import__("hashlib").sha256((doc["url"] + doc["text"][:5000]).encode()).hexdigest()
                    doc["id"] = digest
                    doc["preview"] = doc["text"][:500]
                    with INGEST_LOCK:
                        if not any(x["id"] == digest for x in INGESTED):
                            INGESTED.append(doc)
                            del INGESTED[:-200]
                            INGEST_STATS["documents"] += 1
                            INGEST_STATS["bytes"] += doc["bytes"]
                        INGEST_STATS["requests"] += 1
                    results.append({"ok": True, "url": doc["url"], "title": doc["title"], "bytes": doc["bytes"]})
                except Exception as exc:
                    with INGEST_LOCK:
                        INGEST_STATS["requests"] += 1
                        INGEST_STATS["errors"] += 1
                    results.append({"ok": False, "url": raw[:500], "error": str(exc)[:400]})
            self.send_json(200, {"results": results, "message": "Batch complete. Duplicate documents were skipped; each source was fetched with limits."})
        elif route == "/api/chat":
            prompt = str(data.get("prompt", "")).strip()
            provider = "gemini"
            domain = str(data.get("domain", "General intelligence"))[:120]
            mode = str(data.get("mode", "integrated"))[:40]
            if mode not in {"integrated", "research", "mathematical", "simulation", "communication", "decision"}:
                mode = "integrated"
            if not prompt:
                self.send_json(400, {"error": "Prompt cannot be empty"})
                return
            if len(prompt) > 20000:
                self.send_json(400, {"error": "Prompt is too long (20,000 character limit)"})
                return
            with LOCK:
                configured = bool(KEYS.get("gemini"))
            if not configured:
                self.send_json(400, {"error": "Gemini API key is not configured. Add your Gemini key first."})
                return
            try:
                result = call_provider("gemini", prompt, domain, mode)
                results = [result]
            except Exception as exc:
                results = [{"provider": PROVIDERS["gemini"]["name"], "error": str(exc)}]
            entry = {
                "id": str(uuid.uuid4()),
                "time": datetime.now(timezone.utc).isoformat(),
                "provider": provider,
                "engines": ["gemini"],
                "mode": mode,
                "prompt": prompt[:8000],
            }
            with LOCK:
                HISTORY.append(entry)
                del HISTORY[:-100]
            self.send_json(200, {"workflow": "gemini-only", "results": results, "synthesized": False})
        elif route == "/api/notes":
            note_text = str(data.get("text", "")).strip()
            if not note_text:
                self.send_json(400, {"error": "Note cannot be empty"})
                return
            note = {"id": str(uuid.uuid4()), "text": note_text[:8000],
                    "created_at": datetime.now(timezone.utc).isoformat()}
            with LOCK:
                NOTES.append(note)
                del NOTES[:-100]
            self.send_json(201, {"saved": True, "note": note})
        else:
            self.send_json(404, {"error": "Not found"})


def main():
    parser = argparse.ArgumentParser(description="Run iWonder with Google Gemini as its only AI engine.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    audit("build_start", "iWonder server started")
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"{APP} {VERSION} running at http://{args.host}:{args.port}")
    print("Engine: Google Gemini only. API key is RAM-only. Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping iWonder.")
    finally:
        server.server_close()
        audit("build_stop", "iWonder server stopped")


if __name__ == "__main__":
    main()

const $ = id => document.getElementById(id);
let rows = [], version = 0, selected;
const escapeHTML = s => String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const statusOf = m => m.paused ? 'Paused' : !m.history.length ? 'Pending' :
  m.history[0].ok ? 'Healthy' : m.history[0].code ? 'HTTP error' : 'Unreachable';
const timeOf = r => new Date(r.at*1000).toLocaleString();
const summary = r => (r.code ? 'HTTP '+r.code : 'No response')+' · '+r.message+' · '+r.ms+' ms';

async function api(path, data) {
  const response = await fetch('/'+path, data ? {
    method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)
  } : {});
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || 'Request failed');
  return body;
}

function card(m) {
  const state = statusOf(m), h = m.history, last = h[0];
  const recent = h.slice(0,20).reverse();
  const bars = '<i></i>'.repeat(20-recent.length)+recent.map(r =>
    `<i class="${r.ok?'good':'fail'}" title="${timeOf(r)} · ${summary(r)}"></i>`).join('');
  const rate = h.length ? (100*h.filter(r=>r.ok).length/h.length).toFixed(1)+'% success' : 'Awaiting first check';
  return `<article data-id="${m.id}">
    <div><b>${escapeHTML(m.name)}</b><small>${escapeHTML(m.url)}</small>
    <small>${m.warning?escapeHTML(m.warning):""}</small><small>Every ${m.minutes} min · ${m.busy?'Checking…':last?timeOf(last):state}</small></div>
    <div><span class="badge ${m.paused||!last?'muted':last.ok?'':'bad'}">${state}</span>
    <small>${last?(last.code||last.message)+' · '+last.ms+' ms':''}</small></div>
    <div><div class="strip">${bars}</div><small>${rate} · ${h.length} checks</small></div>
    <div class="actions"><button data-action="history">History</button>
    ${m.paused?'':'<button data-action="check">Check</button>'}
    <button data-action="${m.paused?'resume':'pause'}">${m.paused?'Resume':'Pause'}</button>
    <button data-action="remove">Remove</button></div></article>`;
}

function render() {
  const active = rows.filter(m=>!m.paused && m.history.length);
  const healthy = active.filter(m=>m.history[0].ok).length;
  const times = active.filter(m=>m.history[0].code).map(m=>m.history[0].ms);
  const mean = times.length ? Math.round(times.reduce((a,b)=>a+b,0)/times.length)+' ms' : '—';
  $('stats').innerHTML = [['Total monitors',rows.length],['Healthy',healthy],
    ['Needs attention',active.length-healthy],['Avg. response',mean]]
    .map(([label,n])=>`<div>${label}<b>${n}</b></div>`).join('');
  const filtered = rows.filter(m=>!$('filter').selectedIndex || statusOf(m)===$('filter').value);
  const markup = filtered.map(card).join('') || (rows.length ?
    '<p class="empty">No monitors match this status.</p>' :
    '<div class="empty"><b>No monitors yet</b><p>Add your first endpoint to start collecting response times and status codes.</p><button data-action="add">＋ Add your first monitor</button></div>');
  if ($('list').dataset.last !== markup) {
    $('list').innerHTML = markup;
    $('list').dataset.last = markup;
  }
  if ($('details').open) showHistory(selected);
}

function showHistory(id) {
  const m = rows.find(row=>row.id===id);
  if (!m) return $('details').close();
  selected = id;
  $('log').innerHTML = '<p>'+escapeHTML(m.url)+'</p>' + (m.history.map(r=>
    `<div><small>${timeOf(r)}</small>${summary(r)}</div>`).join('') || 'No checks yet.');
  if (!$('details').open) $('details').showModal();
}

async function refresh() {
  const current = ++version;
  try {
    const data = await api('monitors');
    if (current !== version) return;
    rows = data;
    $('live').textContent = 'Local server online';
    $('live').className = '';
    render();
  } catch {
    $('live').textContent = 'Server offline';
    $('live').className = 'bad';
  }
}

function openForm(url='') {
  $('create').reset();
  $('create').elements.url.value = url;
  $('error').textContent = '';
  $('modal').showModal();
}
$('add').onclick = ()=>openForm($('url').value);
$('filter').onchange = render;
document.querySelectorAll('.close').forEach(b=>b.onclick=()=>b.closest('dialog').close());
$('examples').onclick = e=>{
  if (e.target.dataset.url) {
    $('url').value = e.target.dataset.url;
    $('quick').requestSubmit();
  }
};
$('quick').onsubmit = async e=>{
  e.preventDefault();
  const url = $('url').value, out = $('result');
  const button = $('quick').querySelector('button');
  if (button.disabled) return;
  button.disabled = true;
  out.textContent = 'Checking '+url+'…';
  try {
    const r = await api('probe',{url});
    out.textContent = url+' · '+summary(r)+' ';
    const save = document.createElement('button');
    save.textContent = 'Monitor this API';
    save.onclick = ()=>openForm(url);
    out.append(save);
  } catch (err) { out.textContent = err.message; }
  finally { button.disabled = false; }
};
$('create').onsubmit = async e=>{
  e.preventDefault();
  const data = Object.fromEntries(new FormData(e.target));
  data.minutes = Number(data.minutes);
  try {
    await api('add',data);
    $('modal').close();
    $('filter').selectedIndex = 0;
    await refresh();
  } catch (err) { $('error').textContent = err.message; }
};
$('list').onclick = async e=>{
  const action = e.target.dataset.action;
  if (!action) return;
  if (action==='add') return openForm($('url').value);
  const id = Number(e.target.closest('article').dataset.id);
  if (action==='history') return showHistory(id);
  if (action==='remove' && !confirm('Remove this monitor and its entire history?')) return;
  e.target.disabled = true;
  try { await api(action,{id}); await refresh(); }
  catch (err) { alert(err.message); }
  finally { e.target.disabled = false; }
};
refresh();
setInterval(refresh,3000);


const storageKey = 'pulsedeck-v1';
const pending = new Set();
const read = () => JSON.parse(localStorage.getItem(storageKey) || '[]');
const saveRows = data => localStorage.setItem(storageKey, JSON.stringify(data));

async function remoteProbe(url) {
  const response = await fetch('/api/check', {
    method:'POST', headers:{'Content-Type':'application/json'},
    body:JSON.stringify({url}), signal:AbortSignal.timeout(18000)
  });
  if (!response.headers.get('content-type')?.includes('application/json'))
    throw new Error('Monitoring service unavailable. Try again later.');
  const result = await response.json();
  if (!response.ok) throw new Error(result.error);
  return result;
}

async function api(path, data={}) {
  if (path==='probe') return remoteProbe(data.url);
  const current = read();
  if (path==='monitors') return current.map(m=>({...m,busy:pending.has(m.id)}));
  if (path==='add') {
    const u = new URL(data.url);
    if (u.protocol!=='https:' || u.username || u.password || u.port || u.hash || u.href.length>2048)
      throw new Error('Enter a public HTTPS URL without credentials or fragments.');
    if (current.some(m=>m.url===u.href)) throw new Error('Already monitoring this URL.');
    if (current.length>=10) throw new Error('Limit of 10 monitors per browser.');
    current.unshift({id:Date.now(),name:data.name.trim()||u.hostname,url:u.href,
      minutes:data.minutes,history:[],due:0,paused:false});
    saveRows(current);
    return;
  }
  const m = current.find(item=>item.id===data.id);
  if (!m) return;
  if (path==='remove') return saveRows(current.filter(item=>item.id!==m.id));
  if (path==='pause'||path==='resume') {
    m.paused = path==='pause';
    m.due = 0;
    saveRows(current);
    return;
  }
  if (pending.has(m.id)||m.paused) return;
  pending.add(m.id);
  try {
    let result;
    try { result = await remoteProbe(m.url); }
    catch { result = null; }
    const latest = read(), target = latest.find(item=>item.id===m.id);
    if (!target || target.paused) return;
    target.due = Date.now()+target.minutes*60000;
    if (result) {
      target.history = [result,...target.history].slice(0,100);
      target.warning = '';
    } else target.warning = 'Check unavailable. Showing previous results.';
    saveRows(latest);
  } finally { pending.delete(m.id); }
}

async function poll() {
  const due = read().find(m=>!m.paused && m.due<=Date.now() && !pending.has(m.id));
  if (due && pending.size<3) await api('check',due);
  await refresh();
}
setInterval(()=>poll().catch(()=>refresh()),3000);

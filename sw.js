const CACHE='twstock-market-monitor-v100';
const FILES=['./','./index.html','./styles.css?v=20600','./app.js?v=20700','./market-monitor.js?v=10000','./manifest.webmanifest','./data/market_monitor.json','./supabase-config.js'];
self.addEventListener('install',e=>e.waitUntil(caches.open(CACHE).then(c=>c.addAll(FILES)).then(()=>self.skipWaiting())));
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{
 if(e.request.method!=='GET')return;
 const u=new URL(e.request.url);
 // Browser extensions and non-HTTP schemes are outside this PWA's cache scope.
 if((u.protocol!=='http:'&&u.protocol!=='https:')||u.origin!==self.location.origin)return;
 if(u.pathname.includes('/data/history/')||u.pathname.endsWith('/data/latest.json')||u.pathname.endsWith('/data/status.json')||u.pathname.endsWith('/data/ranking.json')||u.pathname.includes('/data/')&&u.pathname.endsWith('.json')){
  e.respondWith(fetch(e.request,{cache:'no-store'}));return;
 }
 e.respondWith(caches.match(e.request).then(hit=>hit||fetch(e.request).then(res=>{
  if(res.ok&&res.type==='basic'){const copy=res.clone();caches.open(CACHE).then(c=>c.put(e.request,copy));}
  return res;
 }).catch(()=>caches.match('./index.html'))));
});

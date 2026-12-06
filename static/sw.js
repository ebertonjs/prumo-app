// Prumo: só deixa o app instalável. Nada de dados é guardado no aparelho.
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', e => {
  if (e.request.mode !== 'navigate') return;
  e.respondWith(fetch(e.request).catch(() => new Response(
    '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Prumo</title><body style="font:16px system-ui;background:#0b0e1a;color:#eef1fb;display:grid;place-items:center;min-height:100vh;margin:0;text-align:center;padding:24px"><div><h1>Sem conexão</h1><p>Não consegui falar com o seu servidor Prumo. Confira a internet e tente de novo.</p><button onclick="location.reload()" style="font:inherit;padding:12px 20px;border-radius:10px;border:0;background:#a78bfa">Tentar de novo</button></div>',
    {headers: {'content-type': 'text/html; charset=utf-8'}})));
});

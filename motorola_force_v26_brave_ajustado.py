# -*- coding: utf-8 -*-
"""
Digital Force Bag V26 (Flask, Python 3.9+), sem aplicativo Calculadora.

Rodar:   pip install flask && python motorola_force_v26.py
Abrir:   http://IP-DO-PC:5000   (para instalar como app precisa de HTTPS)
Ajustar: /admin?key=1234        (troque a chave com a variável ADMIN_KEY)

Como funciona: em cada uma das duas primeiras telas, arraste para a esquerda
a partir de um dos nove primeiros apps para selecionar o dígito daquela tela.
O terceiro painel contém Notas e Relógio. O Force usa os dígitos selecionados
nas duas primeiras telas, ou os primeiros 1/2 algarismos dos segundos ao pausar
o cronômetro. Quatro toques em uma área vazia da primeira tela permitem trocar
o papel de parede. Segure os indicadores de página para apagar a sequência.
"""
import hmac
import json
import os
import struct
import zlib
from functools import lru_cache
from html import escape

from flask import Flask, Response, jsonify, request

app = Flask(__name__)
BASE = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE, "config.json")
ADMIN_KEY = os.environ.get("ADMIN_KEY", "1234")

DEFAULT_CONFIG = {
    "forced_movie": "Shrek",
    "digits": 2,  # 1 ou 2
    "auto_scroll": False,  # rolar sozinho até o filme forçado
    # Ordem de numeração: 1 = primeiro da lista, 2 = segundo...
    "numbered": ["youtube", "spotify", "tiktok", "settings", "brave",
                 "chatgpt", "telegramx", "instagram", "whatsapp"],
    # Layout das abas (a última aba tem o Bloco de notas)
    "pages": [
        ["playstore", "youtube", "spotify", "tiktok", "files", "settings", "brave", "chatgpt", "pinterest"],
        ["telegramx", "claude", "instagram", "whatsapp", "maps", "gmail", "drive", "calendar", "chrome"],
        ["notes", "stopwatch"],
    ],
    "movies": [
        "Titanic", "Avatar", "Vingadores: Ultimato", "O Rei Leão", "Matrix",
        "Forrest Gump", "Gladiador", "Homem-Aranha",
        "Batman: O Cavaleiro das Trevas", "O Poderoso Chefão", "Pulp Fiction",
        "Clube da Luta", "Jurassic Park", "De Volta para o Futuro",
        "Star Wars", "Indiana Jones", "O Senhor dos Anéis", "Harry Potter",
        "Piratas do Caribe", "Toy Story", "Procurando Nemo", "Os Incríveis",
        "Up: Altas Aventuras", "Divertida Mente", "Frozen", "Moana", "Encanto",
        "Carros", "Ratatouille", "WALL-E", "Monstros S.A.", "Madagascar",
        "Kung Fu Panda", "Como Treinar o seu Dragão", "A Era do Gelo",
        "Meu Malvado Favorito", "Aladdin", "A Bela e a Fera",
        "A Pequena Sereia", "Mulan", "Tarzan", "Pocahontas", "Coringa",
        "Interestelar", "A Origem", "O Show de Truman", "Cidade de Deus",
        "Tropa de Elite", "Central do Brasil", "O Auto da Compadecida",
        "Ainda Estou Aqui", "Parasita", "Oppenheimer", "Barbie",
        "Top Gun: Maverick", "Velozes e Furiosos", "Missão: Impossível",
        "John Wick", "Duro de Matar", "Rambo", "Rocky",
        "O Exterminador do Futuro", "Alien", "Predador", "Blade Runner",
        "Mad Max: Estrada da Fúria", "Esqueceram de Mim",
        "Todo Mundo em Pânico", "As Branquelas", "Gente Grande",
        "Débi & Lóide", "O Máskara", "Todo Poderoso", "Click",
        "Querido John", "Diário de uma Paixão", "A Culpa É das Estrelas",
        "Dirty Dancing", "Ghost", "Uma Linda Mulher", "O Diabo Veste Prada",
        "Meninas Malvadas", "Mamma Mia!", "La La Land", "Bohemian Rhapsody",
        "O Rei do Show", "Um Sonho de Liberdade", "A Lista de Schindler",
        "O Resgate do Soldado Ryan", "Cães de Aluguel", "Django Livre",
        "Bastardos Inglórios", "Kill Bill", "O Silêncio dos Inocentes",
        "Seven", "Ilha do Medo", "O Iluminado", "It: A Coisa",
        "Invocação do Mal", "Pânico", "Tubarão", "Os Goonies", "E.T.",
        "Gravidade", "Perdido em Marte", "Duna", "O Lobo de Wall Street",
        "Whiplash", "Cisne Negro", "Ford vs Ferrari", "Que Horas Ela Volta?",
    ],
}


def load_config():
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, encoding="utf-8") as f:
                cfg.update(json.load(f))
        except (ValueError, OSError):
            pass
    return cfg


def save_config(cfg):
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------- PWA ----
@lru_cache(maxsize=4)
def make_icon(size):
    """Ícone PNG gerado só com a biblioteca padrão (sem Pillow)."""
    c = size / 2.0
    raw = bytearray()
    for y in range(size):
        raw.append(0)
        for x in range(size):
            t = (x * 0.55 + y * 0.45) / size
            r = 12 + 230 * t ** 2.2
            g = 10 + 90 * t ** 2.8
            b = 10 + 30 * t ** 3
            d = (((x - c) ** 2 + (y - c) ** 2) ** 0.5) / size
            ring = max(0.0, min(1.0, (0.03 - abs(d - 0.2)) / 0.006))
            dot = max(0.0, min(1.0, (0.07 - d) / 0.006))
            a = max(ring, dot)
            raw += bytes((int(r + (245 - r) * a), int(g + (245 - g) * a),
                          int(b + (245 - b) * a)))

    def chunk(tag, data):
        body = tag + data
        return (struct.pack(">I", len(data)) + body +
                struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    return (b"\x89PNG\r\n\x1a\n" +
            chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 6)) +
            chunk(b"IEND", b""))


@app.route("/icon-<int:size>.png")
def icon(size):
    return Response(make_icon(192 if size < 300 else 512), mimetype="image/png")


@app.route("/manifest.json")
def manifest():
    return jsonify({
        "name": "Digital Force Bag", "short_name": "DFB", "start_url": "/",
        "display": "standalone", "orientation": "portrait",
        "background_color": "#0b0908", "theme_color": "#0b0908",
        "icons": [
            {"src": "/icon-192.png", "sizes": "192x192", "type": "image/png",
             "purpose": "any maskable"},
            {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png",
             "purpose": "any maskable"},
        ],
    })


SW_JS = r"""
const CACHE_NAME = 'dfb-v26-offline';
const CORE_URLS = ['/', '/manifest.json', '/icon-192.png', '/icon-512.png', '/api/config'];

self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    // The app shell is required for installation; optional data/icons are best effort.
    await cache.add('/');
    await Promise.all(CORE_URLS.filter(url => url !== '/').map(async url => {
      try {
        const response = await fetch(url, {cache: 'reload'});
        if (response && response.ok) await cache.put(url, response);
      } catch (_) {}
    }));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter(key => (key.startsWith('motorola-force-') || key.startsWith('dfb-')) && key !== CACHE_NAME)
      .map(key => caches.delete(key)));
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', event => {
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin || url.pathname.startsWith('/admin') || url.pathname === '/sw.js') return;

  if (request.mode === 'navigate' || url.pathname === '/') {
    event.respondWith((async () => {
      const cache = await caches.open(CACHE_NAME);
      try {
        const response = await fetch(request);
        if (response && response.ok) await cache.put('/', response.clone());
        return response;
      } catch (_) {
        return (await cache.match('/')) || Response.error();
      }
    })());
    return;
  }

  if (url.pathname === '/api/config') {
    event.respondWith((async () => {
      const cache = await caches.open(CACHE_NAME);
      try {
        const response = await fetch(request);
        if (response && response.ok) await cache.put('/api/config', response.clone());
        return response;
      } catch (_) {
        return (await cache.match('/api/config')) || new Response('{}', {
          headers: {'Content-Type': 'application/json'}
        });
      }
    })());
    return;
  }

  event.respondWith((async () => {
    const cache = await caches.open(CACHE_NAME);
    const cached = await cache.match(request);
    if (cached) return cached;
    try {
      const response = await fetch(request);
      if (response && response.ok) await cache.put(request, response.clone());
      return response;
    } catch (_) {
      return cached || Response.error();
    }
  })());
});
"""


@app.route("/sw.js")
def sw():
    resp = Response(SW_JS, mimetype="application/javascript")
    resp.headers["Cache-Control"] = "no-cache"
    resp.headers["Service-Worker-Allowed"] = "/"
    return resp


@app.route("/api/config")
def api_config():
    resp = jsonify(load_config())
    resp.headers["Cache-Control"] = "no-store"
    return resp


# -------------------------------------------------------------- Admin ----
ADMIN_HTML = r'''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Admin</title>
<style>body{font-family:system-ui,sans-serif;background:#111;color:#eee;max-width:520px;margin:24px auto;padding:0 16px}
input,select,textarea,button{width:100%;padding:12px;margin:6px 0 16px;border-radius:10px;border:1px solid #444;background:#1c1c1e;color:#fff;font-size:16px}
button{background:#ff6a1f;border:0;font-weight:600}label{font-size:14px;color:#aaa}.ok{color:#5ddc7a}



/* V7: refinamento de interação e superfícies nativas */
.notes-app{background:#111214!important;color:#e8e9ed!important}
.notes-toolbar{height:calc(62px + env(safe-area-inset-top));padding-left:12px;padding-right:12px;background:#111214!important;border-bottom:1px solid rgba(255,255,255,.045)!important}
.notes-toolbar-title{font-size:19px!important;font-weight:600!important;letter-spacing:-.2px}
.notes-icon-btn{width:42px;height:42px;border-radius:50%;color:#c8cbd2!important}
.notes-icon-btn:active{background:#303238!important}
.notes-scroll{padding:14px 18px calc(env(safe-area-inset-bottom) + 90px)!important}
.notes-heading{font-size:23px!important;line-height:30px!important;font-weight:600!important;margin:8px 2px 17px!important;letter-spacing:-.3px!important}
.notes-search{height:48px!important;margin-bottom:23px!important;border-radius:26px!important;background:#24262b!important;border:1px solid #303238!important;padding:0 15px!important}
.notes-search input{font-size:14px!important}
.notes-section-label{font-size:12px!important;text-transform:uppercase;letter-spacing:.65px!important;color:#969aa4!important;margin:0 4px 9px!important}
.note-card{border-radius:12px!important;padding:15px 16px 13px!important;background:#1b1d21!important;border:1px solid #2b2e35!important;box-shadow:0 1px 2px rgba(0,0,0,.22)!important}
.note-card-title{font-size:16px!important;line-height:22px!important;font-weight:600!important;margin-bottom:5px!important}
.note-card-preview{font-size:13px!important;line-height:19px!important;color:#aeb2bb!important;-webkit-line-clamp:4!important}
.note-card-meta{margin-top:11px!important;font-size:11px!important;color:#858b96!important}
.note-card-pin{margin-left:auto;color:#d5a27a;font-size:12px;font-weight:600}
.notes-fab{right:19px!important;bottom:calc(env(safe-area-inset-bottom) + 22px)!important;width:54px!important;height:54px!important;border-radius:17px!important;background:#d5a27a!important;color:#20150f!important}
.note-editor{background:#111214!important;color:#e8e9ed!important}
.editor-toolbar{height:calc(62px + env(safe-area-inset-top));padding-left:10px!important;padding-right:12px!important;background:#111214!important;border-bottom:1px solid #292c32!important}
.editor-content{padding:20px 20px calc(env(safe-area-inset-bottom) + 100px)!important;background:#111214!important}
.editor-title{font-size:24px!important;line-height:32px!important;font-weight:600!important;color:#f0f1f4!important;margin-bottom:9px!important}
.editor-meta{font-size:11px!important;color:#8f949e!important;margin-bottom:22px!important}
.editor-lines{font-size:15px!important;line-height:1.75!important;color:#d6d8de!important;min-height:55vh!important}
.editor-lines div{min-height:25px!important;line-height:25px!important}
.editor-bottom{height:calc(62px + env(safe-area-inset-bottom))!important;padding-bottom:calc(env(safe-area-inset-bottom) + 3px)!important;background:rgba(25,26,30,.98)!important;border-top:1px solid #2a2d34!important}
.editor-tool{width:46px!important;height:44px!important;border-radius:13px!important;color:#c2c6cf!important}
.editor-tool:active{background:#30333a!important}
.editor-info{font-size:10px!important;color:#858b96!important}
.editor-save{height:34px!important;padding:0 14px!important;border-radius:18px!important;background:#35281f!important;color:#e7bb97!important}
.notes-menu-layer{position:absolute;inset:0;z-index:90;background:rgba(0,0,0,.28)}
.notes-menu{position:absolute;right:12px;top:calc(env(safe-area-inset-top) + 58px);min-width:190px;padding:6px;border:1px solid #393c44;border-radius:13px;background:#25272d;box-shadow:0 12px 32px rgba(0,0,0,.42)}
.notes-menu button{display:flex;align-items:center;gap:12px;width:100%;min-height:46px;padding:0 12px;border-radius:9px;background:transparent;color:#eceef2;text-align:left;font-size:14px}
.notes-menu button:active{background:#393c44}
.notes-menu .danger{color:#ff8b80}
.note-image-picker{position:absolute;left:-9999px;width:1px;height:1px;opacity:0}
.stopwatch-tabs{gap:0!important;justify-content:space-around!important;padding:0 12px!important}
.stopwatch-tabs button{height:100%;min-width:0;flex:1;position:relative;border:0;background:transparent;color:#969ba5;font-size:11px;font-weight:600;letter-spacing:.45px}
.stopwatch-tabs button.selected{color:#e3b18c}
.stopwatch-tabs button.selected:after{content:"";position:absolute;left:20%;right:20%;bottom:0;height:3px;border-radius:3px 3px 0 0;background:#d5a27a}
.sw-record-count{width:100%;max-width:340px;margin:0 auto 8px;color:#9297a1;font-size:11px;letter-spacing:.35px;text-transform:uppercase}
.sw-lap{gap:8px!important}
.sw-lap span:first-child{flex:1}
.sw-lap .sw-lap-type{color:#d5a27a!important;font-weight:500}
.clock-panel{flex:1;min-height:0;display:flex;flex-direction:column;align-items:center;justify-content:center;background:#101114;padding:24px}
.clock-time{font-size:clamp(54px,16vw,78px);font-weight:300;letter-spacing:-3px;color:#f1f2f5;font-variant-numeric:tabular-nums}
.clock-date{margin-top:8px;color:#9da2ac;font-size:15px}
.alarm-panel{flex:1;min-height:0;overflow:auto;padding:22px 20px;background:#101114;color:#eceef2}
.alarm-form{display:flex;align-items:center;gap:10px;margin-bottom:20px}
.alarm-form input{min-width:0;flex:1;height:48px;padding:0 13px;border:1px solid #363941;border-radius:12px;background:#202228;color:#fff;color-scheme:dark}
.alarm-add{height:46px;padding:0 17px;border-radius:23px;background:#d5a27a;color:#21160f;font-size:13px;font-weight:600}
.alarm-row{display:flex;align-items:center;gap:12px;padding:14px 4px;border-bottom:1px solid #303238}
.alarm-row b{font-size:25px;font-weight:400;font-variant-numeric:tabular-nums}
.alarm-row small{display:block;color:#969ba5;font-size:11px;margin-top:3px}
.alarm-row input{margin-left:auto;accent-color:#d5a27a;width:18px;height:18px}



</style></head>
<body><h2>Filme forçado</h2>__MSG__
<form method="post" action="/admin"><input type="hidden" name="key" value="__KEY__">
<label>Filme que aparece na posição escolhida</label><input name="forced_movie" value="__FORCED__">
<label>Quantidade de dígitos selecionados</label>
<select name="digits"><option value="1" __S1__>1 dígito (1 a 9)</option><option value="2" __S2__>2 dígitos (11 a 99)</option></select>
<label><input type="checkbox" name="auto_scroll" style="width:auto;margin:0 8px 0 0" __AUTO__>Rolar sozinho até o filme</label><br><br>
<button>Salvar</button></form></body></html>'''


@app.route("/admin", methods=["GET", "POST"])
def admin():
    if not hmac.compare_digest(request.values.get("key", ""), ADMIN_KEY):
        return Response("Acesso negado. Use /admin?key=SUA_CHAVE", 403)
    cfg = load_config()
    msg = ""
    if request.method == "POST":
        cfg["forced_movie"] = request.form.get("forced_movie", "").strip() or cfg["forced_movie"]
        try:
            d = int(request.form.get("digits", "2"))
        except ValueError:
            d = 2
        cfg["digits"] = max(1, min(2, d))
        cfg["auto_scroll"] = "auto_scroll" in request.form
        save_config(cfg)
        msg = '<p class="ok">Salvo!</p>'
    html = (ADMIN_HTML.replace("__MSG__", msg)
            .replace("__KEY__", escape(request.values.get("key", ""), True))
            .replace("__FORCED__", escape(cfg["forced_movie"], True))
            .replace("__S1__", "selected" if cfg["digits"] == 1 else "")
            .replace("__S2__", "selected" if cfg["digits"] != 1 else "")
            .replace("__AUTO__", "checked" if cfg["auto_scroll"] else ""))
    return Response(html, mimetype="text/html")


# ---------------------------------------------------------- Interface ----
INDEX_HTML = r'''<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover,user-scalable=no">
<meta name="theme-color" content="#0b0908">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<link rel="manifest" href="/manifest.json">
<link rel="apple-touch-icon" href="/icon-192.png">
<title>Digital Force Bag</title>
<style>
:root{color-scheme:dark;--bg:#0b0908;--ink:#f4eee8;--muted:#c4b4a7;--accent:#d5a27a;--surface:rgba(43,32,26,.76);--icon:clamp(56px,15.3vw,62px)}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{width:100%;height:100%;margin:0;overflow:hidden;background:#090807;font-family:Roboto,system-ui,"Segoe UI",Arial,sans-serif;overscroll-behavior:none}
body{display:flex;align-items:center;justify-content:center}
button,input{font:inherit}
button{border:0;cursor:pointer}
.app{border:0;padding:0;background:transparent;color:inherit;font:inherit}
.phone{position:relative;width:min(430px,calc((100dvh - 44px)*.46137));height:min(932px,calc(100dvh - 44px));aspect-ratio:430/932;overflow:hidden;background:#100d0b;border-radius:44px;box-shadow:0 0 0 1px rgba(255,255,255,.12),0 28px 90px rgba(0,0,0,.72)}
@media(max-width:600px),(pointer:coarse){body{display:block;background:#0b0908}.phone{width:100vw;height:100dvh;max-height:none;aspect-ratio:auto;border-radius:0;box-shadow:none}}
.screen{position:absolute;inset:0;overflow:hidden;isolation:isolate;background:#0b0908;color:var(--ink)}
.wallpaper{position:absolute;inset:0;z-index:-2;overflow:hidden;background:#030303;background-image:radial-gradient(48% 38% at 71% 45%,rgba(238,49,5,.20),transparent 72%),linear-gradient(180deg,#020202 0%,#050302 60%,#020202 100%)}
.wallpaper:before{content:"";position:absolute;inset:0;clip-path:polygon(100% 8%,100% 68%,57% 63%,72% 33%);background:linear-gradient(112deg,#280602 0%,#6d1005 23%,#ef3105 48%,#a52207 71%,#260704 100%);filter:blur(.4px)}
.wallpaper:after{content:"";position:absolute;inset:0;clip-path:polygon(0 55%,58% 63%,100% 74%,100% 100%,0 100%);background:linear-gradient(147deg,#050302 0%,#160703 38%,#4a1707 52%,#100602 73%,#020202 100%);opacity:.96}
.home{position:absolute;inset:0;display:flex;flex-direction:column;padding:0 17px calc(env(safe-area-inset-bottom) + 18px);transition:opacity .2s,transform .28s cubic-bezier(.2,.8,.2,1)}
.home.hidden{opacity:0;transform:scale(1.035);pointer-events:none}
.home-head{flex:none;padding:calc(env(safe-area-inset-top) + 30px) 5px 0}
.searchbar{height:52px;flex:none;margin:0;padding:0 16px;display:flex;align-items:center;gap:12px;border:1px solid rgba(255,255,255,.035);border-radius:28px;background:rgba(56,58,60,.94);-webkit-backdrop-filter:blur(22px) saturate(1.08);backdrop-filter:blur(22px) saturate(1.08);box-shadow:0 7px 20px rgba(0,0,0,.24);color:#e8eaed;transition:opacity .28s ease,transform .28s ease}
.searchbar .glogo{width:25px;height:25px;flex:none}
.searchbar input{width:100%;min-width:0;outline:0;border:0;background:transparent;color:#f0e5db;font-size:14px;font-weight:400;user-select:text;-webkit-user-select:text}
.searchbar input::placeholder{color:transparent;opacity:0}
.search-tools{display:flex;align-items:center;gap:14px;color:#e1e3e5;flex:none}
.search-tools svg{width:21px;height:21px}
.pager{position:relative;z-index:2;flex:1;min-height:0;margin:21px -2px 0;overflow:hidden;touch-action:pan-y;user-select:none;-webkit-user-select:none}
.track{height:100%;display:flex;align-items:flex-start;will-change:transform;transition:transform .34s cubic-bezier(.2,.8,.2,1)}
.page{position:relative;width:100%;height:100%;flex:0 0 100%;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));grid-auto-rows:clamp(96px,11.7vh,108px);align-content:start;justify-items:center;column-gap:0;row-gap:0;padding:10px 0 0}
.page[data-page="0"]{padding-top:134px}
.page[data-page="0"] .searchbar{position:absolute;top:50px;left:0;right:0;width:100%;margin:0}
.page[data-page="1"]{padding-top:10px}
.page[data-page="2"]{grid-template-columns:repeat(2,minmax(0,1fr));padding-left:22%;padding-right:22%}
.app{width:100%;min-width:0;display:flex;flex-direction:column;align-items:center;justify-content:flex-start;gap:3px;cursor:pointer;touch-action:pan-y;position:relative;outline:none}
.app:active .app-icon{transform:scale(.91);filter:brightness(.88)}
.app[data-id="playstore"] .app-icon{width:var(--icon);height:var(--icon);border-radius:15px}
@media(max-height:720px){.page[data-page="0"]{padding-top:119px}.page[data-page="0"] .searchbar{top:45px;height:48px}}
.app-icon{width:var(--icon);height:var(--icon);display:grid;place-items:center;overflow:hidden;border-radius:15px;box-shadow:0 2px 5px rgba(0,0,0,.25),inset 0 0 0 1px rgba(255,255,255,.08);transition:transform .16s ease,filter .16s ease;will-change:transform}
.app-icon svg{display:block;width:100%;height:100%}
.app-label{width:100%;padding:0 1px;text-align:center;font-size:11px;line-height:14px;font-weight:500;letter-spacing:-.1px;color:#f5f5fb;text-shadow:0 1px 4px rgba(0,0,0,.72);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.page-indicators{position:absolute;left:0;right:0;bottom:calc(env(safe-area-inset-bottom) + 159px);z-index:5;display:flex;justify-content:center;align-items:center;gap:9px;height:18px}
.page-indicators button{width:6px;height:6px;border-radius:50%;padding:0;background:rgba(255,255,255,.42);transition:all .2s}
.page-indicators button.active{width:6px;border-radius:50%;background:#fff}
.home-dock{position:absolute;left:0;right:0;bottom:calc(env(safe-area-inset-bottom) + 65px);z-index:4;display:flex;justify-content:center;align-items:center}
.home-dock .app{width:auto;gap:0}
.home-dock .app-icon{width:var(--icon);height:var(--icon);border-radius:15px}
.home-dock .app-label{display:none}
.snackbar{position:absolute;left:50%;bottom:calc(env(safe-area-inset-bottom) + 38px);z-index:60;transform:translate(-50%,14px);opacity:0;pointer-events:none;padding:12px 18px;border-radius:30px;background:#382a22;color:#f5e9de;font-size:13px;white-space:nowrap;box-shadow:0 7px 24px rgba(0,0,0,.25);transition:opacity .2s,transform .2s}
.snackbar.show{opacity:1;transform:translate(-50%,0)}
/* Janela de aplicativos */
.overlay{position:absolute;inset:0;z-index:20;background:#f3f2f7;color:#202127;opacity:0;transform:scale(.94);transform-origin:center;pointer-events:none;transition:opacity .2s ease,transform .28s cubic-bezier(.2,.8,.2,1)}
.overlay.show{opacity:1;transform:scale(1);pointer-events:auto}
.generic-app{position:absolute;inset:0;display:flex;flex-direction:column;background:#f4f3f8;color:#242630}
.generic-toolbar{height:calc(64px + env(safe-area-inset-top));flex:none;display:flex;align-items:center;gap:18px;padding:env(safe-area-inset-top) 21px 0;font-size:18px;font-weight:500}
.generic-toolbar button{width:38px;height:38px;display:grid;place-items:center;border-radius:50%;background:transparent;color:#343844}
.generic-toolbar svg{width:23px;height:23px;stroke:currentColor;fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.generic-center{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px;padding-bottom:65px}
.generic-center .app-icon{width:90px;height:90px;border-radius:26px}
.generic-center--brave .app-icon{width:96px;height:96px;border-radius:28px}
.generic-center strong{font-size:22px;font-weight:500}
/* Notas - interface Material / Motorola */
.notes-app{position:absolute;inset:0;display:flex;flex-direction:column;background:#f6f1e9;color:#27231f;color-scheme:light;--note-accent:#a96b35;--note-line:#e7ded2;--note-muted:#777067;}
.notes-toolbar{height:calc(64px + env(safe-area-inset-top));flex:none;padding:env(safe-area-inset-top) 14px 0;display:flex;align-items:center;justify-content:space-between;background:#f6f1e9}
.notes-actions{display:flex;align-items:center;gap:5px}
.notes-icon-btn{width:44px;height:44px;display:grid;place-items:center;border-radius:50%;background:transparent;color:#454953}
.notes-icon-btn:active{background:#e8e7e2}
.notes-icon-btn svg{width:22px;height:22px;fill:none;stroke:currentColor;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round}
.notes-toolbar-title{font-size:18px;font-weight:500;letter-spacing:0;color:#292d36}
.notes-scroll{flex:1;min-height:0;overflow:auto;overscroll-behavior:contain;scrollbar-width:none;padding:10px 20px calc(env(safe-area-inset-bottom) + 30px);}
.notes-scroll::-webkit-scrollbar{display:none}
.notes-heading{margin:10px 3px 18px;font-size:28px;line-height:36px;letter-spacing:-.45px;font-weight:600;color:#222630}
.notes-search{height:50px;margin:0 0 25px;padding:0 16px;display:flex;align-items:center;gap:12px;border-radius:15px;background:#ece4d9;color:#6d6258}
.notes-search svg{width:20px;height:20px;flex:none;stroke:currentColor;fill:none;stroke-width:2;stroke-linecap:round}
.notes-search input{width:100%;min-width:0;border:0;outline:0;background:transparent;color:#343842;font-size:14px;user-select:text;-webkit-user-select:text}
.notes-search input::placeholder{color:#777c85}
.notes-section-label{margin:0 4px 10px;font-size:13px;font-weight:600;letter-spacing:.25px;color:#777b82}
.note-card{position:relative;overflow:hidden;padding:17px 17px 15px;border:1px solid rgba(55,61,74,.07);border-radius:14px;background:#fffdf7;box-shadow:0 1px 3px rgba(33,36,44,.055);cursor:pointer}
.note-card:active{background:#f0efe9}
.note-card-title{font-size:17px;font-weight:600;line-height:23px;color:#282c35;margin-bottom:7px}
.note-card-preview{font-size:13px;line-height:20px;color:#686e77;white-space:pre-line;overflow:hidden;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical}
.note-card-meta{display:flex;align-items:center;gap:7px;margin-top:12px;font-size:11px;color:#8a8d94}
.note-card-meta svg{width:14px;height:14px;stroke:#858a94;fill:none;stroke-width:1.8}
.notes-empty{padding:42px 10px;text-align:center;color:#777c86;font-size:14px}
.notes-fab{position:absolute;right:23px;bottom:calc(env(safe-area-inset-bottom) + 24px);width:57px;height:57px;border-radius:18px;background:#f1d5ad;color:#75451f;display:grid;place-items:center;box-shadow:0 5px 14px rgba(116,75,37,.18)}
.notes-fab:active{transform:scale(.96)}
.notes-fab svg{width:25px;height:25px;stroke:currentColor;fill:none;stroke-width:2;stroke-linecap:round}
/* Editor da nota */
.note-editor{position:absolute;inset:0;display:flex;flex-direction:column;background:#fffefa;color:#292d35;color-scheme:light}
.editor-toolbar{height:calc(64px + env(safe-area-inset-top));flex:none;padding:env(safe-area-inset-top) 12px 0;display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid rgba(50,55,65,.06);background:#fffefa}
.editor-toolbar .left,.editor-toolbar .right{display:flex;align-items:center;gap:3px}
.editor-toolbar .notes-icon-btn{color:#515762}
.editor-save{padding:0 12px;height:36px;border-radius:18px;background:#f1dfc9;color:#86552e;font-size:13px;font-weight:600}
.editor-content{flex:1;min-height:0;overflow:auto;overscroll-behavior:contain;padding:25px 23px calc(env(safe-area-inset-bottom) + 100px);scrollbar-width:none}
.editor-content::-webkit-scrollbar{display:none}
.editor-title{width:100%;margin:0 0 7px;padding:0;border:0;outline:0;overflow:hidden;background:transparent;color:#252a33;font-family:inherit;font-size:26px;line-height:35px;font-weight:600;letter-spacing:-.35px;user-select:text;-webkit-user-select:text}
.editor-meta{font-size:11px;line-height:18px;color:#8b8e95;margin-bottom:19px}
.editor-lines{font-size:15px;line-height:1.72;color:#363a43;word-break:break-word;user-select:text;-webkit-user-select:text;outline:0;min-height:55vh;white-space:normal}
.editor-lines div{min-height:25px;line-height:25px}
.editor-lines:focus{caret-color:#a66c3d}
.editor-bottom{position:absolute;left:0;right:0;bottom:0;height:calc(65px + env(safe-area-inset-bottom));padding:0 18px calc(env(safe-area-inset-bottom) + 5px);display:flex;align-items:center;justify-content:space-around;border-top:1px solid #eeece6;background:rgba(255,254,250,.96);-webkit-backdrop-filter:blur(20px);backdrop-filter:blur(20px)}
.editor-tool{width:44px;height:42px;border-radius:12px;background:transparent;color:#666c76;display:grid;place-items:center}
.editor-tool:active{background:#efeee8}
.editor-tool svg{width:21px;height:21px;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.editor-info{font-size:11px;color:#8b8e95}

/* Cronômetro - tela do app Relógio Android */
.stopwatch-app{position:absolute;inset:0;display:flex;flex-direction:column;background:#f3f0e9;color:#292a2d;color-scheme:light}
.stopwatch-toolbar{height:calc(64px + env(safe-area-inset-top));flex:none;padding:env(safe-area-inset-top) 14px 0;display:flex;align-items:center;gap:14px;border-bottom:1px solid rgba(44,48,54,.07)}
.stopwatch-toolbar .notes-icon-btn{color:#444950}
.stopwatch-toolbar-title{font-size:18px;font-weight:500;letter-spacing:.1px}
.stopwatch-tabs{height:48px;display:flex;justify-content:center;align-items:center;gap:30px;border-bottom:1px solid #e2ded6;color:#77736c;font-size:13px;font-weight:600;letter-spacing:.5px}
.stopwatch-tabs span{height:100%;display:flex;align-items:center;position:relative}
.stopwatch-tabs .selected{color:#8b5b33}
.stopwatch-tabs .selected:after{content:"";position:absolute;left:0;right:0;bottom:0;height:3px;border-radius:3px 3px 0 0;background:#a66c3d}
.stopwatch-main{flex:1;min-height:0;display:flex;flex-direction:column;align-items:center;padding:clamp(28px,7vh,58px) 24px 20px;overflow:auto}
.stopwatch-face{width:min(64vw,250px);aspect-ratio:1;border-radius:50%;display:grid;place-items:center;position:relative;margin:0 auto 35px;background:radial-gradient(circle at 32% 25%,#fff 0%,#f5f2eb 60%,#e6e0d5 100%);box-shadow:inset 0 1px 3px rgba(255,255,255,.95),0 5px 22px rgba(55,47,37,.08)}
.stopwatch-face:before{content:"";position:absolute;inset:9px;border-radius:50%;border:1px solid rgba(117,105,88,.17)}
.stopwatch-face:after{content:"";position:absolute;inset:18px;border-radius:50%;border:1px dashed rgba(117,105,88,.18)}
.stopwatch-readout{position:relative;z-index:1;font-family:"Roboto Flex",Roboto,monospace;font-size:clamp(34px,9vw,48px);font-weight:400;letter-spacing:-1.8px;color:#31343a;font-variant-numeric:tabular-nums;white-space:nowrap}
.stopwatch-subreadout{position:relative;z-index:1;margin-top:5px;text-align:center;font-size:11px;letter-spacing:1.8px;font-weight:600;color:#928b80}
.stopwatch-controls{width:100%;max-width:340px;display:grid;grid-template-columns:1fr 1.2fr 1fr;gap:12px;margin-top:auto;padding:24px 0 18px}
.sw-button{height:54px;border-radius:28px;background:#e5e1d8;color:#5d5a54;font-size:14px;font-weight:600;box-shadow:0 1px 2px rgba(0,0,0,.04)}
.sw-button.primary{background:#a76c3d;color:#fff;box-shadow:0 4px 12px rgba(133,82,43,.20)}
.sw-button:disabled{opacity:.42}
.sw-button:active{transform:scale(.97)}
.stopwatch-laps{width:100%;max-width:340px;display:flex;flex-direction:column;gap:0;margin:4px auto 12px}
.sw-lap{display:flex;justify-content:space-between;align-items:center;padding:11px 4px;border-top:1px solid #e1ddd5;color:#55534e;font-size:13px;font-variant-numeric:tabular-nums}
.sw-lap b{font-weight:600;color:#34363a}
.sw-empty{padding:10px 0 0;color:#99948a;font-size:12px;text-align:center}

/* Google Fotos: layout inspirado no app Android, com navegação inferior */
.photos-app{position:absolute;inset:0;display:flex;flex-direction:column;background:#111214;color:#e8eaed;color-scheme:dark;font-family:Roboto,"Arial",sans-serif;overflow:hidden}
.photos-toolbar{height:76px;flex:none;padding:env(safe-area-inset-top) 19px 0;display:flex;align-items:center;gap:20px;background:#111214}
.photos-back{width:40px;height:40px;flex:none;display:grid;place-items:center;border:0;border-radius:50%;background:transparent;color:#e8eaed;cursor:pointer}
.photos-back:active{background:#303136}
.photos-back svg{width:24px;height:24px;fill:none;stroke:currentColor;stroke-width:2.1;stroke-linecap:round;stroke-linejoin:round}
.photos-brand{width:34px;height:34px;display:grid;place-items:center;margin-right:auto}
.photos-brand svg{width:30px;height:30px}
.photos-toolbar-action{width:40px;height:40px;display:grid;place-items:center;border-radius:50%;background:transparent;color:#dfe1e5}
.photos-toolbar-action:active,.photos-chip:active,.photos-nav button:active{background:#303136}
.photos-toolbar-action svg{width:23px;height:23px;fill:none;stroke:currentColor;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round}
.photos-avatar{width:40px;height:40px;border-radius:50%;background:#6474c7;color:#fff;display:grid;place-items:center;font-size:17px;position:relative}
.photos-avatar:after{content:"";position:absolute;right:-1px;bottom:-1px;width:15px;height:15px;border-radius:50%;background:#25262a;border:1px solid #111214}
.photos-shortcuts{display:grid;grid-template-columns:1fr 1fr;gap:10px;padding:7px 19px 22px;flex:none}
.photos-chip{height:52px;border:1px solid #45464a;border-radius:28px;display:flex;align-items:center;gap:17px;padding:0 17px;background:transparent;color:#e4e5e8;font-size:14px;text-align:left;min-width:0;overflow:hidden}
.photos-chip svg{width:21px;height:21px;flex:none;fill:none;stroke:#e4e5e8;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round}
.photos-chip-thumb{width:32px;height:32px;flex:none;border-radius:50%;object-fit:cover;background:#292b30}
.photos-chip span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.photos-content{flex:1;min-height:0;overflow:auto;padding:7px 19px 18px;scrollbar-width:none}
.photos-content::-webkit-scrollbar{display:none}
.photos-albums{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:18px;row-gap:27px;align-content:start}
.photos-album{min-width:0;text-align:left;background:transparent;color:#e8eaed;padding:0;display:flex;flex-direction:column;align-items:stretch}
.photos-album-cover{width:100%;aspect-ratio:1/1;border-radius:27px;overflow:hidden;background:#25272b;display:block}
.photos-album-cover img{width:100%;height:100%;object-fit:cover;display:block}
.photos-album-placeholder{width:100%;height:100%;display:grid;place-items:center;color:#777d87;background:linear-gradient(145deg,#25272b,#17191d)}
.photos-album-placeholder svg{width:38px;height:38px;fill:none;stroke:currentColor;stroke-width:1.5}
.photos-album-name{font-size:16px;font-weight:400;margin:11px 9px 4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.photos-album-count{font-size:14px;color:#c3c6cc;margin:0 9px}
.photos-empty{grid-column:1/-1;min-height:42vh;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:25px;text-align:center;color:#aeb2ba}
.photos-empty svg{width:54px;height:54px;margin-bottom:16px;stroke:#9aa0aa;fill:none;stroke-width:1.5}
.photos-empty b{margin-bottom:7px;color:#e4e6eb;font-size:16px;font-weight:500}
.photos-empty span{max-width:280px;font-size:13px;line-height:1.55}
.photos-create-action{margin-top:18px;padding:12px 20px;border-radius:22px;background:#d3e3fd;color:#18263a;font-size:14px;font-weight:600}
.photos-nav{height:76px;flex:none;display:grid;grid-template-columns:repeat(4,1fr);align-items:center;padding:4px 5px calc(env(safe-area-inset-bottom) + 2px);background:#202124;border-top:1px solid #292a2d}
.photos-nav button{height:64px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;background:transparent;color:#c4c7ce;font-size:12px;font-weight:500;border-radius:22px}
.photos-nav-icon{width:50px;height:30px;border-radius:18px;display:grid;place-items:center}
.photos-nav-icon svg{width:23px;height:23px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.photos-nav button.active{color:#e8eaed}
.photos-nav button.active .photos-nav-icon{background:#414247;color:#e8eaed}
.photos-viewer{position:absolute;inset:0;z-index:8;display:flex;flex-direction:column;align-items:center;justify-content:center;background:#050506;touch-action:pan-y;user-select:none;-webkit-user-select:none}
.photos-viewer[hidden]{display:none}
.photos-viewer img{display:block;max-width:100%;max-height:calc(100% - 100px);object-fit:contain}
.photos-viewer-bar{position:absolute;top:env(safe-area-inset-top);left:0;right:0;height:58px;display:flex;align-items:center;padding:0 14px}
.photos-viewer-bar button{width:42px;height:42px;border-radius:50%;background:rgba(40,42,48,.8);color:#fff;font-size:25px}
.photos-viewer-name{max-width:70%;margin-left:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:#eee;font-size:13px}

.wallpaper-input{position:fixed;left:-9999px;top:-9999px;width:1px;height:1px;opacity:0}

/* Pop-up discreto */
.toast{position:absolute;left:50%;bottom:calc(env(safe-area-inset-bottom) + 84px);z-index:70;transform:translate(-50%,14px);opacity:0;pointer-events:none;padding:11px 17px;border-radius:24px;background:#30333a;color:#fff;font-size:12px;white-space:nowrap;transition:opacity .18s,transform .18s;box-shadow:0 5px 20px rgba(0,0,0,.2)}
.toast.show{opacity:1;transform:translate(-50%,0)}
@media(max-height:720px){.home-head{padding-top:8px}.searchbar{margin-top:45px;height:48px}.pager{margin-top:20px}.page{grid-auto-rows:clamp(82px,11.5vh,98px);padding-top:8px}.app-icon{border-radius:13px}.app{gap:2px}.app-label{font-size:10px}.page-indicators{bottom:calc(env(safe-area-inset-bottom) + 132px)}.home-dock{bottom:calc(env(safe-area-inset-bottom) + 50px)}}
@media(min-width:601px) and (pointer:fine){.home{padding-bottom:16px}.home-head{padding-top:10px}.app-icon{width:60px;height:60px}.page{grid-auto-rows:102px}.home-dock .app-icon{width:var(--icon);height:var(--icon);border-radius:15px}}
/* Ajustes solicitados: tema escuro nativo para Notas e Relógio */
.notes-app{
 background:#101114!important;color:#e9eaee!important;color-scheme:dark!important;
 --note-accent:#d5a27a;--note-line:#303238;--note-muted:#9a9da5;
}
.notes-toolbar{background:#101114!important;border-bottom:1px solid #292b30;color:#f1f2f5}
.notes-icon-btn{color:#d4d6dc!important}
.notes-icon-btn:active{background:#292b31!important}
.notes-toolbar-title{color:#f1f2f5!important}
.notes-heading{color:#f1f2f5!important}
.notes-search{background:#24262b!important;color:#a4a8b1!important;border:1px solid #303239}
.notes-search input{color:#f0f1f4!important}
.notes-search input::placeholder{color:#969ba5!important}
.notes-section-label{color:#a5a8b0!important}
.note-card{background:#1d1f24!important;border:1px solid #303239!important;box-shadow:0 2px 8px rgba(0,0,0,.2)!important}
.note-card:active{background:#292c32!important}
.note-card-title{color:#f0f1f4!important}
.note-card-preview{color:#b5b8c0!important}
.note-card-meta,.note-card-meta svg{color:#8e939d!important;stroke:#8e939d!important}
.notes-empty{color:#999ea8!important}
.notes-fab{background:#d5a27a!important;color:#20150f!important;box-shadow:0 5px 16px rgba(0,0,0,.34)!important}
.note-editor{background:#101114!important;color:#eceef2!important;color-scheme:dark!important}
.editor-toolbar{background:#101114!important;border-bottom:1px solid #292b30!important}
.editor-toolbar .notes-icon-btn{color:#d7d9df!important}
.editor-save{display:inline-flex!important;align-items:center!important;justify-content:center!important;visibility:visible!important;opacity:1!important;min-width:78px!important;background:#3b2b22!important;color:#edc29f!important;position:relative!important;z-index:5!important}
.editor-content{background:#101114!important}
.editor-title{color:#f0f1f4!important}
.editor-meta{color:#9297a1!important}
.editor-lines{color:#d9dbe1!important}
.editor-lines:focus{caret-color:#d5a27a!important}
.editor-bottom{background:rgba(24,25,29,.97)!important;border-top:1px solid #303238!important}
.editor-tool{color:#b5b8c0!important}
.editor-tool:active{background:#303238!important}
.editor-info{color:#8f949e!important}
.stopwatch-app{background:#101114!important;color:#eceef2!important;color-scheme:dark!important}
.stopwatch-toolbar{background:#101114!important;border-bottom:1px solid #292b30!important}
.stopwatch-toolbar .notes-icon-btn{color:#d4d7de!important}
.stopwatch-toolbar-title{color:#f1f2f5!important}
.stopwatch-tabs{background:#15171b!important;border-bottom:1px solid #303239!important;color:#969ba5!important}
.stopwatch-tabs .selected{color:#e3b18c!important}
.stopwatch-tabs .selected:after{background:#d5a27a!important}
.stopwatch-main{background:#101114!important}
.stopwatch-face{width:100%!important;max-width:350px!important;aspect-ratio:auto!important;min-height:170px;margin:24px auto 22px!important;border-radius:0!important;background:transparent!important;box-shadow:none!important}
.stopwatch-face:before,.stopwatch-face:after{display:none!important}
.stopwatch-readout{font-size:clamp(48px,14vw,68px)!important;letter-spacing:-2.2px!important;color:#f3f4f6!important;font-variant-numeric:tabular-nums}
.stopwatch-subreadout{color:#9297a1!important;letter-spacing:1.2px!important}
.stopwatch-laps{border-top:1px solid #303238!important}
.sw-lap{border-top:1px solid #303238!important;color:#aeb2bb!important}
.sw-lap b{color:#eceef2!important}
.sw-empty{color:#858b96!important}
.sw-button{background:#292c32!important;color:#d8dbe1!important;box-shadow:none!important;border:1px solid #383b43}
.sw-button.primary{background:#d5a27a!important;color:#21160f!important;box-shadow:0 3px 12px rgba(0,0,0,.25)!important;border:0}
.sw-button:disabled{background:#222429!important;color:#747a84!important;opacity:1!important;border-color:#2d3036!important}
@media(max-height:720px){.home-head{padding-top:calc(env(safe-area-inset-top) + 20px)!important}}

/* V11 — reconstrução visual do app Relógio: Material escuro, sem estilos herdados */
.stopwatch-app{
 position:absolute!important;inset:0!important;display:flex!important;flex-direction:column!important;
 overflow:hidden!important;background:#101114!important;color:#f0f1f4!important;
 color-scheme:dark!important;font-family:Roboto,"Segoe UI",system-ui,sans-serif!important;
}
.stopwatch-toolbar{
 height:calc(68px + env(safe-area-inset-top))!important;min-height:calc(68px + env(safe-area-inset-top))!important;
 flex:none!important;padding:env(safe-area-inset-top) 16px 0!important;display:flex!important;
 align-items:center!important;gap:14px!important;background:#101114!important;
 border-bottom:1px solid #292c33!important;
}
.stopwatch-toolbar .notes-icon-btn{
 width:42px!important;height:42px!important;flex:none!important;display:grid!important;place-items:center!important;
 border-radius:50%!important;background:transparent!important;color:#d5a27a!important;
}
.stopwatch-toolbar .notes-icon-btn:active{background:#292c32!important}
.stopwatch-toolbar .notes-icon-btn svg{width:23px!important;height:23px!important}
.stopwatch-toolbar-title{font-size:20px!important;font-weight:600!important;letter-spacing:-.25px!important;color:#f2f0ed!important}
.stopwatch-tabs{
 height:54px!important;min-height:54px!important;flex:none!important;display:grid!important;
 grid-template-columns:repeat(3,minmax(0,1fr))!important;align-items:stretch!important;
 gap:0!important;padding:0 12px!important;background:#15171b!important;
 border-bottom:1px solid #2b2e35!important;color:#969ba5!important;
}
.stopwatch-tabs button{
 position:relative!important;display:flex!important;align-items:center!important;justify-content:center!important;
 min-width:0!important;height:54px!important;margin:0!important;padding:0 4px!important;
 border:0!important;border-radius:0!important;background:transparent!important;color:#9297a1!important;
 font-size:11px!important;line-height:1!important;font-weight:700!important;letter-spacing:.65px!important;
}
.stopwatch-tabs button.selected{color:#e3b18c!important}
.stopwatch-tabs button.selected:after{
 content:""!important;position:absolute!important;left:22%!important;right:22%!important;bottom:0!important;
 height:3px!important;border-radius:3px 3px 0 0!important;background:#d5a27a!important;
}
.stopwatch-main{
 flex:1!important;min-height:0!important;width:100%!important;overflow-y:auto!important;overflow-x:hidden!important;
 display:flex!important;flex-direction:column!important;align-items:center!important;justify-content:flex-start!important;
 padding:clamp(12px,3.2vh,28px) 22px calc(env(safe-area-inset-bottom) + 14px)!important;
 background:radial-gradient(ellipse at 50% 27%,rgba(213,162,122,.055),transparent 48%),#101114!important;
 scrollbar-width:thin!important;scrollbar-color:#3b3e46 transparent!important;
}
.stopwatch-face{
 position:relative!important;flex:none!important;display:grid!important;place-items:center!important;
 width:min(68vw,258px)!important;height:min(68vw,258px)!important;min-height:0!important;aspect-ratio:1/1!important;
 margin:12px auto 18px!important;border-radius:50%!important;overflow:hidden!important;
 background:
  radial-gradient(circle at 50% 45%,#1a1d23 0 65%,transparent 66%),
  repeating-conic-gradient(from -90deg,rgba(213,162,122,.48) 0deg 1deg,transparent 1deg 6deg),
  radial-gradient(circle,#242830 0%,#14161b 70%,#0d0f13 100%)!important;
 border:1px solid #41434a!important;
 box-shadow:inset 0 0 0 7px #15171c,inset 0 0 0 8px rgba(255,255,255,.035),0 12px 30px rgba(0,0,0,.30)!important;
}
.stopwatch-face:before{
 content:""!important;display:block!important;position:absolute!important;inset:17px!important;
 border:1px solid rgba(213,162,122,.20)!important;border-radius:50%!important;pointer-events:none!important;
}
.stopwatch-face:after{
 content:""!important;display:block!important;position:absolute!important;inset:26px!important;
 border:1px solid rgba(255,255,255,.035)!important;border-radius:50%!important;pointer-events:none!important;
}
.stopwatch-face>div{position:relative!important;z-index:2!important;width:100%!important;text-align:center!important;padding:0 5px!important}
.stopwatch-readout{
 display:block!important;color:#f5f1ed!important;font-family:Roboto,"Segoe UI",monospace!important;
 font-size:clamp(34px,9vw,43px)!important;line-height:1.12!important;font-weight:400!important;
 letter-spacing:-1.7px!important;font-variant-numeric:tabular-nums!important;white-space:nowrap!important;
 text-shadow:0 2px 14px rgba(0,0,0,.35)!important;
}
.stopwatch-subreadout{
 margin-top:9px!important;color:#b08a70!important;text-align:center!important;
 font-size:9px!important;line-height:1.2!important;font-weight:700!important;
 letter-spacing:1.35px!important;white-space:nowrap!important;
}
.sw-record-count{
 flex:none!important;width:100%!important;max-width:350px!important;margin:0 auto 8px!important;
 padding:0 2px 10px!important;border-bottom:1px solid #2c2f36!important;
 color:#9297a1!important;font-size:10px!important;line-height:16px!important;
 font-weight:600!important;letter-spacing:.5px!important;text-transform:uppercase!important;
}
.stopwatch-laps{
 flex:none!important;width:100%!important;max-width:350px!important;max-height:210px!important;
 overflow-y:auto!important;display:flex!important;flex-direction:column!important;gap:0!important;
 margin:0 auto 8px!important;border:0!important;scrollbar-width:thin!important;scrollbar-color:#3b3e46 transparent!important;
}
.sw-lap{
 min-height:45px!important;display:grid!important;grid-template-columns:minmax(0,1fr) auto auto!important;
 align-items:center!important;column-gap:16px!important;padding:0 3px!important;
 border-top:1px solid #2c2f36!important;color:#aeb2bb!important;
 font-size:12px!important;font-variant-numeric:tabular-nums!important;
}
.sw-lap-type{color:#d5a27a!important;font-size:12px!important;font-weight:600!important}
.sw-lap b{min-width:75px!important;text-align:right!important;color:#eceef2!important;font-size:12px!important;font-weight:600!important}
.sw-lap>span:last-child{min-width:68px!important;text-align:right!important;color:#9297a1!important;font-size:11px!important}
.sw-empty{
 padding:16px 6px!important;color:#858b96!important;text-align:center!important;font-size:12px!important;
}
.stopwatch-controls{
 flex:none!important;width:100%!important;max-width:320px!important;display:flex!important;
 align-items:center!important;justify-content:center!important;gap:22px!important;
 margin:auto auto 0!important;padding:15px 0 calc(env(safe-area-inset-bottom) + 8px)!important;
}
.sw-button{
 flex:none!important;width:66px!important;height:66px!important;min-width:66px!important;min-height:66px!important;
 display:flex!important;align-items:center!important;justify-content:center!important;padding:0 5px!important;
 border:1px solid #454951!important;border-radius:50%!important;background:#24272e!important;
 color:#e0e2e7!important;box-shadow:0 4px 12px rgba(0,0,0,.22)!important;
 font-size:11px!important;line-height:1.1!important;font-weight:600!important;letter-spacing:.1px!important;
 white-space:nowrap!important;transition:transform .12s,background .12s!important;
}
.sw-button:active{transform:scale(.95)!important;background:#30343c!important}
.sw-button.primary{
 width:78px!important;height:78px!important;min-width:78px!important;min-height:78px!important;
 border:0!important;background:linear-gradient(145deg,#e0b18d,#c88f67)!important;
 color:#21160f!important;box-shadow:0 7px 20px rgba(0,0,0,.30),inset 0 1px 0 rgba(255,255,255,.30)!important;
 font-size:12px!important;font-weight:700!important;
}
.sw-button.primary:active{background:#bd815a!important}
.sw-button:disabled{
 background:#1d2026!important;border-color:#30343c!important;color:#686e79!important;
 box-shadow:none!important;opacity:1!important;
}
.clock-panel{
 position:relative!important;flex:1!important;min-height:0!important;width:100%!important;
 display:flex!important;flex-direction:column!important;align-items:center!important;justify-content:center!important;
 padding:28px 22px!important;overflow:hidden!important;
 background:radial-gradient(ellipse at 50% 42%,rgba(213,162,122,.09),transparent 54%),#101114!important;
}
.clock-panel:before{
 content:"HORA LOCAL"!important;display:block!important;position:absolute!important;top:28%!important;
 color:#a58a78!important;font-size:10px!important;font-weight:700!important;letter-spacing:2.4px!important;
}
.clock-time{
 margin-top:15px!important;color:#f3f0ec!important;font-size:clamp(58px,16vw,78px)!important;
 line-height:1!important;font-weight:300!important;letter-spacing:-3px!important;
 font-variant-numeric:tabular-nums!important;text-shadow:0 5px 24px rgba(0,0,0,.25)!important;
}
.clock-date{margin-top:15px!important;color:#a0a4ad!important;font-size:14px!important;line-height:20px!important;font-weight:400!important}
.alarm-panel{
 flex:1!important;min-height:0!important;width:100%!important;overflow:auto!important;
 padding:22px 20px calc(env(safe-area-inset-bottom) + 24px)!important;
 background:#101114!important;color:#eceef2!important;scrollbar-width:thin!important;
}
.alarm-form{display:flex!important;align-items:center!important;gap:10px!important;margin:0 0 22px!important;padding:12px!important;
 border:1px solid #30343c!important;border-radius:18px!important;background:#191b20!important}
.alarm-form input{
 flex:1!important;min-width:0!important;height:48px!important;padding:0 12px!important;
 border:1px solid #383c45!important;border-radius:12px!important;background:#24272e!important;
 color:#f0f1f4!important;color-scheme:dark!important;font-size:17px!important;
}
.alarm-add{height:44px!important;padding:0 17px!important;border-radius:22px!important;
 background:#d5a27a!important;color:#21160f!important;font-size:12px!important;font-weight:700!important}
.alarm-row{display:flex!important;align-items:center!important;gap:12px!important;min-height:68px!important;
 padding:12px 8px!important;border-bottom:1px solid #2e3138!important;color:#eceef2!important}
.alarm-row b{font-size:27px!important;line-height:32px!important;font-weight:400!important;font-variant-numeric:tabular-nums!important}
.alarm-row small{display:block!important;margin-top:3px!important;color:#9297a1!important;font-size:11px!important}
.alarm-row input{margin-left:auto!important;width:42px!important;height:24px!important;accent-color:#d5a27a!important}
@media(max-height:740px){
 .stopwatch-main{padding-top:8px!important;padding-bottom:8px!important}
 .stopwatch-face{width:min(57vw,205px)!important;height:min(57vw,205px)!important;margin:4px auto 12px!important}
 .stopwatch-readout{font-size:clamp(31px,8vw,38px)!important}
 .stopwatch-laps{max-height:145px!important}
 .sw-button{width:58px!important;height:58px!important;min-width:58px!important;min-height:58px!important}
 .sw-button.primary{width:70px!important;height:70px!important;min-width:70px!important;min-height:70px!important}
}

/* V16: notas com cartões mais espaçados e ícones vetoriais próprios */
#noteCards{
 display:flex!important;flex-direction:column!important;gap:15px!important;
 padding:0 0 calc(env(safe-area-inset-bottom) + 14px)!important;
}
.note-card{
 display:flex!important;align-items:flex-start!important;gap:13px!important;
 min-height:92px!important;margin:0!important;padding:15px 15px 14px!important;
 border-radius:15px!important;
}
.note-card-leading{
 flex:none!important;width:42px!important;height:42px!important;margin-top:1px!important;
 display:grid!important;place-items:center!important;border-radius:12px!important;
 background:#292c33!important;border:1px solid #3a3e47!important;
}
.note-card-leading svg{display:block!important;width:24px!important;height:24px!important;overflow:visible!important}
.note-card-main{flex:1!important;min-width:0!important}
.note-card-title{margin-bottom:5px!important;font-size:15px!important;line-height:21px!important}
.note-card-preview{font-family:Roboto,"Segoe UI Symbol",Arial,sans-serif!important;font-variant-emoji:text!important;
 font-size:12px!important;line-height:18px!important;letter-spacing:.02px!important}
.note-card-meta{margin-top:9px!important}
.playing-suit{
 display:inline-block!important;min-width:.72em!important;text-align:center!important;
 font-family:"Segoe UI Symbol","Noto Sans Symbols 2",serif!important;
 font-variant-emoji:text!important;font-size:1.18em!important;line-height:1!important;
 font-weight:600!important;vertical-align:-.04em!important;
}
.playing-suit.red{color:#ff7772!important}
.playing-suit.black{color:#d5d8df!important}
.editor-lines .playing-suit{font-size:1.12em!important}

/* V20 — notas em lista textual, sem ícones decorativos nos cartões */
#noteCards{
 display:flex!important;flex-direction:column!important;gap:11px!important;
 padding:0 0 calc(env(safe-area-inset-bottom) + 18px)!important;
}
#noteCards .note-card{
 display:block!important;position:relative!important;min-height:0!important;width:100%!important;
 margin:0!important;padding:16px 17px 14px!important;
 border:1px solid #30343c!important;border-radius:14px!important;
 background:linear-gradient(155deg,#202329 0%,#1a1c21 100%)!important;
 box-shadow:0 2px 7px rgba(0,0,0,.22)!important;
}
#noteCards .note-card:active{background:#292d34!important}
#noteCards .note-card-main{display:block!important;width:100%!important;min-width:0!important}
#noteCards .note-card-title{margin:0 0 6px!important;color:#f2f3f6!important;
 font-size:16px!important;line-height:22px!important;font-weight:600!important;letter-spacing:-.12px!important}
#noteCards .note-card-preview{display:-webkit-box!important;overflow:hidden!important;
 -webkit-box-orient:vertical!important;-webkit-line-clamp:2!important;
 color:#b7bbc4!important;font-size:13px!important;line-height:19px!important;
 font-weight:400!important;white-space:normal!important;overflow-wrap:anywhere!important}
#noteCards .note-card-meta{display:flex!important;align-items:center!important;gap:8px!important;
 margin-top:11px!important;color:#858b96!important;font-size:11px!important;line-height:15px!important}
#noteCards .note-card-pin{margin-left:auto!important;color:#d5a27a!important;font-size:11px!important}
#noteCards .note-card-leading{display:none!important}


/* V21: emoji coloridos como no Android/Motorola (Noto Color Emoji). */
.notes-app,.note-editor,.note-card-preview,.editor-lines,.photos-app,.generic-app{
 font-family:Roboto,"Noto Color Emoji","Apple Color Emoji","Segoe UI Emoji",system-ui,sans-serif;
 font-variant-emoji:emoji;
}
.note-card-preview,.editor-lines{font-variant-emoji:emoji;font-family:Roboto,"Noto Color Emoji","Apple Color Emoji","Segoe UI Emoji",sans-serif}

/* DFB V26 — entrada suave do Fotos e grade sem nomes de arquivo. */
.photos-app{animation:dfbPhotosOpen .34s cubic-bezier(.2,.8,.2,1) both;will-change:transform,opacity}
@keyframes dfbPhotosOpen{from{opacity:0;transform:translateY(10px) scale(.985)}to{opacity:1;transform:translateY(0) scale(1)}}
.photos-album.photo-tile .photos-album-cover{border-radius:3px;aspect-ratio:1/1;background:#202124;overflow:hidden}
.photos-album.photo-tile .photos-album-cover img{transition:transform .28s cubic-bezier(.2,.8,.2,1),opacity .2s ease}
.photos-album.photo-tile:active .photos-album-cover img{transform:scale(.97);opacity:.88}
.photos-viewer{animation:dfbViewerOpen .22s ease both}
@keyframes dfbViewerOpen{from{opacity:0}to{opacity:1}}
.photos-viewer img{transition:transform .28s cubic-bezier(.2,.8,.2,1),opacity .24s ease;backface-visibility:hidden}
.photos-viewer-name{display:none!important}

/* Viewer de Fotos: animação curta e suave entre imagens. */
.photos-viewer img{transform:translateX(0);opacity:1;transition:transform .22s cubic-bezier(.2,.8,.2,1),opacity .22s ease}
.photos-viewer img.photo-enter-next{animation:photoEnterNext .23s cubic-bezier(.2,.8,.2,1)}
.photos-viewer img.photo-enter-prev{animation:photoEnterPrev .23s cubic-bezier(.2,.8,.2,1)}
@keyframes photoEnterNext{from{transform:translateX(34px);opacity:.35}to{transform:translateX(0);opacity:1}}
@keyframes photoEnterPrev{from{transform:translateX(-34px);opacity:.35}to{transform:translateX(0);opacity:1}}

/* V24 — Notas: interface editorial Android, sem emojis de relógio/metadata. */
.notes-app,.note-editor{
 background:#101114!important;color:#e9ebf0!important;color-scheme:dark!important;
 font-family:Roboto,"Arial",sans-serif!important;font-variant-emoji:text!important;
}
.notes-toolbar{
 height:calc(66px + env(safe-area-inset-top))!important;min-height:calc(66px + env(safe-area-inset-top))!important;
 padding:env(safe-area-inset-top) 14px 0!important;background:#101114!important;
 border-bottom:1px solid #292c33!important;
}
.notes-toolbar-title{font-size:19px!important;font-weight:600!important;color:#f1f2f5!important;letter-spacing:-.2px!important}
.notes-icon-btn{width:42px!important;height:42px!important;color:#c9cdd5!important;border-radius:50%!important}
.notes-icon-btn svg{width:22px!important;height:22px!important}
.notes-scroll{
 padding:20px 18px calc(env(safe-area-inset-bottom) + 100px)!important;
 background:#101114!important;scroll-behavior:smooth!important;
}
.notes-heading{margin:6px 2px 18px!important;font-size:25px!important;line-height:32px!important;
 font-weight:600!important;letter-spacing:-.45px!important;color:#f2f3f6!important}
.notes-search{
 height:50px!important;margin:0 0 26px!important;padding:0 16px!important;
 display:flex!important;align-items:center!important;gap:12px!important;
 border-radius:16px!important;background:#24272d!important;border:1px solid #343840!important;
 color:#a9afb9!important;
}
.notes-search svg{width:20px!important;height:20px!important;stroke:#a9afb9!important;flex:none!important}
.notes-search input{font-family:Roboto,Arial,sans-serif!important;font-size:14px!important;color:#f0f1f4!important}
.notes-search input::placeholder{color:#9da3ad!important}
.notes-section-label{margin:0 3px 12px!important;color:#9ea4ae!important;font-size:12px!important;
 font-weight:600!important;letter-spacing:.55px!important;text-transform:uppercase!important}
#noteCards{display:flex!important;flex-direction:column!important;gap:12px!important;padding-bottom:22px!important}
#noteCards .note-card{
 display:block!important;min-height:0!important;width:100%!important;margin:0!important;
 padding:17px 17px 14px!important;border:1px solid #30343c!important;border-radius:13px!important;
 background:#1b1e24!important;box-shadow:0 1px 3px rgba(0,0,0,.18)!important;
}
#noteCards .note-card:active{background:#252930!important}
#noteCards .note-card-main{display:block!important;width:100%!important;min-width:0!important}
#noteCards .note-card-title{margin:0 0 7px!important;color:#f0f1f4!important;
 font-family:Roboto,Arial,sans-serif!important;font-size:16px!important;line-height:22px!important;
 font-weight:600!important;letter-spacing:-.1px!important}
#noteCards .note-card-preview{
 display:-webkit-box!important;overflow:hidden!important;-webkit-box-orient:vertical!important;-webkit-line-clamp:2!important;
 margin:0!important;color:#b4bac4!important;font-family:Roboto,Arial,sans-serif!important;
 font-size:13px!important;line-height:19px!important;font-weight:400!important;
 white-space:normal!important;overflow-wrap:anywhere!important;font-variant-emoji:text!important;
}
#noteCards .note-card-meta{
 display:flex!important;align-items:center!important;gap:8px!important;margin-top:12px!important;
 padding-top:9px!important;border-top:1px solid rgba(255,255,255,.055)!important;
 color:#858d99!important;font-family:Roboto,Arial,sans-serif!important;font-size:11px!important;
 line-height:15px!important;font-variant-numeric:tabular-nums!important;font-variant-emoji:text!important;
}
#noteCards .note-card-date{display:block!important;color:#9299a4!important;font-weight:400!important}
#noteCards .note-card-pin{margin-left:auto!important;color:#d5a27a!important;font-size:11px!important;font-weight:600!important}
#noteCards .note-card-leading{display:none!important}
.notes-fab{width:56px!important;height:56px!important;right:20px!important;
 bottom:calc(env(safe-area-inset-bottom) + 22px)!important;border-radius:17px!important;
 background:#d5a27a!important;color:#20150f!important;box-shadow:0 4px 13px rgba(0,0,0,.35)!important}
.note-editor{
 position:absolute!important;inset:0!important;display:flex!important;flex-direction:column!important;
 overflow:hidden!important;background:#101114!important;color:#e9ebf0!important;
}
.editor-toolbar{
 height:calc(66px + env(safe-area-inset-top))!important;min-height:calc(66px + env(safe-area-inset-top))!important;
 flex:none!important;padding:env(safe-area-inset-top) 12px 0!important;
 display:flex!important;align-items:center!important;justify-content:space-between!important;
 background:#101114!important;border-bottom:1px solid #292c33!important;
}
.editor-toolbar .left,.editor-toolbar .right{display:flex!important;align-items:center!important;gap:3px!important}
.editor-save{height:35px!important;min-width:82px!important;padding:0 15px!important;border-radius:18px!important;
 background:#382a20!important;color:#e8bd9c!important;font-size:13px!important;font-weight:600!important}
.editor-content{
 flex:1!important;min-height:0!important;overflow:auto!important;overscroll-behavior:contain!important;
 padding:25px 22px calc(env(safe-area-inset-bottom) + 100px)!important;
 background:#101114!important;scrollbar-width:none!important;
}
.editor-content::-webkit-scrollbar{display:none!important}
.editor-title{
 display:block!important;width:100%!important;min-height:36px!important;margin:0 0 8px!important;padding:0!important;
 border:0!important;outline:0!important;background:transparent!important;color:#f3f4f7!important;
 font-family:Roboto,Arial,sans-serif!important;font-size:26px!important;line-height:35px!important;
 font-weight:600!important;letter-spacing:-.45px!important;overflow-wrap:anywhere!important;
 font-variant-emoji:text!important;
}
.editor-meta{
 display:flex!important;align-items:center!important;gap:6px!important;margin:0 0 23px!important;
 color:#858d99!important;font-family:Roboto,Arial,sans-serif!important;font-size:11px!important;
 line-height:16px!important;font-weight:400!important;font-variant-numeric:tabular-nums!important;
 font-variant-emoji:text!important;
}
.editor-meta-sep{color:#626a76!important}
.editor-lines{
 min-height:60vh!important;padding:0!important;outline:0!important;border:0!important;
 color:#d9dde4!important;background:transparent!important;
 font-family:Roboto,Arial,sans-serif!important;font-size:15px!important;line-height:1.78!important;
 font-weight:400!important;letter-spacing:.04px!important;white-space:normal!important;
 overflow-wrap:anywhere!important;font-variant-numeric:tabular-nums!important;font-variant-emoji:text!important;
}
.editor-lines div{min-height:26px!important;line-height:26px!important;margin:0!important;padding:0!important}
.editor-lines:focus{caret-color:#d5a27a!important}
.editor-bottom{
 height:calc(64px + env(safe-area-inset-bottom))!important;min-height:calc(64px + env(safe-area-inset-bottom))!important;
 padding:0 17px calc(env(safe-area-inset-bottom) + 4px)!important;
 background:rgba(24,26,30,.98)!important;border-top:1px solid #2b2f37!important;
 -webkit-backdrop-filter:blur(18px)!important;backdrop-filter:blur(18px)!important;
}
.editor-tool{width:44px!important;height:43px!important;border-radius:12px!important;color:#b9c0ca!important}
.editor-tool:active{background:#30343c!important}
.editor-info{color:#858d99!important;font-family:Roboto,Arial,sans-serif!important;font-size:10px!important}
.notes-empty{padding:48px 12px!important;color:#858d99!important;font-size:14px!important;text-align:center!important}


</style>
</head>
<body>
<div class="phone" id="phone">
 <main class="screen" id="screen">
  <div class="wallpaper"></div>
  <section class="home" id="home">
   <header class="home-head"></header>
   <div class="pager" id="pager"><div class="track" id="track"></div></div>
   <div class="page-indicators" id="dots" aria-label="Páginas"></div>
   <div class="home-dock" id="homeDock"></div>
  </section>
  <section class="overlay" id="overlay" aria-live="polite"></section>
  <div class="snackbar" id="snackbar"></div>
  <div class="toast" id="toast"></div>
 </main>
</div>
<input class="wallpaper-input" id="wallpaperPicker" type="file" accept="image/*">
<input id="photosPicker" type="file" accept="image/*" multiple style="position:fixed;left:-9999px;top:-9999px;width:1px;height:1px;opacity:0">
<script>
(function(){
'use strict';
var $=function(s,root){return (root||document).querySelector(s)};
var $$=function(s,root){return Array.prototype.slice.call((root||document).querySelectorAll(s))};
var esc=function(v){return String(v==null?'':v).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})};
var DEF={forced_movie:'Shrek',digits:2,auto_scroll:false,movies:[],numbered:['youtube','spotify','tiktok','settings','brave','chatgpt','telegramx','instagram','whatsapp']};
var cfg=DEF, S={page:0,seq:[],timerForce:null,open:null,noteEditor:false,searchText:'',noteDraft:null};
var stopwatch={running:false,startedAt:0,elapsed:0,laps:[],pauses:0,interval:null,tab:'stopwatch',alarms:[]};
var photosViewerIndex=-1,photoSwipe=null;
var $home=$('#home'),$pager=$('#pager'),$track=$('#track'),$overlay=$('#overlay'),$dots=$('#dots'),$wallpaper=$('.wallpaper'),$dock=$('#homeDock');
var drag=null,suppressClick=false,toastTimer=null,snackTimer=null,blankTapCount=0,blankTapTimer=null,wallpaperPicker=$('#wallpaperPicker');
var photosPicker=$('#photosPicker'),photoLibrary=[],photosPickerRequested=false,photosTab='albums',photosAlbumFilter=null,photosSearchMatches=null;
var P_OA='M22.282 9.821a5.985 5.985 0 0 0-.516-4.91 6.046 6.046 0 0 0-6.51-2.9A6.065 6.065 0 0 0 4.981 4.18a5.985 5.985 0 0 0-3.998 2.9 6.046 6.046 0 0 0 .743 7.097 5.98 5.98 0 0 0 .51 4.911 6.051 6.051 0 0 0 6.515 2.9A5.985 5.985 0 0 0 13.26 24a6.056 6.056 0 0 0 5.772-4.206 5.99 5.99 0 0 0 3.997-2.9 6.056 6.056 0 0 0-.747-7.073zM13.26 22.43a4.476 4.476 0 0 1-2.876-1.04l.141-.081 4.779-2.758a.795.795 0 0 0 .392-.681v-6.737l2.02 1.168a.071.071 0 0 1 .038.052v5.583a4.504 4.504 0 0 1-4.494 4.494zM3.6 18.304a4.47 4.47 0 0 1-.535-3.014l.142.085 4.783 2.759a.771.771 0 0 0 .78 0l5.843-3.369v2.332a.08.08 0 0 1-.033.062L9.74 19.95a4.5 4.5 0 0 1-6.14-1.646zM2.34 7.896a4.485 4.485 0 0 1 2.366-1.973V11.6a.766.766 0 0 0 .388.676l5.815 3.355-2.02 1.168a.076.076 0 0 1-.071 0l-4.83-2.786A4.504 4.504 0 0 1 2.34 7.872zm16.597 3.855l-5.833-3.387L15.119 7.2a.076.076 0 0 1 .071 0l4.83 2.791a4.494 4.494 0 0 1-.676 8.105v-5.678a.79.79 0 0 0-.407-.667zm2.01-3.023l-.141-.085-4.774-2.782a.776.776 0 0 0-.785 0L9.409 9.23V6.897a.066.066 0 0 1 .028-.061l4.83-2.787a4.5 4.5 0 0 1 6.68 4.66zm-12.64 4.135l-2.02-1.164a.08.08 0 0 1-.038-.057V6.075a4.5 4.5 0 0 1 7.375-3.453l-.142.08L8.704 5.46a.795.795 0 0 0-.393.681zM9.404 10.498l2.602-1.5 2.607 1.5v2.999l-2.597 1.5-2.607-1.5z';
function svg(bg,body){return '<svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg"><rect width="100" height="100" rx="24" fill="'+bg+'"/>'+body+'</svg>'}
var ICONS={
 youtube:svg('#fff','<rect x="12" y="26" width="76" height="48" rx="15" fill="#ff0033"/><path d="M43 38v24l21-12z" fill="#fff"/>'),
 spotify:svg('#101113','<circle cx="50" cy="50" r="39" fill="#1ed760"/><g fill="none" stroke="#101113" stroke-linecap="round"><path d="M27 39c18-6 39-3 50 4" stroke-width="6.4"/><path d="M30 51c15-4.5 33-2.4 43 4" stroke-width="5.5"/><path d="M33 63c12-3.1 25-1.5 34 3.2" stroke-width="4.7"/></g>'),
 tiktok:svg('#08090d','<g fill="none" stroke-linecap="round" stroke-linejoin="round" stroke-width="8"><path d="M55 19v39a13 13 0 1 1-13-13" stroke="#25f4ee" transform="translate(-2 -1)"/><path d="M55 19c2 12 9 18 20 19" stroke="#25f4ee" transform="translate(-2 -1)"/><path d="M55 19v39a13 13 0 1 1-13-13" stroke="#fe2c55" transform="translate(2 1)"/><path d="M55 19c2 12 9 18 20 19" stroke="#fe2c55" transform="translate(2 1)"/><path d="M55 19v39a13 13 0 1 1-13-13" stroke="#fff"/><path d="M55 19c2 12 9 18 20 19" stroke="#fff"/></g>'),
 settings:svg('url(#settingsBg)','<defs><linearGradient id="settingsBg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#555b65"/><stop offset=".48" stop-color="#343941"/><stop offset="1" stop-color="#242830"/></linearGradient><linearGradient id="gearMetal" x1="0" y1="0" x2=".9" y2="1"><stop stop-color="#f1f3f6"/><stop offset=".28" stop-color="#b9bec7"/><stop offset=".62" stop-color="#777e89"/><stop offset="1" stop-color="#d9dde3"/></linearGradient><radialGradient id="gearHub" cx=".32" cy=".25" r=".8"><stop stop-color="#6b727d"/><stop offset=".55" stop-color="#333942"/><stop offset="1" stop-color="#171b22"/></radialGradient><filter id="gearShadow" x="-25%" y="-25%" width="150%" height="150%"><feGaussianBlur in="SourceAlpha" stdDeviation="1.7" result="blur"/><feOffset dy="2" result="off"/><feComponentTransfer><feFuncA type="linear" slope=".42"/></feComponentTransfer><feMerge><feMergeNode/><feMergeNode in="SourceGraphic"/></feMerge></filter><linearGradient id="gearEdge" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#fff" stop-opacity=".65"/><stop offset="1" stop-color="#252a32" stop-opacity=".65"/></linearGradient></defs><rect x="4" y="4" width="92" height="92" rx="23" fill="none" stroke="#fff" stroke-opacity=".16" stroke-width="1.2"/><g transform="translate(8.5 8.5) scale(3.46)" filter="url(#gearShadow)"><path d="M19.14 12.94c.04-.3.06-.61.06-.94s-.02-.64-.07-.94l2.03-1.58a.5.5 0 0 0 .12-.64l-1.92-3.32a.5.5 0 0 0-.6-.22l-2.39.96a7 7 0 0 0-1.62-.94l-.36-2.54a.5.5 0 0 0-.5-.42h-3.84a.5.5 0 0 0-.5.42l-.36 2.54c-.59.24-1.13.56-1.62.94l-2.39-.96a.5.5 0 0 0-.6.22L2.65 8.84a.5.5 0 0 0 .12.64l2.03 1.58c-.05.3-.07.63-.07.94s.02.64.07.94l-2.03 1.58a.5.5 0 0 0-.12.64l1.92 3.32c.12.22.37.29.6.22l2.39-.96c.5.38 1.03.7 1.62.94l.36 2.54c.05.24.26.42.5.42h3.84c.24 0 .45-.18.5-.42l.36-2.54c.59-.24 1.13-.56 1.62-.94l2.39.96c.22.08.47 0 .6-.22l1.92-3.32a.5.5 0 0 0-.12-.64z" fill="url(#gearMetal)" stroke="url(#gearEdge)" stroke-width=".45" fill-rule="evenodd"/><circle cx="12" cy="12" r="3.55" fill="url(#gearHub)" stroke="#e7eaf0" stroke-opacity=".55" stroke-width=".65"/><circle cx="12" cy="12" r="1.45" fill="#aeb5bf" opacity=".8"/></g>'),
 brave:svg('#fff','<g transform="translate(18 18) scale(2.67)"><path fill="#FB542B" d="m15.68 0l2.096 2.38s1.84-.512 2.709.358c.868.87 1.584 1.638 1.584 1.638l-.562 1.381l.715 2.047s-2.104 7.98-2.35 8.955c-.486 1.919-.818 2.66-2.198 3.633a186 186 0 0 1-4.293 2.916c-.409.256-.92.692-1.38.692s-.97-.436-1.38-.692a186 186 0 0 1-4.293-2.916c-1.38-.973-1.712-1.714-2.197-3.633c-.247-.975-2.351-8.955-2.351-8.955l.715-2.047l-.562-1.381s.716-.768 1.585-1.638c.868-.87 2.708-.358 2.708-.358L8.321 0h7.36zm-3.679 14.936c-.14 0-1.038.317-1.758.69s-1.242.637-1.409.742s-.065.301.087.409s2.194 1.69 2.393 1.866c.198.175.489.464.687.464s.49-.29.688-.464s2.24-1.759 2.392-1.866s.254-.305.087-.41s-.689-.368-1.41-.741c-.72-.373-1.617-.69-1.757-.69m0-11.278s-.409.001-1.022.206s-1.278.46-1.584.46s-2.581-.434-2.581-.434s-2.695 3.262-2.695 3.959s.339.881.68 1.243l2.02 2.149c.192.203.59.511.356 1.066c-.235.555-.58 1.26-.196 1.977c.384.716 1.042 1.194 1.464 1.115c.421-.08 1.412-.598 1.776-.834c.364-.237 1.518-1.19 1.518-1.554s-1.193-1.02-1.413-1.168c-.22-.15-1.226-.725-1.247-.95c-.02-.227-.012-.293.284-.851c.297-.559.831-1.304.742-1.8c-.089-.495-.95-.753-1.565-.986s-1.799-.671-1.947-.74s-.11-.133.339-.175c.448-.043 1.719-.212 2.292-.052s1.552.403 1.632.532c.079.13.149.134.067.579s-.5 2.581-.541 2.96c-.04.38-.12.63.288.724c.409.094 1.097.256 1.333.256s.924-.162 1.333-.256c.408-.093.329-.344.288-.723c-.04-.38-.46-2.516-.541-2.961s-.012-.45.067-.579c.08-.129 1.059-.372 1.632-.532s1.845.009 2.292.052c.449.042.487.107.339.175c-.148.069-1.332.508-1.947.74c-.615.233-1.476.49-1.565.986c-.09.496.445 1.241.742 1.8s.304.624.284.85s-1.026.802-1.247.95c-.22.15-1.413.804-1.413 1.169c0 .364 1.154 1.317 1.518 1.554c.364.236 1.355.755 1.776.834s1.08-.4 1.464-1.115c.384-.716.039-1.422-.195-1.977s.163-.863.355-1.066l2.02-2.149c.341-.362.68-.546.68-1.243s-2.695-3.96-2.695-3.96s-2.274.436-2.58.436s-.972-.256-1.585-.461s-1.022-.206-1.022-.206"/></g>'),
 chatgpt:svg('#f5f5f4','<g transform="translate(25 25) scale(2.08)"><path d="'+P_OA+'" fill="#17191c"/></g>'),
 telegramx:svg('#fff','<defs><linearGradient id="tgBg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#637b91"/><stop offset="1" stop-color="#233b52"/></linearGradient></defs><circle cx="50" cy="50" r="40" fill="url(#tgBg)"/><path d="M21 48l54-21-10 49-17-13-10 9-1-17z" fill="#fff"/><path d="M37 55l29-22-21 27" fill="none" stroke="#c7edff" stroke-width="3"/>'),
 instagram:'<svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg"><defs><linearGradient id="insta" x1="0" y1="1" x2="1" y2="0"><stop stop-color="#ffcf56"/><stop offset=".35" stop-color="#ff693d"/><stop offset=".62" stop-color="#d52d82"/><stop offset="1" stop-color="#6656c9"/></linearGradient></defs><rect width="100" height="100" rx="24" fill="url(#insta)"/><rect x="23" y="23" width="54" height="54" rx="16" fill="none" stroke="#fff" stroke-width="6"/><circle cx="50" cy="50" r="13" fill="none" stroke="#fff" stroke-width="6"/><circle cx="68" cy="33" r="4" fill="#fff"/></svg>',
 whatsapp:svg('url(#waBg)','<defs><linearGradient id="waBg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#62e783"/><stop offset="1" stop-color="#16a957"/></linearGradient></defs><path d="M50 16a34 34 0 0 0-29 51l-5 18 18-5a34 34 0 1 0 16-64z" fill="none" stroke="#fff" stroke-width="6.5" stroke-linejoin="round"/><path d="M38 32c-3 2-5 6-3 11 4 9 12 17 21 20 5 2 9-1 10-6l-9-6-5 4c-5-2-9-6-11-11l4-4-5-8z" fill="#fff"/>'),
 playstore:'<svg viewBox="0 0 96.3 96.3" xmlns="http://www.w3.org/2000/svg"><rect width="96.3" height="96.3" rx="22" fill="#fff"/><g transform="translate(10.593 10.593) scale(.78)"><path fill="#ea4335" d="M46.884 45.762 10.337 84.18l.006.023c1.121 4.171 4.967 7.243 9.534 7.243a9.9 9.9 0 0 0 5.008-1.346l.116-.069 41.138-23.509z"/><path fill="#fbbc04" d="m83.858 39.22-.035-.023-17.76-10.198-20.009 17.635 20.079 19.883L83.8 56.422c3.097-1.657 5.2-4.89 5.2-8.618 0-3.705-2.074-6.921-5.142-8.584"/><path fill="#4285f4" d="M10.335 11.264A9.5 9.5 0 0 0 10 13.78v67.886c.036.974.115 1.715.337 2.514l37.804-37.434z"/><path fill="#34a853" d="m47.154 47.723 18.915-18.73L24.978 5.398A9.96 9.96 0 0 0 19.877 4c-4.567 0-8.419 3.078-9.54 7.255l-.002.01z"/></g></svg>',
 files:svg('url(#filesBg)','<defs><linearGradient id="filesBg" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#6bc5ff"/><stop offset="1" stop-color="#3479db"/></linearGradient></defs><path d="M17 30q0-7 7-7h18l8 9h27q6 0 6 7v31q0 7-7 7H24q-7 0-7-7z" fill="#eaf5ff"/><path d="M17 42h67v29q0 6-7 6H24q-7 0-7-7z" fill="#a8d4ff"/>'),
 pinterest:svg('#e60023','<path d="M48 19c-17 0-26 12-26 25 0 7 3 13 8 15 1 .5 2 0 2-1l2-7c0-1 0-2-1-3-2-2-3-5-3-8 0-10 8-19 21-19 12 0 18 7 18 17 0 13-6 24-15 24-5 0-8-4-7-9l3-13c1-5-2-9-7-9-6 0-11 6-11 13 0 5 2 8 2 8l-5 20c-1 5 0 12 0 13 0 1 1 1 2 0 1-2 5-6 6-11l3-11c2 4 7 7 12 7 16 0 27-14 27-33 0-14-12-28-32-28z" fill="#fff" transform="translate(3 1) scale(.9)"/>'),
 camera:svg('url(#cameraBg)','<defs><linearGradient id="cameraBg" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#707782"/><stop offset="1" stop-color="#343a45"/></linearGradient><radialGradient id="lens"><stop stop-color="#7ea1c9"/><stop offset=".32" stop-color="#263c68"/><stop offset=".7" stop-color="#111827"/><stop offset="1" stop-color="#05070b"/></radialGradient></defs><rect x="10" y="28" width="80" height="52" rx="12" fill="#262c36"/><path d="M29 29l5-9h25l6 9" fill="#202630"/><circle cx="50" cy="53" r="23" fill="#0c111b" stroke="#9aa4b1" stroke-width="3"/><circle cx="50" cy="53" r="18" fill="url(#lens)"/><circle cx="43" cy="46" r="5" fill="#b9d6f7" opacity=".35"/><circle cx="77" cy="39" r="4" fill="#c8d5e2"/>'),
 photos:'<svg viewBox="0 0 512 512" xmlns="http://www.w3.org/2000/svg"><rect width="512" height="512" rx="112" fill="#fff"/><g transform="translate(78 78) scale(.695)"><path fill="#ea4335" d="M267.6 0C338.3 0 395.6 57.3 395.6 128s-57.3 128-128 128H256V11.6C256 5.2 261.3 0 267.6 0z"/><path fill="#fbbc04" d="M128 116.4c70.7 0 128 57.3 128 128V256H11.6C5.2 256 0 250.7 0 244.4c0-70.7 57.3-128 128-128z"/><path fill="#34a853" d="M244.4 256H256v244.4c0 6.4-5.2 11.6-11.6 11.6-70.7 0-128-57.3-128-128s57.3-128 128-128z"/><path fill="#4285f4" d="M256 256h244.4c6.4 0 11.6 5.2 11.6 11.6 0 70.7-57.3 128-128 128-70.7 0-128-57.3-128-128V256z"/></g></svg>', 
 maps:svg('#f6f7f8','<path d="M12 20l25-8 26 9 25-8v65l-25 8-26-9-25 8z" fill="#e8ebee"/><path d="M37 12v65M63 21v65" stroke="#fff" stroke-width="5"/><path d="M12 53l25-9 26 10 25-8" stroke="#f7c66a" stroke-width="7" fill="none"/><path d="M50 24c-13 0-22 9-22 21 0 15 22 34 22 34s22-19 22-34c0-12-9-21-22-21z" fill="#4285f4"/><circle cx="50" cy="45" r="8" fill="#fff"/>'),
 gmail:'<svg viewBox="0 0 192 192" xmlns="http://www.w3.org/2000/svg" aria-hidden="true"><defs><linearGradient id="gmail26green" x1="165" x2="165" y1="44" y2="166" gradientUnits="userSpaceOnUse"><stop stop-color="#60d673"/><stop offset=".17" stop-color="#42c868"/><stop offset=".39" stop-color="#0ebc5f"/><stop offset=".62" stop-color="#00a9bb"/><stop offset=".86" stop-color="#3c90ff"/><stop offset="1" stop-color="#3186ff"/></linearGradient><linearGradient id="gmail26red" x1="8" x2="184" y1="46.13" y2="46.13" gradientUnits="userSpaceOnUse"><stop offset=".08" stop-color="#ff63a0"/><stop offset=".3" stop-color="#fc413d"/><stop offset=".5" stop-color="#fc413d"/><stop offset=".65" stop-color="#fc413d"/><stop offset=".72" stop-color="#fc5c30"/><stop offset=".86" stop-color="#feb10c"/><stop offset=".91" stop-color="#fec700"/><stop offset=".96" stop-color="#ffdb0f"/></linearGradient></defs><rect width="192" height="192" rx="43" fill="#fff"/><g transform="translate(13 13) scale(.865)"><path fill="url(#gmail26green)" d="M146 44h38v110c0 6.627-5.373 12-12 12h-20a6 6 0 0 1-6-6z"/><path fill="#fc413d" d="M46 44H8v110c0 6.627 5.373 12 12 12h20a6 6 0 0 0 6-6z"/><path fill="url(#gmail26red)" d="M39.226 30.456c-8.033-6.752-20.018-5.714-26.77 2.319-6.752 8.032-5.714 20.017 2.319 26.77l76.078 63.949a8 8 0 0 0 10.295 0l76.078-63.95c8.032-6.752 9.07-18.737 2.318-26.77-6.752-8.032-18.737-9.07-26.769-2.318L96 78.18z"/></g></svg>',
 drive:svg('#fff','<path d="M37 13h17l31 54H68z" fill="#ffba00"/><path d="M37 13h17L22 68H5z" fill="#0f9d58"/><path d="M5 68h63l-8 15H14z" fill="#4285f4"/><path d="M22 68l8-14h40l8 14z" fill="#fff" opacity=".98"/>'),
 clock:svg('#151922','<circle cx="50" cy="50" r="38" fill="#f5f7fb"/><circle cx="50" cy="50" r="34" fill="none" stroke="#9aa3b2" stroke-width="2"/><g stroke="#657081" stroke-width="2" stroke-linecap="round"><path d="M50 20v5M50 75v5M20 50h5M75 50h5"/></g><path d="M50 50V28M50 50l18 10" stroke="#343b48" stroke-width="4" stroke-linecap="round"/><circle cx="50" cy="50" r="4" fill="#4285f4"/>'),
 calendar:svg('#fff','<rect x="13" y="20" width="74" height="67" rx="9" fill="#fff" stroke="#dadde3" stroke-width="2"/><path d="M13 29q0-9 9-9h56q9 0 9 9v12H13z" fill="#4285f4"/><path d="M31 13v16M69 13v16" stroke="#697381" stroke-width="6" stroke-linecap="round"/><text x="50" y="72" text-anchor="middle" font-size="34" font-weight="600" fill="#333b49">16</text>'),
 contacts:svg('#f5f5f7','<circle cx="50" cy="38" r="17" fill="#6f94d5"/><path d="M19 83c2-17 13-26 31-26s29 9 31 26z" fill="#6f94d5"/><circle cx="50" cy="50" r="39" fill="none" stroke="#d7dbe3" stroke-width="2"/>'),
 phone:svg('url(#phoneBg)','<defs><linearGradient id="phoneBg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#52d778"/><stop offset="1" stop-color="#0b9d58"/></linearGradient></defs><path d="M31 19c-5 1-9 7-8 13 4 20 23 39 43 43 6 1 12-3 14-8l-15-10-8 8c-9-4-17-12-21-21l8-8z" fill="#fff" transform="scale(.88) translate(7 7)"/>'),
 messages:svg('url(#msgBg)','<defs><linearGradient id="msgBg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#60d58a"/><stop offset="1" stop-color="#159f72"/></linearGradient></defs><path d="M50 18c-20 0-35 13-35 30 0 10 6 19 16 24l-4 12 16-6c3 1 5 1 8 1 20 0 35-13 35-31S70 18 50 18z" fill="#fff"/><path d="M31 48h38M31 59h24" stroke="#39b77b" stroke-width="5" stroke-linecap="round"/>'),
 chrome:svg('#f8f9fa','<circle cx="50" cy="50" r="40" fill="#fbbc04"/><path d="M50 50H10A40 40 0 0 1 85.5 30H50z" fill="#ea4335"/><path d="M50 50l20 34.6A40 40 0 0 1 10 50z" fill="#34a853"/><path d="M85.5 30A40 40 0 0 1 70 84.6L50 50z" fill="#fbbc04"/><circle cx="50" cy="50" r="18.5" fill="#4285f4" stroke="#eaf0fa" stroke-width="5"/>'),
 notes:svg('#f5c84c','<rect x="21" y="13" width="58" height="74" rx="9" fill="#fffefa"/><rect x="21" y="13" width="58" height="17" rx="9" fill="#f4c548"/><path d="M33 43h34M33 54h34M33 65h25" stroke="#c3c5cb" stroke-width="4" stroke-linecap="round"/><path d="M21 30h58" stroke="#e3b738" stroke-width="1.5"/>'),
 stopwatch:svg('#17191d','<circle cx="50" cy="50" r="39" fill="#f4f4f6"/><circle cx="50" cy="50" r="36" fill="none" stroke="#d7d9de" stroke-width="2"/><g stroke="#737985" stroke-width="2.4" stroke-linecap="round"><path d="M50 17v6M50 77v6M17 50h6M77 50h6M26.7 26.7l4.2 4.2M69.1 69.1l4.2 4.2M73.3 26.7l-4.2 4.2M30.9 69.1l-4.2 4.2"/></g><path d="M50 50V29M50 50l17 10" stroke="#333943" stroke-width="4" stroke-linecap="round"/><circle cx="50" cy="50" r="4.5" fill="#d58f5e"/>')
};
ICONS.claude=svg('#faf8f3','<path d="M14.1432 24.1335 L28.2954 32.0748 L28.5324 32.7669 L28.2954 33.1494 L27.6033 33.1494 L25.2354 33.2952 L17.1486 33.5139 L10.1361 33.8052 L3.3423 34.1694 L1.6302 34.5339 L0.0273 36.6465 L0.1911 37.7031 L1.6302 38.6685 L3.6882 38.4861 L8.2419 38.1765 L15.072 37.7031 L20.0262 37.4115 L27.3666 36.6465 L28.5324 36.6465 L28.6962 37.1202 L28.2954 37.4115 L27.9858 37.7031 L20.919 42.4932 L13.269 47.5569 L9.2622 50.4711 L7.0947 51.9465 L6.0018 53.3307 L5.5284 56.3541 L7.4955 58.5216 L10.1364 58.3395 L10.8102 58.1574 L13.4877 56.0994 L19.2069 51.6732 L26.6748 46.1724 L27.7677 45.2619 L28.2048 45.5715 L28.2594 45.7899 L27.7674 46.6098 L23.7057 53.9499 L19.3707 61.4178 L17.4402 64.5138 L16.9302 66.372 C16.7481 67.137 16.6206 67.7742 16.6206 68.5575 L18.861 71.5995 L20.0991 72 L23.0862 71.5992 L24.3432 70.5066 L26.2008 66.2625 L29.2062 59.5779 L33.8691 50.4891 L35.235 47.7936 L35.9637 45.2982 L36.2367 44.5332 L36.7104 44.5332 L36.7104 44.9703 L37.0929 50.0883 L37.8033 56.3724 L38.4954 64.4595 L38.7321 66.7362 L39.8613 69.4683 L42.1017 70.9437 L43.8501 70.1058 L45.2892 68.0478 L45.0888 66.7179 L44.2329 61.1628 L42.5571 52.4565 L41.4642 46.6278 L42.1017 46.6278 L42.8304 47.3565 L45.7809 51.2724 L50.7351 57.4653 L52.9209 59.9241 L55.4709 62.6379 L57.1101 63.9312 L60.2064 63.9312 L62.4834 60.5433 L61.4634 57.0462 L58.2759 53.0028 L55.6347 49.5786 L51.8463 44.4786 L49.4784 40.3986 L49.6971 40.0707 L50.2617 40.1256 L58.8222 41.9466 L63.4485 42.7848 L68.9673 43.7319 L71.4627 42.5661 L71.7357 41.3823 L70.7523 38.9598 L64.8513 37.5027 L57.9297 36.1185 L47.6205 33.6777 L47.493 33.5865 L47.6388 33.4044 L52.2834 32.9673 L54.2688 32.8581 L59.1318 32.8581 L68.1843 32.184 L70.5519 30.618 L71.9727 28.7052 L71.7357 27.2481 L68.0931 25.3902 L63.1752 26.556 L51.7002 29.2881 L47.7663 30.2718 L47.2197 30.2718 L47.2197 29.9439 L50.4984 26.7381 L56.5089 21.3105 L64.0314 14.3163 L64.4139 12.5859 L63.4485 11.2197 L62.4285 11.3655 L55.8168 16.338 L53.2668 18.5784 L47.493 23.4414 L47.1105 23.4414 L47.1105 22.9314 L48.4401 20.9826 L55.4709 10.4184 L55.8351 7.1763 L55.3251 6.12 L53.5038 5.4825 L51.5001 5.8467 L47.3838 11.6205 L43.14 18.123 L39.7158 23.9514 L39.2967 23.7144 L37.2747 1.9488 L36.3279 0.8379 L34.1421 0 L32.3208 1.3842 L31.3554 3.6246 L32.3208 8.0505 L33.4866 13.8243 L34.4337 18.4143 L35.2896 24.1155 L35.7996 26.0097 L35.7633 26.1372 L35.3442 26.0826 L31.0458 20.181 L24.507 11.3472 L19.3341 5.8104 L18.0957 5.3184 L15.9465 6.4296 L16.1466 8.415 L17.349 10.1817 L24.507 19.2888 L28.8237 24.9348 L31.6107 28.1952 L31.5921 28.6689 L31.4283 28.6689 L12.4128 16.3197 L9.0249 15.8826 L7.5678 17.2488 L7.7502 19.4889 L8.4423 20.2176 L14.1615 24.1518 Z" transform="translate(15 15)" fill="#D97757"/>');

var APPS={
 playstore:['Play Store','#fff'],youtube:['YouTube','#fff'],spotify:['Spotify','#0b0d0f'],tiktok:['TikTok','#090a0f'],
 files:['Meus arquivos','#f4f8ff'],settings:['Configurar','#303a4b'],brave:['Brave','#fff'],chatgpt:['ChatGPT','#f5f5f4'],pinterest:['Pinterest','#e60023'],
 telegramx:['Telegram X','#fff'],claude:['Claude','#dc8068'],instagram:['Instagram','#d52d82'],whatsapp:['WhatsApp','#16a957'],
 maps:['Maps','#f6f7f8'],gmail:['Gmail','#fff'],drive:['Drive','#fff'],calendar:['Agenda','#fff'],chrome:['Chrome','#fff'],
 notes:['Notas','#f5c84c'],stopwatch:['Relógio','#17191d'],photos:['Fotos','#fff']
};
function iconHTML(id){return '<div class="app-icon" aria-hidden="true">'+(ICONS[id]||ICONS.notes)+'</div>'}
function appHTML(id,digit,label){if(!APPS[id])return '';return '<button class="app" type="button" data-id="'+id+'"'+(digit?' data-digit="'+digit+'"':'')+' aria-label="'+esc(APPS[id][0])+'">'+iconHTML(id)+(label===false?'':'<span class="app-label">'+esc(APPS[id][0])+'</span>')+'</button>'}
var NUMBER_PAGE_1=['playstore','youtube','spotify','tiktok','files','settings','brave','chatgpt','pinterest'];
var NUMBER_PAGE_2=['telegramx','claude','instagram','whatsapp','maps','gmail','drive','calendar','chrome'];
var PAGES=[];
function buildPages(){
 var first=NUMBER_PAGE_1.slice(0,9);
 PAGES=[first,NUMBER_PAGE_2.slice(0,9),['notes','stopwatch']];
}
function renderHome(){
 buildPages();
 var searchWidget='<div class="searchbar" id="searchbar"><svg class="glogo" viewBox="0 0 48 48" aria-hidden="true"><path fill="#4285F4" d="M43.6 24.5c0-1.4-.1-2.8-.4-4.1H24v7.8h11a9.4 9.4 0 0 1-4.1 6.2l6.4 5C41 35.8 43.6 30.7 43.6 24.5z"/><path fill="#34A853" d="M24 44c5.5 0 10.1-1.8 13.4-4.9l-6.4-5c-1.8 1.2-4.1 1.9-7 1.9-5.4 0-10-3.6-11.6-8.6l-6.6 5.1C9.2 39.4 16 44 24 44z"/><path fill="#FBBC05" d="M12.4 27.4a12 12 0 0 1 0-6.8l-6.6-5.1a20 20 0 0 0 0 17z"/><path fill="#EA4335" d="M24 11.9c3 0 5.7 1 7.8 3.1l5.8-5.8C34.1 6.1 29.5 4 24 4 16 4 9.2 8.6 5.8 15.5l6.6 5.1c1.6-5.1 6.2-8.7 11.6-8.7z"/></svg><input id="homeSearch" type="search" placeholder="" autocomplete="off" aria-label="Pesquisar"><div class="search-tools"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><rect x="9" y="2.5" width="6" height="12" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/></svg><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 8V5a1 1 0 0 1 1-1h3M16 4h3a1 1 0 0 1 1 1v3M20 16v3a1 1 0 0 1-1 1h-3M8 20H5a1 1 0 0 1-1-1v-3"/><circle cx="12" cy="12" r="3"/></svg></div></div>';
 $track.innerHTML=PAGES.map(function(ids,pi){return '<div class="page" data-page="'+pi+'">'+(pi===0?searchWidget:'')+ids.map(function(id,i){var digit=i<9?i+1:0;return appHTML(id,digit,true)}).join('')+'</div>'}).join('');
 $dots.innerHTML=PAGES.map(function(_,i){return '<button type="button" aria-label="Página '+(i+1)+'" data-page-to="'+i+'" class="'+(i===S.page?'active':'')+'"></button>'}).join('');
 $dock.innerHTML=appHTML('photos',0,false);
 setPage(Math.min(S.page,PAGES.length-1),false);
 // O campo de pesquisa só existe depois que renderHome injeta o widget no DOM.
 var homeSearch=$('#homeSearch');
 if(homeSearch){
  homeSearch.addEventListener('keydown',function(e){
   if(e.key==='Enter'&&this.value.trim()){showSnack('Pesquisa: '+this.value.trim());this.blur()}
  });
  homeSearch.addEventListener('focus',function(){showToast('Pesquisa do dispositivo')});
 }
}
function setPage(n,animate){S.page=Math.max(0,Math.min(PAGES.length-1,n));$home.classList.toggle('page-other',S.page!==0);$track.style.transition=animate===false?'none':'';$track.style.transform='translate3d('+(-S.page*($pager.clientWidth||1))+'px,0,0)';$$('#dots button').forEach(function(b,i){b.classList.toggle('active',i===S.page)});}
function saveSequence(){try{localStorage.setItem('moto_force_sequence',JSON.stringify(S.seq));if(S.timerForce!==null)localStorage.setItem('moto_timer_force',String(S.timerForce));else localStorage.removeItem('moto_timer_force')}catch(e){}}
function loadSequence(){try{var a=JSON.parse(localStorage.getItem('moto_force_sequence')||'[]');if(Array.isArray(a))S.seq=a.slice(0,2).map(function(n){return Math.max(1,Math.min(9,parseInt(n,10)||1))});var tf=localStorage.getItem('moto_timer_force');S.timerForce=tf!==null?Math.max(1,parseInt(tf,10)||1):null}catch(e){S.seq=[];S.timerForce=null}}
function showSnack(msg){var el=$('#snackbar');el.textContent=msg;el.classList.add('show');clearTimeout(snackTimer);snackTimer=setTimeout(function(){el.classList.remove('show')},1900)}
function showToast(msg){var el=$('#toast');el.textContent=msg;el.classList.add('show');clearTimeout(toastTimer);toastTimer=setTimeout(function(){el.classList.remove('show')},1900)}
function getNumber(){if(S.timerForce!==null)return S.timerForce;if(S.seq.length<cfg.digits)return null;return parseInt(S.seq.slice(0,cfg.digits).join(''),10)}
function resetSequence(){S.seq=[];S.timerForce=null;saveSequence()}
function recordDigit(page,digit){if(page<0||page>1||!digit)return false;S.timerForce=null;if(page===0){S.seq=[digit]}else{if(!S.seq.length)return false;S.seq[1]=digit;S.seq.length=2}saveSequence();if(navigator.vibrate)try{navigator.vibrate(18)}catch(e){};return true}
/* Gesto Force: arraste para a esquerda começando em um dos nove apps da tela atual. */
$pager.addEventListener('pointerdown',function(e){
 if(S.open||e.button===2)return;
 var app=e.target.closest('.app');
 drag={id:e.pointerId,x:e.clientX,y:e.clientY,dx:0,dy:0,moved:false,horizontal:false,sourcePage:S.page,digit:app&&app.dataset.digit?parseInt(app.dataset.digit,10):0,startedAt:Date.now()};
 $track.style.transition='none';
});
window.addEventListener('pointermove',function(e){
 if(!drag||e.pointerId!==drag.id)return;
 drag.dx=e.clientX-drag.x;drag.dy=e.clientY-drag.y;
 if(Math.abs(drag.dx)>9||Math.abs(drag.dy)>9)drag.moved=true;
 if(!drag.horizontal&&Math.abs(drag.dx)>Math.abs(drag.dy)+4)drag.horizontal=true;
 if(drag.horizontal){e.preventDefault();var width=$pager.clientWidth||1,base=-drag.sourcePage*width,edge=0;
  var t=base+drag.dx,min=-(PAGES.length-1)*width,max=0;
  if(t>max)t=max+(t-max)*.23;if(t<min)t=min+(t-min)*.23;
  $track.style.transform='translate3d('+t+'px,0,0)';
 }
});
function finishDrag(e){
 if(!drag||e.pointerId!==drag.id)return;
 var g=drag;drag=null;try{$pager.releasePointerCapture(g.id)}catch(_){ }
 var width=$pager.clientWidth||1,dx=g.dx,dt=Math.max(1,Date.now()-g.startedAt),velocity=dx/dt;
 if(g.horizontal){suppressClick=true;setTimeout(function(){suppressClick=false},260);$track.style.transition='';
  var next=g.sourcePage;
  if(dx<-Math.max(48,width*.16)||velocity<-.48)next=Math.min(PAGES.length-1,g.sourcePage+1);
  else if(dx>Math.max(48,width*.16)||velocity>.48)next=Math.max(0,g.sourcePage-1);
  if(next===g.sourcePage){setPage(g.sourcePage,true);return}
  if(next===g.sourcePage+1&&g.sourcePage<=1&&g.digit){recordDigit(g.sourcePage,g.digit)}
  if(next<g.sourcePage&&g.sourcePage===1){S.seq=S.seq.slice(0,1);saveSequence()}
  setPage(next,true);return;
 }
 $track.style.transition='';
}
window.addEventListener('pointerup',finishDrag);window.addEventListener('pointercancel',finishDrag);
$pager.addEventListener('click',function(e){
 if(suppressClick||S.open)return;
 var app=e.target.closest('.app');if(app){blankTapCount=0;clearTimeout(blankTapTimer);openApp(app.dataset.id,app)}
});
$dock.addEventListener('click',function(e){var app=e.target.closest('.app');if(app&&!S.open)openApp(app.dataset.id,app)});
$home.addEventListener('click',function(e){
 if(suppressClick||S.open||S.page!==0)return;
 if(e.target.closest('.app,.searchbar,.page-indicators,.home-dock'))return;
 blankTapCount++;clearTimeout(blankTapTimer);blankTapTimer=setTimeout(function(){blankTapCount=0},1500);
 if(blankTapCount>=4){blankTapCount=0;clearTimeout(blankTapTimer);wallpaperPicker.click()}
});
$dots.addEventListener('click',function(e){var b=e.target.closest('[data-page-to]');if(!b)return;var n=parseInt(b.dataset.pageTo,10);if(n>S.page){setPage(n,true)}else{if(n===0&&S.page>0){S.seq=[];saveSequence()}setPage(n,true)}});
/* Pressionar os indicadores por mais tempo limpa a sequência, sem barra de sistema. */
var dotHold=null;$dots.addEventListener('pointerdown',function(){dotHold=setTimeout(resetSequence,850)});['pointerup','pointerleave','pointercancel'].forEach(function(ev){$dots.addEventListener(ev,function(){clearTimeout(dotHold)})});
function loadCfg(){return fetch('/api/config',{cache:'no-store'}).then(function(r){if(!r.ok)throw new Error('config');return r.json()}).then(function(j){cfg=Object.assign({},DEF,j||{});cfg.digits=Math.max(1,Math.min(2,parseInt(cfg.digits,10)||2));if(!Array.isArray(cfg.movies)||!cfg.movies.length)cfg.movies=DEF.movies;}).catch(function(){try{var old=JSON.parse(localStorage.getItem('moto_cfg')||'null');if(old)cfg=Object.assign({},DEF,old)}catch(e){cfg=DEF}})}
function openApp(id,el){
 if(!APPS[id])return;
 S.open=id;S.noteEditor=false;S.searchText='';
 $home.classList.add('hidden');$overlay.innerHTML='';$overlay.classList.add('show');
 if(id==='notes')renderNotes();else if(id==='stopwatch')renderStopwatch();else if(id==='photos'){photosTab='albums';photosAlbumFilter=null;photosSearchMatches=null;renderPhotos();restorePhotos().then(function(){if(S.open==='photos')renderPhotos()});}else renderGeneric(id);
}
function closeApp(){if(!S.open)return;if(stopwatch.clockInterval){clearInterval(stopwatch.clockInterval);stopwatch.clockInterval=null;}S.open=null;S.noteEditor=false;$overlay.classList.remove('show');$home.classList.remove('hidden');setTimeout(function(){if(!S.open)$overlay.innerHTML=''},230)}
function renderGeneric(id){var a=APPS[id];$overlay.innerHTML='<div class="generic-app"><div class="generic-toolbar"><button data-action="close" aria-label="Voltar"><svg viewBox="0 0 24 24"><path d="M15 5l-7 7 7 7"/></svg></button><span>'+esc(a[0])+'</span></div><div class="generic-center'+(id==='brave'?' generic-center--brave':'')+'">'+iconHTML(id)+'<strong>'+esc(a[0])+'</strong></div></div>'}
function photosSvg(name){
 var paths={plus:'<path d="M12 5v14M5 12h14"/>',bell:'<path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4"/>',star:'<path d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-3-5.6 3 1.1-6.2L3 9.6l6.2-.9z"/>',trash:'<path d="M4 7h16M10 11v6m4-6v6M6 7l1 14h10l1-14M9 7V4h6v3"/>',phone:'<rect x="6" y="2.5" width="12" height="19" rx="2"/><path d="M10 5h4M10 18h4"/>',image:'<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="m21 15-5-5L5 21"/>',search:'<circle cx="10.8" cy="10.8" r="6.8"/><path d="m16 16 5 5"/>',create:'<path d="m4 20 4.2-1 10.9-10.9a2.1 2.1 0 0 0-3-3L5.2 16zM14.8 6.2l3 3"/>',album:'<path d="M4 19V5m5 14V9m5 10V3m5 16v-7"/>',photo:'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="m5 17 5-5 3 3 2-2 4 4"/>'};
 return '<svg viewBox="0 0 24 24" aria-hidden="true">'+(paths[name]||paths.image)+'</svg>';
}
function photoAlbumGroups(){
 var groups={},order=[];
 photoLibrary.forEach(function(photo,index){var n=(photo.name||'').toLowerCase(),key='Todas as fotos';if(/screenshot|screen.?shot|captura|print/.test(n))key='Screenshots';else if(/pin|wallpaper|fundo/.test(n))key='Pins';else if(/download|baixad/.test(n))key='Download';if(!groups[key]){groups[key]=[];order.push(key)}groups[key].push(index)});
 return order.map(function(name){return {name:name,indices:groups[name]}});
}
function renderPhotos(){
 var groups=photoAlbumGroups(),content='',active=photosTab;
 if(active==='albums'){
  var cards=groups.map(function(group){var photo=photoLibrary[group.indices[0]],cover=photo?'<img src="'+photo.url+'" alt="">':'<div class="photos-album-placeholder">'+photosSvg('image')+'</div>';return '<button type="button" class="photos-album" data-action="photos-album" data-album="'+esc(group.name)+'"><span class="photos-album-cover">'+cover+'</span><span class="photos-album-name">'+esc(group.name)+'</span><span class="photos-album-count">'+group.indices.length+' '+(group.indices.length===1?'item':'itens')+'</span></button>'}).join('');
  content=cards||'<div class="photos-empty">'+photosSvg('image')+'<b>Nenhuma foto selecionada</b><span>Adicione fotos do dispositivo para montar seus álbuns. O acesso à galeria é autorizado pelo seletor do aparelho.</span></div>';
 }else if(active==='photos'){
  var indices=photosAlbumFilter?((groups.filter(function(g){return g.name===photosAlbumFilter})[0]||{indices:[]}).indices):photoLibrary.map(function(_,i){return i});
  content=indices.length?'<div class="photos-albums">'+indices.map(function(index){var photo=photoLibrary[index];return '<button type="button" class="photos-album photo-tile" data-action="photo-view" data-photo-index="'+index+'" aria-label="Abrir foto"><span class="photos-album-cover"><img src="'+photo.url+'" alt="" loading="lazy"></span></button>'}).join('')+'</div>':'<div class="photos-empty">'+photosSvg('image')+'<b>Suas fotos aparecerão aqui</b><span>Toque no botão + para escolher imagens da galeria do dispositivo.</span></div>';
 }else if(active==='search'){
  content='<div class="photos-empty">'+photosSvg('search')+'<b>Pesquisar na sua galeria</b><span>As fotos selecionadas aparecerão aqui e poderão ser encontradas pelos nomes dos arquivos.</span><input class="photos-search-input" id="photosSearchInput" placeholder="Pesquisar fotos" style="margin-top:18px;width:100%;max-width:280px;padding:13px 16px;border-radius:24px;background:#292a2e;color:#eee;border:1px solid #45464a"></div>';
 }else{
  content='<div class="photos-empty">'+photosSvg('create')+'<b>Criar</b><span>Crie uma animação, colagem ou filme com as imagens selecionadas.</span><button type="button" class="photos-create-action" data-action="photos-pick">Escolher fotos</button></div>';
 }
 var logo=ICONS.photos||'';
 $overlay.innerHTML='<section class="photos-app" aria-label="Fotos"><header class="photos-toolbar"><button type="button" class="photos-back" data-action="close" aria-label="Voltar ao início"><svg viewBox="0 0 24 24"><path d="M15 5l-7 7 7 7"/></svg></button><span class="photos-brand">'+logo+'</span><button type="button" class="photos-toolbar-action" data-action="photos-pick" aria-label="Adicionar fotos">'+photosSvg('plus')+'</button><button type="button" class="photos-toolbar-action" data-action="photos-notifications" aria-label="Notificações">'+photosSvg('bell')+'</button><button type="button" class="photos-avatar" data-action="photos-profile" aria-label="Conta">M</button></header><div class="photos-shortcuts"><button type="button" class="photos-chip" data-action="photos-shortcut" data-shortcut="Favoritos">'+photosSvg('star')+'<span>Favoritos</span></button><button type="button" class="photos-chip" data-action="photos-shortcut" data-shortcut="Lixeira">'+photosSvg('trash')+'<span>Lixeira</span></button><button type="button" class="photos-chip" data-action="photos-shortcut" data-shortcut="Pins"><img class="photos-chip-thumb" src="'+(photoLibrary[0]?photoLibrary[0].url:'')+'" alt="" onerror="this.style.visibility=\'hidden\'"><span>Pins</span></button><button type="button" class="photos-chip" data-action="photos-shortcut" data-shortcut="Capturas de tela">'+photosSvg('phone')+'<span>Capturas de tela</span></button></div><div class="photos-content" id="photosContent">'+content+'</div><nav class="photos-nav" aria-label="Navegação Fotos"><button type="button" data-action="photos-tab" data-tab="photos" class="'+(active==='photos'?'active':'')+'"><span class="photos-nav-icon">'+photosSvg('photo')+'</span>Fotos</button><button type="button" data-action="photos-tab" data-tab="albums" class="'+(active==='albums'?'active':'')+'"><span class="photos-nav-icon">'+photosSvg('album')+'</span>Álbuns</button><button type="button" data-action="photos-tab" data-tab="create" class="'+(active==='create'?'active':'')+'"><span class="photos-nav-icon">'+photosSvg('create')+'</span>Criar</button><button type="button" data-action="photos-tab" data-tab="search" class="'+(active==='search'?'active':'')+'"><span class="photos-nav-icon">'+photosSvg('search')+'</span>Pesquisar</button></nav><div class="photos-viewer" id="photosViewer" hidden><div class="photos-viewer-bar"><button type="button" data-action="photo-close" aria-label="Fechar">‹</button><span class="photos-viewer-name" id="photosViewerName" aria-hidden="true"></span></div><img id="photosViewerImage" alt="Foto selecionada"></div></section>';
}
function showPhoto(index,dir){var photo=photoLibrary[index],viewer=$('#photosViewer'),img=$('#photosViewerImage'),name=$('#photosViewerName');if(!photo||!viewer||!img)return;photosViewerIndex=index;img.classList.remove('photo-enter-next','photo-enter-prev');img.src=photo.url;name.textContent='';viewer.hidden=false;if(dir){void img.offsetWidth;img.classList.add(dir>0?'photo-enter-next':'photo-enter-prev');}}
function movePhoto(dir){if(photosViewerIndex<0||!photoLibrary.length)return;var indices;if(photosTab==='search'&&photosSearchMatches)indices=photosSearchMatches.slice();else if(photosTab==='photos'&&photosAlbumFilter){var groups=photoAlbumGroups(),group=groups.filter(function(g){return g.name===photosAlbumFilter})[0];indices=group?group.indices.slice():[];}else indices=photoLibrary.map(function(_,i){return i});var pos=indices.indexOf(photosViewerIndex),nextPos=pos+dir;if(pos<0||nextPos<0||nextPos>=indices.length)return;showPhoto(indices[nextPos],dir);}
/* Biblioteca Fotos persistente em IndexedDB: guarda os arquivos escolhidos no aparelho,
   não apenas URLs temporárias, para que continuem lá depois de sair ou reabrir o PWA. */
var photosDbPromise=null,photosLoaded=false,photosLoading=false;
function openPhotosDb(){
 if(!window.indexedDB)return Promise.reject(new Error('IndexedDB indisponível'));
 if(!photosDbPromise)photosDbPromise=new Promise(function(resolve,reject){
  var req=indexedDB.open('motorola-force-photo-library',1);
  req.onupgradeneeded=function(){var db=req.result;if(!db.objectStoreNames.contains('photos'))db.createObjectStore('photos',{keyPath:'id'});};
  req.onsuccess=function(){
   var db=req.result;
   try{if(navigator.storage&&navigator.storage.persist)navigator.storage.persist().catch(function(){});}catch(e){}
   resolve(db);
  };
  req.onerror=function(){reject(req.error||new Error('Falha ao abrir biblioteca'))};
 });
 return photosDbPromise;
}
function photoId(){return 'p'+Date.now().toString(36)+Math.random().toString(36).slice(2,9)}
function persistPhoto(file){
 var id=photoId(),name=file.name||'Imagem';
 return openPhotosDb().then(function(db){return new Promise(function(resolve,reject){
  var tx=db.transaction('photos','readwrite');tx.objectStore('photos').put({id:id,name:name,blob:file,addedAt:Date.now()});
  tx.oncomplete=function(){resolve({id:id,name:name,url:URL.createObjectURL(file)})};
  tx.onerror=function(){reject(tx.error||new Error('Falha ao salvar foto'))};
  tx.onabort=function(){reject(tx.error||new Error('Salvamento cancelado'))};
 })});
}
function restorePhotos(){
 if(photosLoaded)return Promise.resolve(photoLibrary);
 if(photosLoading)return new Promise(function(resolve){var wait=setInterval(function(){if(!photosLoading){clearInterval(wait);resolve(photoLibrary)}},50)});
 photosLoading=true;
 return openPhotosDb().then(function(db){return new Promise(function(resolve,reject){
  var tx=db.transaction('photos','readonly'),req=tx.objectStore('photos').getAll();
  req.onsuccess=function(){resolve(req.result||[])};
  req.onerror=function(){reject(req.error||new Error('Falha ao ler fotos'))};
 })}).then(function(records){
  records.sort(function(a,b){return (a.addedAt||0)-(b.addedAt||0)});
  records.forEach(function(item){if(item&&item.blob&&item.id&&!photoLibrary.some(function(p){return p.id===item.id}))photoLibrary.push({id:item.id,name:item.name||'Imagem',url:URL.createObjectURL(item.blob)});});
  photosLoaded=true;photosLoading=false;return photoLibrary;
 }).catch(function(){photosLoading=false;photosLoaded=true;return photoLibrary});
}
photosPicker.addEventListener('change',function(){
 var files=Array.prototype.slice.call(photosPicker.files||[]);photosPicker.value='';
 var valid=files.filter(function(file){return file&&file.type&&file.type.indexOf('image/')===0});
 if(!valid.length)return;
 Promise.all(valid.map(function(file){return persistPhoto(file).catch(function(){return {id:photoId(),name:file.name||'Imagem',url:URL.createObjectURL(file),volatile:true}})})).then(function(items){
  items.forEach(function(item){if(!photoLibrary.some(function(p){return p.id===item.id}))photoLibrary.push(item)});
  if(items.some(function(item){return item.volatile}))showToast('Algumas fotos só puderam ficar nesta sessão');
  if(S.open==='photos')renderPhotos();
 });
});

/* Deslizar horizontalmente no visualizador para trocar de foto com transição suave. */
$overlay.addEventListener('pointerdown',function(e){var viewer=e.target.closest('#photosViewer');if(!viewer||viewer.hidden)return;photoSwipe={id:e.pointerId,x:e.clientX,y:e.clientY,dx:0,dy:0};});
$overlay.addEventListener('pointermove',function(e){if(!photoSwipe||e.pointerId!==photoSwipe.id)return;photoSwipe.dx=e.clientX-photoSwipe.x;photoSwipe.dy=e.clientY-photoSwipe.y;});
$overlay.addEventListener('pointerup',function(e){if(!photoSwipe||e.pointerId!==photoSwipe.id)return;var g=photoSwipe;photoSwipe=null;if(Math.abs(g.dx)>52&&Math.abs(g.dx)>Math.abs(g.dy)*1.25)movePhoto(g.dx<0?1:-1);});
$overlay.addEventListener('pointercancel',function(){photoSwipe=null});
$overlay.addEventListener('input',function(e){if(e.target&&e.target.id==='photosSearchInput'){var q=e.target.value.toLowerCase(),box=$('#photosContent');if(!box)return;var found=photoLibrary.map(function(p,i){return {p:p,i:i}}).filter(function(x){return x.p.name.toLowerCase().indexOf(q)>=0});photosSearchMatches=found.map(function(x){return x.i});box.innerHTML=found.length?'<div class="photos-albums">'+found.map(function(x){return '<button type="button" class="photos-album" data-action="photo-view" data-photo-index="'+x.i+'"><span class="photos-album-cover"><img src="'+x.p.url+'" alt=""></span><span class="photos-album-name">'+esc(x.p.name)+'</span></button>'}).join('')+'</div>':'<div class="photos-empty"><b>Nenhum resultado</b></div>';}});


function noteTime(seed){
 var key=String(seed||'default'),hash=2166136261;
 for(var i=0;i<key.length;i++){hash^=key.charCodeAt(i);hash=Math.imul(hash,16777619);}
 hash=hash>>>0;
 var daysAgo=2+(hash%4),d=new Date();d.setDate(d.getDate()-daysAgo);
 var hour=9+(Math.floor(hash/7)%9),minute=(Math.floor(hash/97)%60);
 return d.toLocaleDateString('pt-BR',{day:'numeric',month:'short'})+' · '+String(hour).padStart(2,'0')+':'+String(minute).padStart(2,'0');
}
function buildList(n){
 var forced=String(cfg.forced_movie||'Shrek'),max=Math.pow(10,cfg.digits)-1;
 var base=(cfg.movies||[]).filter(function(m){return String(m).toLowerCase()!==forced.toLowerCase()});
 if(!base.length)base=['Titanic','Avatar','Matrix','O Rei Leão'];
 var out=[],b=0,pos=n;
 if(!pos)pos=1+Math.floor(Math.random()*max);
 pos=Math.max(1,Math.min(max,pos));
 for(var p=1;p<=max;p++)out.push(p===pos?forced:base[(b++)%base.length]);
 return {items:out,position:pos};
}
var noteData=null, noteDataKey=null, cardData=null, cardDataKey=null;
var forcedNoteState={id:'force',title:'Filmes',bodyText:null,pinned:false,updatedAt:''};
var forcedCardState={id:'force-cards',title:'Baralho',bodyText:null,pinned:false,updatedAt:''};
var customNotes=[];
var activeNote=null;
function saveNotesState(){try{localStorage.setItem('moto_notes_state',JSON.stringify({forced:forcedNoteState,cards:forcedCardState,custom:customNotes}));}catch(e){}}
function loadNotesState(){
 try{
  var v=JSON.parse(localStorage.getItem('moto_notes_state')||'null');
  if(v&&v.forced)forcedNoteState=Object.assign(forcedNoteState,v.forced);
  if(v&&v.cards)forcedCardState=Object.assign(forcedCardState,v.cards);
  if(v&&Array.isArray(v.custom))customNotes=v.custom.filter(function(n){if(!n)return false;var title=String(n.title||'').trim();var body=String(n.bodyText||'').replace(/\s/g,'');return !!body||(!!title&&title!=='Nova nota'&&title!=='Sem título');});
 }catch(e){customNotes=[];}
 /* Datas de edição simuladas: entre 2 e 5 dias antes da data local atual. */
 forcedNoteState.updatedAt=noteTime(forcedNoteState.id);
 forcedCardState.updatedAt=noteTime(forcedCardState.id);
 customNotes.forEach(function(n){n.updatedAt=noteTime(n.id||n.title);});
 saveNotesState();
}
function getNoteData(){var key=String(getNumber()||'random')+'|'+String(cfg.forced_movie||'Shrek')+'|'+String(cfg.digits||2);if(!noteData||noteDataKey!==key){noteData=buildList(getNumber());noteDataKey=key;if(forcedNoteState.forceKey!==key){forcedNoteState.bodyText=null;forcedNoteState.title='Filmes';forcedNoteState.forceKey=key;}}return noteData;}
function buildCardsList(n){
 var suits=[['Espadas','♠'],['Copas','♥'],['Ouros','♦'],['Paus','♣']];
 var ranks=['Ás','2','3','4','5','6','7','8','9','10','Valete','Dama','Rei'];
 var forced='Dama de Ouros ♦',base=[];
 suits.forEach(function(s){ranks.forEach(function(r){var item=r+' de '+s[0]+' '+s[1];if(item!==forced)base.push(item);});});
 var seed=String(n||'random-card-deck'),h=2166136261;
 for(var i=0;i<seed.length;i++){h^=seed.charCodeAt(i);h=Math.imul(h,16777619);}
 function rand(){h=(Math.imul(h,1664525)+1013904223)>>>0;return h/4294967296;}
 for(var j=base.length-1;j>0;j--){var k=Math.floor(rand()*(j+1)),tmp=base[j];base[j]=base[k];base[k]=tmp;}
 var pos=n?(((n-1)%52)+1):(1+Math.floor(rand()*52));
 base.splice(pos-1,0,forced);
 return {items:base,position:pos};
}
function getCardData(){var key=String(getNumber()||'random')+'|52|Dama de Ouros';if(!cardData||cardDataKey!==key){cardData=buildCardsList(getNumber());cardDataKey=key;if(forcedCardState.forceKey!==key){forcedCardState.bodyText=null;forcedCardState.title='Baralho';forcedCardState.forceKey=key;}}return cardData;}
function defaultForcedText(){return getNoteData().items.map(function(t,i){return (i+1)+'. '+t}).join('\n');}
function defaultCardsText(){return getCardData().items.map(function(t,i){return (i+1)+'. '+t}).join('\n');}
function defaultTextForNote(note){return note&&note.id==='force-cards'?defaultCardsText():defaultForcedText();}
function notePreviewText(note){
 var text=String(note.bodyText==null?defaultTextForNote(note):note.bodyText).replace(/\r/g,'').trim();
 if(!text)return 'Sem conteúdo';
 var lines=text.split('\n').map(function(line){return line.trim();}).filter(Boolean);
 var preview=lines.slice(0,2).join('   ·   ');
 return preview.length>116?preview.slice(0,113)+'…':preview;
}
function styledNoteText(text){return esc(text).replace(/[♠♥♦♣]/g,function(suit){var red=(suit==='♥'||suit==='♦');return '<span class="playing-suit '+(red?'red':'black')+'">'+suit+'</span>';});}
function renderNoteCard(note,now){
 var preview=notePreviewText(note);
 return '<article class="note-card" data-action="open-note" data-note-id="'+esc(note.id)+'">'+
  '<div class="note-card-main"><div class="note-card-title">'+esc(note.title||'Sem título')+'</div>'+ 
  '<div class="note-card-preview">'+styledNoteText(preview)+'</div>'+ 
  '<div class="note-card-meta"><time class="note-card-date">'+esc(note.updatedAt||now)+'</time>'+
  (note.pinned?'<span class="note-card-pin">Fixada</span>':'')+'</div></div></article>';
}
function renderNotes(){
 getNoteData();getCardData();
 var now=noteTime();
 var all=[forcedNoteState,forcedCardState].concat(customNotes.slice()).sort(function(a,b){return (b.pinned?1:0)-(a.pinned?1:0)});
 var cards=all.map(function(note){return renderNoteCard(note,now)}).join('');
 $overlay.innerHTML='<section class="notes-app" aria-label="Notas">'+
  '<header class="notes-toolbar"><div class="notes-actions"><button type="button" class="notes-icon-btn" data-action="notes-back" aria-label="Voltar"><svg viewBox="0 0 24 24"><path d="M15 18l-6-6 6-6M9 12h11"/></svg></button></div><div class="notes-toolbar-title">Notas</div><div class="notes-actions"><button type="button" class="notes-icon-btn" data-action="note-menu" aria-label="Mais opções"><svg viewBox="0 0 24 24"><circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/></svg></button></div></header>'+
  '<div class="notes-scroll" id="notesListScroll"><h1 class="notes-heading">Todas as notas</h1><label class="notes-search"><svg viewBox="0 0 24 24"><circle cx="10.8" cy="10.8" r="6.8"/><path d="M16 16l4 4"/></svg><input id="noteSearch" type="search" placeholder="Pesquisar notas" autocomplete="off" aria-label="Pesquisar notas"></label><div class="notes-section-label">Notas</div><div id="noteCards">'+cards+'</div></div>'+
  '<button type="button" class="notes-fab" data-action="new-note" aria-label="Criar nota"><svg viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></svg></button></section>';
 var search=$('#noteSearch');
 search.addEventListener('input',function(){
  var q=search.value.trim().toLowerCase();
  var filtered=all.filter(function(n){return ((n.title||'')+' '+notePreviewText(n)).toLowerCase().indexOf(q)>=0;});
  $('#noteCards').innerHTML=filtered.length?filtered.map(function(n){return renderNoteCard(n,now)}).join(''):'<div class="notes-empty">Nenhuma nota encontrada</div>';
 });
}
function escapeEditorLines(text){return String(text||'').split('\n').map(function(line){return '<div>'+styledNoteText(line||'')+'</div>'}).join('')||'<div><br></div>';}
function saveActiveNote(){
 if(!activeNote)return;
 var title=$('#editorTitle'),body=$('#editorBody');
 var titleText=title?(title.innerText||'').trim():String(activeNote.title||'').trim();
 var bodyText=body?(body.innerText||''):String(activeNote.bodyText||'');
 if(activeNote._new){
  if(!titleText||titleText==='Nova nota')titleText='';
  if(!titleText&&!bodyText.trim())return;
  delete activeNote._new;
  customNotes=customNotes.filter(function(n){return n.id!==activeNote.id;});
  customNotes.unshift(activeNote);
 }
 activeNote.title=titleText||'Sem título';
 activeNote.bodyText=bodyText;
 activeNote.updatedAt=noteTime(activeNote.id);
 saveNotesState();
 var info=$('#editorInfo');if(info)info.textContent='Salvo';
}
function renderEditor(newNote,noteId){
 if(newNote){activeNote={id:'note-'+Date.now(),title:'Nova nota',bodyText:'',pinned:false,updatedAt:'',_new:true};activeNote.updatedAt=noteTime(activeNote.id);}
 else{activeNote=noteId==='force'?forcedNoteState:(noteId==='force-cards'?forcedCardState:(noteId?customNotes.filter(function(n){return n.id===noteId})[0]:forcedNoteState))||forcedNoteState;}
 if(activeNote===forcedNoteState&&activeNote.bodyText===null)activeNote.bodyText=defaultForcedText();
 if(activeNote===forcedCardState&&activeNote.bodyText===null)activeNote.bodyText=defaultCardsText();
 S.noteEditor=true;
 var title=activeNote.title||'Sem título',body=activeNote.bodyText||'';
 var lines=escapeEditorLines(body);
 $overlay.innerHTML='<section class="note-editor" aria-label="Editar nota">'+
  '<header class="editor-toolbar"><div class="left"><button type="button" class="notes-icon-btn" data-action="back-notes" aria-label="Voltar às notas"><svg viewBox="0 0 24 24"><path d="M15 5l-7 7 7 7"/></svg></button></div><div class="right"><button type="button" class="notes-icon-btn" data-action="pin-note" aria-label="Fixar nota"><svg viewBox="0 0 24 24"><path d="M8 4h8l-1 6 3 3v2H6v-2l3-3zM12 15v6"/></svg></button><button type="button" class="notes-icon-btn" data-action="share" aria-label="Compartilhar"><svg viewBox="0 0 24 24"><path d="M12 15V3m-4 4 4-4 4 4M5 13v6a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-6"/></svg></button><button type="button" class="notes-icon-btn" data-action="note-menu" aria-label="Mais opções"><svg viewBox="0 0 24 24"><circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/></svg></button><button type="button" class="editor-save" data-action="save-note" style="display:inline-flex;visibility:visible;opacity:1">Concluído</button></div></header>'+
  '<div class="editor-content" id="editorContent"><div class="editor-title" id="editorTitle" contenteditable="true" role="textbox" aria-label="Título da nota" spellcheck="false">'+esc(title)+'</div><div class="editor-meta"><span>Última edição</span><span class="editor-meta-sep">·</span><time>'+esc(activeNote.updatedAt||noteTime(activeNote.id))+'</time></div><div class="editor-lines" id="editorBody" contenteditable="true" role="textbox" aria-label="Conteúdo da nota" spellcheck="false">'+lines+'</div></div>'+
  '<div class="editor-bottom"><button type="button" class="editor-tool" data-action="insert-list" aria-label="Inserir lista"><svg viewBox="0 0 24 24"><path d="M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01"/></svg></button><button type="button" class="editor-tool" data-action="insert-checklist" aria-label="Inserir checklist"><svg viewBox="0 0 24 24"><path d="M9 6h11M9 18h11M3 6l2 2 3-4M3 16l2 2 3-4"/></svg></button><button type="button" class="editor-tool" data-action="add-image" aria-label="Adicionar imagem"><svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="8.5" cy="9" r="1.5"/><path d="M4 17l5-5 4 4 3-3 4 4"/></svg></button><span class="editor-info" id="editorInfo">Salvo automaticamente</span></div>'+
  '<input type="file" class="note-image-picker" id="noteImagePicker" accept="image/*"></section>';
 var titleEl=$('#editorTitle'),bodyEl=$('#editorBody');
 titleEl.addEventListener('input',saveActiveNote);bodyEl.addEventListener('input',saveActiveNote);
 var picker=$('#noteImagePicker');picker.addEventListener('change',function(){var f=picker.files&&picker.files[0];picker.value='';if(!f)return;var reader=new FileReader();reader.onload=function(){var img=document.createElement('img');img.src=reader.result;img.alt='Imagem anexada';img.style.cssText='display:block;max-width:100%;max-height:260px;border-radius:12px;margin:12px 0';bodyEl.appendChild(img);saveActiveNote();showToast('Imagem adicionada à nota')};reader.readAsDataURL(f)});
 saveNotesState();
}
function insertEditorText(text){var body=$('#editorBody');if(!body)return;var row=document.createElement('div');row.textContent=String(text).replace(/^\n/,'');body.appendChild(row);body.focus();row.scrollIntoView({block:'nearest'});saveActiveNote();}
function fallbackCopy(text){var t=document.createElement('textarea');t.value=text;t.style.position='fixed';t.style.opacity='0';document.body.appendChild(t);t.select();var ok=false;try{ok=document.execCommand('copy')}catch(e){}t.remove();showToast(ok?'Nota copiada':'Não foi possível copiar')}
function showNotesMenu(){
 var old=$('.notes-menu-layer',$overlay);if(old){old.remove();return;}
 var layer=document.createElement('div');layer.className='notes-menu-layer';
 layer.innerHTML='<div class="notes-menu" role="menu"><button type="button" data-action="pin-note">'+(activeNote&&activeNote.pinned?'Desafixar nota':'Fixar nota')+'</button><button type="button" data-action="copy-note">Copiar conteúdo</button><button type="button" class="danger" data-action="delete-note">Excluir nota</button><button type="button" data-action="close-note-menu">Cancelar</button></div>';
 $overlay.appendChild(layer);
}

function stopwatchElapsed(){return stopwatch.elapsed+(stopwatch.running?(performance.now()-stopwatch.startedAt):0)}
function formatStopwatch(ms){var cs=Math.floor(ms/10)%100,total=Math.floor(ms/1000),sec=total%60,min=Math.floor(total/60)%60,hour=Math.floor(total/3600);return (hour?String(hour).padStart(2,'0')+':':'')+String(min).padStart(2,'0')+':'+String(sec).padStart(2,'0')+'.'+String(cs).padStart(2,'0')}
function drawStopwatch(){var read=$('#swReadout');if(read)read.textContent=formatStopwatch(stopwatchElapsed());var toggle=$('#swToggle');if(toggle)toggle.textContent=stopwatch.running?'Parar':(stopwatch.elapsed?'Continuar':'Iniciar');var lap=$('#swLap');if(lap)lap.disabled=!stopwatch.running;var reset=$('#swReset');if(reset)reset.disabled=stopwatch.running||(!stopwatch.elapsed&&!stopwatch.laps.length);var count=$('#swRecordCount');if(count)count.textContent=stopwatch.laps.length+' registro'+(stopwatch.laps.length===1?'':'s')+' · '+stopwatch.pauses+' parada'+(stopwatch.pauses===1?'':'s')}
function renderClockTabs(){return '<div class="stopwatch-tabs"><button type="button" data-action="clock-tab" data-tab="alarm" class="'+(stopwatch.tab==='alarm'?'selected':'')+'">ALARME</button><button type="button" data-action="clock-tab" data-tab="clock" class="'+(stopwatch.tab==='clock'?'selected':'')+'">RELÓGIO</button><button type="button" data-action="clock-tab" data-tab="stopwatch" class="'+(stopwatch.tab==='stopwatch'?'selected':'')+'">CRONÔMETRO</button></div>'}
function renderClockPanel(){var now=new Date();return '<div class="clock-panel"><div class="clock-time" id="clockPanelTime">'+now.toLocaleTimeString('pt-BR',{hour:'2-digit',minute:'2-digit',second:'2-digit'})+'</div><div class="clock-date" id="clockPanelDate">'+now.toLocaleDateString('pt-BR',{weekday:'long',day:'numeric',month:'long'})+'</div></div>'}
function renderAlarmPanel(){var alarms=stopwatch.alarms.map(function(a,i){return '<label class="alarm-row"><span><b>'+esc(a.time)+'</b><small>Alarme · '+(a.enabled?'Ativado':'Desativado')+'</small></span><input type="checkbox" data-action="alarm-toggle" data-index="'+i+'" '+(a.enabled?'checked':'')+'></label>'}).join('');return '<div class="alarm-panel"><div class="alarm-form"><input type="time" id="alarmTime" value="07:00" aria-label="Horário do alarme"><button type="button" class="alarm-add" data-action="alarm-add">Adicionar</button></div>'+(alarms||'<div class="sw-empty">Nenhum alarme configurado</div>')+'</div>'}
function renderStopwatch(){
 var content='';
 if(stopwatch.tab==='clock')content=renderClockPanel();
 else if(stopwatch.tab==='alarm')content=renderAlarmPanel();
 else{
  var records=stopwatch.laps.slice().reverse().map(function(l){return '<div class="sw-lap"><span class="sw-lap-type">'+esc(l.label)+'</span><b>'+formatStopwatch(l.total)+'</b><span>'+formatStopwatch(l.split)+'</span></div>'}).join('');
  content='<div class="stopwatch-main"><div class="stopwatch-face"><div><div class="stopwatch-readout" id="swReadout">'+formatStopwatch(stopwatchElapsed())+'</div><div class="stopwatch-subreadout">MIN&nbsp; : &nbsp;SEG&nbsp; : &nbsp;CENTÉSIMOS</div></div></div><div class="sw-record-count" id="swRecordCount">'+stopwatch.laps.length+' registros · '+stopwatch.pauses+' paradas</div><div class="stopwatch-laps" id="swLaps">'+(records||'<div class="sw-empty">As voltas e paradas aparecerão aqui</div>')+'</div><div class="stopwatch-controls"><button type="button" class="sw-button" id="swLap" data-action="sw-lap" '+(stopwatch.running?'':'disabled')+'>Volta</button><button type="button" class="sw-button primary" id="swToggle" data-action="sw-toggle">'+(stopwatch.running?'Parar':(stopwatch.elapsed?'Continuar':'Iniciar'))+'</button><button type="button" class="sw-button" id="swReset" data-action="sw-reset" '+((stopwatch.running||(!stopwatch.elapsed&&!stopwatch.laps.length))?'disabled':'')+'>Zerar</button></div></div>';
 }
 $overlay.innerHTML='<section class="stopwatch-app" aria-label="Relógio"><header class="stopwatch-toolbar"><button type="button" class="notes-icon-btn" data-action="close" aria-label="Voltar"><svg viewBox="0 0 24 24"><path d="M15 5l-7 7 7 7"/></svg></button><div class="stopwatch-toolbar-title">Relógio</div></header>'+renderClockTabs()+content+'</section>';
 if(stopwatch.running&&!stopwatch.interval)stopwatch.interval=setInterval(drawStopwatch,30);
}
function captureStopwatchForce(ms){var totalSeconds=Math.floor(ms/1000);var raw=String(totalSeconds).padStart(cfg.digits,'0').slice(0,cfg.digits);var value=parseInt(raw,10)||1;var max=Math.pow(10,cfg.digits)-1;S.seq=[];S.timerForce=Math.max(1,Math.min(max,value));saveSequence();}
function toggleStopwatch(){
 if(!stopwatch.running){S.timerForce=null;S.seq=[];saveSequence();stopwatch.startedAt=performance.now();stopwatch.running=true;if(!stopwatch.interval)stopwatch.interval=setInterval(drawStopwatch,30);}
 else{
  var total=stopwatchElapsed(),previous=stopwatch.laps.length?stopwatch.laps[stopwatch.laps.length-1].total:0;
  stopwatch.elapsed=total;stopwatch.running=false;stopwatch.pauses+=1;
  stopwatch.laps.push({label:'Parada '+stopwatch.pauses,total:total,split:total-previous});
  captureStopwatchForce(stopwatch.elapsed);
  if(stopwatch.interval){clearInterval(stopwatch.interval);stopwatch.interval=null;}
 }
 renderStopwatch();
}
function addStopwatchLap(){if(!stopwatch.running)return;var total=stopwatchElapsed(),prev=stopwatch.laps.length?stopwatch.laps[stopwatch.laps.length-1].total:0;var count=stopwatch.laps.filter(function(l){return l.label.indexOf('Volta')===0}).length+1;stopwatch.laps.push({label:'Volta '+count,total:total,split:total-prev});renderStopwatch();}
function resetStopwatch(){if(stopwatch.running)return;stopwatch.elapsed=0;stopwatch.startedAt=0;stopwatch.laps=[];stopwatch.pauses=0;if(stopwatch.interval){clearInterval(stopwatch.interval);stopwatch.interval=null}renderStopwatch();}
function changeClockTab(tab){if(['alarm','clock','stopwatch'].indexOf(tab)<0)return;stopwatch.tab=tab;renderStopwatch();if(tab==='clock'){var update=function(){var t=$('#clockPanelTime'),d=$('#clockPanelDate');if(t&&d){var n=new Date();t.textContent=n.toLocaleTimeString('pt-BR',{hour:'2-digit',minute:'2-digit',second:'2-digit'});d.textContent=n.toLocaleDateString('pt-BR',{weekday:'long',day:'numeric',month:'long'})}};update();if(stopwatch.clockInterval)clearInterval(stopwatch.clockInterval);stopwatch.clockInterval=setInterval(update,1000)}else if(stopwatch.clockInterval){clearInterval(stopwatch.clockInterval);stopwatch.clockInterval=null}}

$overlay.addEventListener('click',function(e){
 var menuLayer=e.target.closest('.notes-menu-layer');
 if(menuLayer&&e.target===menuLayer){menuLayer.remove();return;}
 var b=e.target.closest('[data-action]');if(!b)return;
 var a=b.dataset.action;
 if(a==='close')closeApp();
 else if(a==='photos-pick'){photosPicker.click()}
 else if(a==='photos-tab'){photosTab=b.dataset.tab;photosAlbumFilter=null;photosSearchMatches=null;renderPhotos()}
 else if(a==='photos-album'){photosAlbumFilter=b.dataset.album;photosTab='photos';photosSearchMatches=null;renderPhotos()}
 else if(a==='photos-shortcut'){var shortcut=b.dataset.shortcut;if(shortcut==='Pins'){photosAlbumFilter='Pins';photosTab='photos';renderPhotos()}else if(shortcut==='Capturas de tela'){photosAlbumFilter='Screenshots';photosTab='photos';renderPhotos()}else showToast(shortcut+' vazio nesta demonstração')}
 else if(a==='photos-notifications'){showToast('Nenhuma notificação')}
 else if(a==='photos-profile'){showToast('Conta local')}
 else if(a==='photo-view'){showPhoto(parseInt(b.dataset.photoIndex,10))}
 else if(a==='photo-close'){var viewer=$('#photosViewer');if(viewer)viewer.hidden=true;photosViewerIndex=-1;}
 else if(a==='notes-back')closeApp();
 else if(a==='sw-toggle')toggleStopwatch();
 else if(a==='sw-lap')addStopwatchLap();
 else if(a==='sw-reset')resetStopwatch();
 else if(a==='clock-tab')changeClockTab(b.dataset.tab);
 else if(a==='alarm-add'){var input=$('#alarmTime');if(input&&input.value){stopwatch.alarms.push({time:input.value,enabled:true});renderStopwatch()}else showToast('Escolha um horário')}
 else if(a==='alarm-toggle'){var idx=parseInt(b.dataset.index,10);if(stopwatch.alarms[idx])stopwatch.alarms[idx].enabled=!!b.checked;renderStopwatch();}
 else if(a==='open-note')renderEditor(false,b.dataset.noteId||'force');
 else if(a==='back-notes'){saveActiveNote();if(activeNote&&activeNote._new)activeNote=null;renderNotes();S.noteEditor=false;}
 else if(a==='new-note')renderEditor(true);
 else if(a==='save-note'){saveActiveNote();if(activeNote&&activeNote._new)activeNote=null;renderNotes();S.noteEditor=false;}
 else if(a==='pin-note'){if(!activeNote)activeNote=forcedNoteState;activeNote.pinned=!activeNote.pinned;saveNotesState();var layer=$('.notes-menu-layer',$overlay);if(layer)layer.remove();if(S.noteEditor)showToast(activeNote.pinned?'Nota fixada':'Nota desafixada');else renderNotes();}
 else if(a==='share'||a==='copy-note'){saveActiveNote();var sourceNote=activeNote||forcedNoteState;var txt=(sourceNote.title||'')+'\n'+(sourceNote.bodyText==null?defaultTextForNote(sourceNote):sourceNote.bodyText);if(navigator.clipboard&&navigator.clipboard.writeText)navigator.clipboard.writeText(txt).then(function(){showToast('Nota copiada')}).catch(function(){fallbackCopy(txt)});else fallbackCopy(txt);var layer=$('.notes-menu-layer',$overlay);if(layer)layer.remove();}
 else if(a==='note-menu')showNotesMenu();
 else if(a==='close-note-menu'){var layer=$('.notes-menu-layer',$overlay);if(layer)layer.remove();}
 else if(a==='delete-note'){if(!activeNote)activeNote=forcedNoteState;if(activeNote===forcedNoteState){forcedNoteState.bodyText=defaultForcedText();forcedNoteState.title='Filmes';forcedNoteState.pinned=false;}else if(activeNote===forcedCardState){forcedCardState.bodyText=defaultCardsText();forcedCardState.title='Baralho';forcedCardState.pinned=false;}else customNotes=customNotes.filter(function(n){return n.id!==activeNote.id});saveNotesState();activeNote=null;var layer=$('.notes-menu-layer',$overlay);if(layer)layer.remove();renderNotes();S.noteEditor=false;showToast('Nota excluída');}
 else if(a==='insert-list')insertEditorText('\n• ');
 else if(a==='insert-checklist')insertEditorText('\n☐ ');
 else if(a==='add-image'){var picker=$('#noteImagePicker');if(picker)picker.click();}
});

function applyWallpaper(data){$wallpaper.style.backgroundImage='linear-gradient(rgba(8,7,6,.22),rgba(8,7,6,.30)),url("'+data+'")';$wallpaper.style.backgroundSize='cover';$wallpaper.style.backgroundPosition='center';$wallpaper.style.backgroundRepeat='no-repeat'}
function restoreWallpaper(){ $wallpaper.style.backgroundImage='';$wallpaper.style.backgroundSize='';$wallpaper.style.backgroundPosition='';$wallpaper.style.backgroundRepeat='';try{localStorage.removeItem('moto_wallpaper')}catch(e){} }
function loadWallpaper(){try{var saved=localStorage.getItem('moto_wallpaper');if(saved)applyWallpaper(saved)}catch(e){}}
wallpaperPicker.addEventListener('change',function(){
 var file=wallpaperPicker.files&&wallpaperPicker.files[0];wallpaperPicker.value='';if(!file||!file.type||file.type.indexOf('image/')!==0)return;
 var url=URL.createObjectURL(file),img=new Image();
 img.onload=function(){try{var max=1800,scale=Math.min(1,max/Math.max(img.width,img.height)),canvas=document.createElement('canvas');canvas.width=Math.max(1,Math.round(img.width*scale));canvas.height=Math.max(1,Math.round(img.height*scale));canvas.getContext('2d').drawImage(img,0,0,canvas.width,canvas.height);var data=canvas.toDataURL('image/jpeg',.84);applyWallpaper(data);try{localStorage.setItem('moto_wallpaper',data)}catch(e){showToast('Imagem aplicada, mas não foi possível salvá-la')}}finally{URL.revokeObjectURL(url)}};
 img.onerror=function(){URL.revokeObjectURL(url);showToast('Não foi possível abrir esta imagem')};img.src=url;
});

function back(){if(!S.open)return;if(S.open==='notes'&&S.noteEditor){saveActiveNote();if(activeNote&&activeNote._new)activeNote=null;renderNotes();S.noteEditor=false;return}closeApp()}
window.addEventListener('keydown',function(e){var pv=$('#photosViewer');if(pv&&!pv.hidden&&S.open==='photos'){if(e.key==='ArrowLeft'){movePhoto(-1);return}else if(e.key==='ArrowRight'){movePhoto(1);return}}if(e.key==='Escape'||(e.key==='Backspace'&&e.target.tagName!=='INPUT'&&!e.target.isContentEditable)){e.preventDefault();back()}else if(e.key==='ArrowLeft'&&!S.open&&S.page>0)setPage(S.page-1,true);else if(e.key==='ArrowRight'&&!S.open&&S.page<PAGES.length-1)setPage(S.page+1,true)});
/* Swipe de voltar dentro do app, sem barra de navegação inferior. */
var backGesture=null;$overlay.addEventListener('pointerdown',function(e){var r=$overlay.getBoundingClientRect();if(!S.open||e.clientX-r.left>32)return;backGesture={id:e.pointerId,x:e.clientX,y:e.clientY,dx:0}});
$overlay.addEventListener('pointermove',function(e){if(!backGesture||e.pointerId!==backGesture.id)return;backGesture.dx=e.clientX-backGesture.x;if(backGesture.dx>12)e.preventDefault()});
$overlay.addEventListener('pointerup',function(e){if(!backGesture||e.pointerId!==backGesture.id)return;var d=backGesture.dx;backGesture=null;if(d>90)back()});
window.addEventListener('resize',function(){if(!S.open)setPage(S.page,false)});
loadSequence();loadWallpaper();loadNotesState();
// A home não depende da API de configuração para desenhar os aplicativos.
renderHome();
loadCfg().then(function(){if(!S.open)renderHome()}).catch(function(){if(!S.open)renderHome()});
// Offline/PWA support requires HTTPS (or localhost). The worker precaches the app shell.
if ('serviceWorker' in navigator && (location.protocol === 'https:' ||
    location.hostname === 'localhost' || location.hostname === '127.0.0.1')) {
 navigator.serviceWorker.register('/sw.js', {scope: '/'}).catch(function(err){
  console.warn('Não foi possível ativar o modo offline:', err);
 });
}
})();
</script>
</body>
</html>'''

@app.route("/")
def index():
    return Response(INDEX_HTML, mimetype="text/html")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)

// LiteTube service worker: the app opens offline and updates itself.
// - Page and video list: network first, so a new version arrives on the next visit.
// - Thumbnails and icons: cache first, they never change.
// - Videos are Blob slices of your packs and never pass through here.
var CACHE = "litetube-v4";
var CORE = ["./", "./index.html", "./library.js", "./captions/list.js", "./manifest.webmanifest", "./icon-192.png", "./icon-512.png"];

self.addEventListener("install", function (e) {
  e.waitUntil(caches.open(CACHE).then(function (c) { return c.addAll(CORE); }).then(function () { return self.skipWaiting(); }));
});

self.addEventListener("activate", function (e) {
  e.waitUntil(caches.keys().then(function (keys) {
    return Promise.all(keys.filter(function (k) { return k !== CACHE; }).map(function (k) { return caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }).then(warmThumbs));
});

// Save every thumbnail listed in library.js, so the grid looks complete offline (about 2 MB).
function warmThumbs() {
  return caches.open(CACHE).then(function (c) {
    return c.match("./library.js").then(function (res) { return res ? res.text() : ""; }).then(function (text) {
      var urls = (text.match(/thumbs\/[^"]+\.jpg/g) || []).map(function (u) { return "./" + u; });
      return urls.reduce(function (chain, u) {
        return chain.then(function () {
          return c.match(u).then(function (hit) { return hit || c.add(u).catch(function () {}); });
        });
      }, Promise.resolve());
    });
  });
}

self.addEventListener("fetch", function (e) {
  var req = e.request, url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== location.origin || req.headers.has("range")) return;

  var fresh = req.mode === "navigate" || /\/(index\.html|library\.js|list\.js|manifest\.webmanifest)?$/.test(url.pathname);
  if (fresh) {
    e.respondWith(fetch(req).then(function (res) {
      if (res.ok) { var copy = res.clone(); caches.open(CACHE).then(function (c) { c.put(req.mode === "navigate" ? "./index.html" : req, copy); }); }
      return res;
    }).catch(function () {
      return caches.match(req.mode === "navigate" ? "./index.html" : req, { ignoreSearch: true });
    }));
    return;
  }
  e.respondWith(caches.match(req).then(function (hit) {
    return hit || fetch(req).then(function (res) {
      if (res.ok) { var copy = res.clone(); caches.open(CACHE).then(function (c) { c.put(req, copy); }); }
      return res;
    });
  }));
});

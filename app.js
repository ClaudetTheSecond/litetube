// LiteTube: a light video site for free-license Internet Archive videos.
// Routes (hash based, so it works on GitHub Pages with no server):
//   #/             home grid
//   #/?q=words     search results
//   #/watch/<id>   watch page
(function () {
  "use strict";

  var app = document.getElementById("app");
  var searchBox = document.getElementById("search");
  var videos = [];

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (key) {
      if (key === "text") node.textContent = attrs[key];
      else node.setAttribute(key, attrs[key]);
    });
    (children || []).forEach(function (child) { if (child) node.appendChild(child); });
    return node;
  }

  function duration(total) {
    var h = Math.floor(total / 3600);
    var m = Math.floor((total % 3600) / 60);
    var s = String(total % 60).padStart(2, "0");
    return h ? h + ":" + String(m).padStart(2, "0") + ":" + s : m + ":" + s;
  }

  function thumbUrl(v) {
    return "https://archive.org/services/img/" + encodeURIComponent(v.id);
  }

  function metaLine(v) {
    return [v.creator, v.year].filter(Boolean).join(" · ");
  }

  function licenseName(url) {
    if (/publicdomain/.test(url)) return "Public domain";
    var m = /licenses\/([a-z-]+)\/([\d.]+)/.exec(url);
    return m ? "CC " + m[1].toUpperCase() + " " + m[2] : "Free license";
  }

  function card(v) {
    return el("a", { class: "card", href: "#/watch/" + encodeURIComponent(v.id) }, [
      el("div", { class: "thumb" }, [
        el("img", { src: thumbUrl(v), alt: "", loading: "lazy", decoding: "async" }),
        v.seconds ? el("span", { class: "time", text: duration(v.seconds) }) : null
      ]),
      el("div", {}, [
        el("h3", { text: v.title }),
        el("p", { class: "meta", text: metaLine(v) })
      ])
    ]);
  }

  function matches(v, query) {
    var hay = [v.title, v.creator, v.year].concat(v.tags || []).join(" ").toLowerCase();
    return query.toLowerCase().split(/\s+/).filter(Boolean).every(function (word) {
      return hay.indexOf(word) !== -1;
    });
  }

  function showGrid(query) {
    var list = query ? videos.filter(function (v) { return matches(v, query); }) : videos;
    document.title = query ? query + " - LiteTube" : "LiteTube";
    app.replaceChildren(
      list.length
        ? el("div", { class: "grid" }, list.map(card))
        : el("p", { class: "empty", text: "No videos match “" + query + "”." })
    );
  }

  function showWatch(id) {
    var v = videos.find(function (x) { return x.id === id; });
    if (!v) {
      app.replaceChildren(el("p", { class: "empty", text: "This video is not on LiteTube." }));
      return;
    }
    document.title = v.title + " - LiteTube";

    var player = el("video", {
      class: "player", controls: "", autoplay: "", preload: "metadata",
      poster: thumbUrl(v), src: v.src, playsinline: ""
    });
    player.addEventListener("error", function () {
      player.replaceWith(el("p", { class: "empty", text: "The video did not load. Try again later." }));
    });

    var tags = (v.tags || []).map(function (t) {
      return el("a", { href: "#/?q=" + encodeURIComponent(t), text: t });
    });

    var others = videos.filter(function (x) { return x.id !== id; });

    app.replaceChildren(el("div", { class: "watch" }, [
      el("section", {}, [
        player,
        el("h1", { text: v.title }),
        el("p", { class: "meta", text: metaLine(v) }),
        el("div", { class: "about" }, [
          el("p", {}, [
            el("a", { href: v.license, rel: "noopener license", text: licenseName(v.license) }),
            document.createTextNode(" · "),
            el("a", { href: "https://archive.org/details/" + encodeURIComponent(v.id), rel: "noopener", text: "Source on archive.org" })
          ]),
          tags.length ? el("div", { class: "tags" }, tags) : null
        ])
      ]),
      el("aside", { class: "next" }, [el("h2", { text: "Up next" })].concat(others.map(card)))
    ]));
    window.scrollTo(0, 0);
  }

  function route() {
    var hash = location.hash.replace(/^#\/?/, "");
    var watch = /^watch\/(.+)$/.exec(hash);
    if (watch) {
      showWatch(decodeURIComponent(watch[1]));
      return;
    }
    var query = new URLSearchParams(hash.split("?")[1] || "").get("q") || "";
    searchBox.value = query;
    showGrid(query);
  }

  document.getElementById("search-form").addEventListener("submit", function (e) {
    e.preventDefault();
    var q = searchBox.value.trim();
    location.hash = q ? "#/?q=" + encodeURIComponent(q) : "#/";
  });

  fetch("videos.json")
    .then(function (r) {
      if (!r.ok) throw new Error(r.status);
      return r.json();
    })
    .then(function (data) {
      videos = data;
      window.addEventListener("hashchange", route);
      route();
    })
    .catch(function () {
      app.replaceChildren(el("p", {
        class: "empty",
        text: "Could not load videos.json. Open the site through GitHub Pages or a local server, not as a file."
      }));
    });
})();

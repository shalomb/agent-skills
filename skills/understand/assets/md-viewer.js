/* Renders the Markdown at this URL (fetched with ?raw=1). Output is sanitised.
   Mermaid fences become <pre class="mermaid"> blocks; mermaid.min.js is loaded only
   when a page has one, and draws them with securityLevel "strict". */
(function () {
  "use strict";

  var MERMAID_SRC = "/viewer/vendor/mermaid.min.js";

  function escapeHtml(text) {
    return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  var renderer = new marked.Renderer();
  var renderCode = renderer.code.bind(renderer);
  /* marked >= 13 passes a token; older releases pass (text, lang). */
  renderer.code = function (token, langArg) {
    var text = typeof token === "object" ? token.text : token;
    var lang = ((typeof token === "object" ? token.lang : langArg) || "").trim().split(/\s+/)[0];
    if (lang === "mermaid") return '<pre class="mermaid">' + escapeHtml(text) + "\n</pre>\n";
    return renderCode.apply(renderer, arguments);
  };

  function toHtml(markdown) {
    return marked.parse(markdown, { gfm: true, breaks: false, renderer: renderer });
  }

  globalThis.MdViewer = { toHtml: toHtml };
  if (typeof document === "undefined") return;

  function drawDiagrams(root) {
    var blocks = root.querySelectorAll("pre.mermaid");
    if (!blocks.length) return;
    var dark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    var script = document.createElement("script");
    script.src = MERMAID_SRC;
    script.onload = function () {
      mermaid.initialize({ startOnLoad: false, securityLevel: "strict", theme: dark ? "dark" : "default" });
      mermaid.run({ nodes: blocks }).catch(function (e) { console.error("mermaid:", e); });
    };
    document.head.appendChild(script);
  }

  function splitFrontMatter(text) {
    var m = /^---\r?\n([\s\S]*?)\r?\n---\r?\n?/.exec(text);
    if (!m) return { meta: [], body: text };
    var meta = [];
    m[1].split(/\r?\n/).forEach(function (line) {
      var kv = /^([A-Za-z0-9_-]+):\s*(.*)$/.exec(line);
      if (kv) meta.push([kv[1], kv[2]]);
    });
    return { meta: meta, body: text.slice(m[0].length) };
  }

  /* A leading "> To resume: ..." style note becomes a callout. */
  function markCallouts(root) {
    root.querySelectorAll("blockquote").forEach(function (q) {
      if (/^\s*(to resume|note|warning|important)\b/i.test(q.textContent)) q.classList.add("callout");
    });
  }

  function render(text) {
    var parts = splitFrontMatter(text);
    var h1 = /^#\s+(.+)$/m.exec(parts.body);
    if (h1) document.title = h1[1];
    var html = DOMPurify.sanitize(toHtml(parts.body));
    var body = document.getElementById("md-body");
    body.innerHTML = html;
    markCallouts(body);
    drawDiagrams(body);

    var meta = document.getElementById("md-meta");
    if (parts.meta.length) {
      parts.meta.forEach(function (pair) {
        var dt = document.createElement("dt");
        var dd = document.createElement("dd");
        dt.textContent = pair[0];
        dd.textContent = pair[1];
        meta.appendChild(dt);
        meta.appendChild(dd);
      });
      meta.hidden = false;
    }
  }

  var raw = location.pathname + "?raw=1";
  document.getElementById("md-path").textContent = decodeURIComponent(location.pathname.replace(/^\/(r|fs)\//, ""));
  document.getElementById("md-raw").href = raw;
  fetch(raw, { credentials: "same-origin" })
    .then(function (r) { if (!r.ok) throw new Error(r.status); return r.text(); })
    .then(render)
    .catch(function (e) {
      document.getElementById("md-body").textContent = "Could not load this file (" + e.message + ").";
    });
})();

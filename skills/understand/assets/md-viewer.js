/* Renders the Markdown at this URL (fetched with ?raw=1). Output is sanitised. */
(function () {
  "use strict";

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
    var html = DOMPurify.sanitize(marked.parse(parts.body, { gfm: true, breaks: false }));
    var body = document.getElementById("md-body");
    body.innerHTML = html;
    markCallouts(body);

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
  document.getElementById("md-path").textContent = decodeURIComponent(location.pathname.replace(/^\/r\//, ""));
  document.getElementById("md-raw").href = raw;
  fetch(raw, { credentials: "same-origin" })
    .then(function (r) { if (!r.ok) throw new Error(r.status); return r.text(); })
    .then(render)
    .catch(function (e) {
      document.getElementById("md-body").textContent = "Could not load this file (" + e.message + ").";
    });
})();

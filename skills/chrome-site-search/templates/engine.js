// engine.js: turns what you typed after a keyword into a Jira search URL.
//
// A classic script on purpose: Chrome loads neither ES modules nor fetch() from
// file:// pages. go.html loads it in the browser; `chrome-site-search explain`
// and the tests load it in node. It holds no data, only logic; the data is config.js.
(function (root) {
  "use strict";

  // A JQL string literal: backslash-escape the characters that would end it.
  const literal = s => `"${s.replace(/\\/g, "\\\\").replace(/"/g, '\\"')}"`;
  const unique = list => [...new Set(list)];

  // Whitespace separates alternatives; "double quotes" keep a phrase together.
  function tokenize(text) {
    const terms = [];
    for (const m of text.matchAll(/"([^"]*)"|(\S+)/g)) {
      const term = (m[1] ?? m[2].replace(/"/g, "")).trim();  // drop a stray unbalanced quote
      if (term) terms.push(term);
    }
    return unique(terms);
  }

  // The clauses one field contributes to the search group.
  function clauses(fields, name, terms) {
    const f = fields[name];
    if (f.op === "~") {
      // a multi-word term is an exact phrase, which JQL spells with escaped quotes
      return terms.map(t => `${f.jql} ~ ${literal(/\s/.test(t) ? `"${t}"` : t)}`);
    }
    const words = terms.flatMap(t => (f.spaces ? [t] : t.split(/\s+/)));
    // names may contain spaces: also try everything typed as one value
    const whole = f.spaces && terms.length > 1 ? [terms.join(" ")] : [];
    return [`${f.jql} in (${unique([...whole, ...words]).map(literal).join(", ")})`];
  }

  // Everything typed lives in the first parenthesised group; the fixed scope follows it.
  function jqlFor(config, part, text) {
    const terms = tokenize(text);
    if (!terms.length) return null;
    const group = part.fields.flatMap(name => clauses(config.fields, name, terms)).join(" OR ");
    return `(${group})${part.scope}`;
  }

  // -> {url, jql?} to open, {help} to show the grammar, or {error}.
  function resolve(config, kw, typed) {
    const q = (typed || "").trim();
    const cfg = config.keywords[kw];
    if (!cfg) return { error: `No configuration for keyword "${kw}". Run chrome-site-search render.` };
    if (!q || q.toLowerCase() === "help" || q === "?") {
      return { help: { kw, modes: Object.keys(cfg.modes), key_prefix: cfg.key_prefix } };
    }
    if (cfg.key_prefix) {
      const key = new RegExp(`^(?:${cfg.key_prefix}-)?(\\d+)$`, "i").exec(q);
      if (key) return { url: `${cfg.site}/browse/${cfg.key_prefix}-${key[1]}` };
    }
    const first = q.split(/\s+/)[0];
    const rest = q.slice(first.length).trim();
    const mode = cfg.modes[first.toLowerCase()];
    const jql = (mode && rest && jqlFor(config, mode, rest)) || jqlFor(config, cfg.default, q);
    if (!jql) return { error: "Nothing to search for." };
    return { jql, url: `${cfg.site}/issues?jql=${encodeURIComponent(jql)}` };
  }

  root.SiteSearch = { tokenize, jqlFor, resolve };
  if (typeof module !== "undefined") module.exports = root.SiteSearch;
})(typeof window !== "undefined" ? window : globalThis);

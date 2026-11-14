// Run: node --test skills/chrome-site-search/tests/
const test = require("node:test");
const assert = require("node:assert/strict");
const E = require("../templates/engine.js");

const FIELDS = {
  summary: { jql: "summary", op: "~" },
  text: { jql: "text", op: "~" },
  labels: { jql: "labels", op: "in", spaces: false },
  components: { jql: "component", op: "in", spaces: true },
};
const SCOPE = " AND project = PROJ AND issuetype = Epic ORDER BY created DESC";
const part = (...fields) => ({ fields, scope: SCOPE });
const CONFIG = {
  fields: FIELDS,
  keywords: {
    pj: {
      site: "https://jira.example.com",
      key_prefix: "PROJ",
      default: part("summary"),
      modes: {
        name: part("summary"),
        label: part("labels"),
        comp: part("components"),
        all: part("text", "labels", "components"),
      },
    },
  },
};
const jql = typed => E.resolve(CONFIG, "pj", typed).jql;

test("tokenize: spaces separate, quotes group, duplicates and stray quotes go", () => {
  assert.deepEqual(E.tokenize("foo bar"), ["foo", "bar"]);
  assert.deepEqual(E.tokenize('"foo bar" baz'), ["foo bar", "baz"]);
  assert.deepEqual(E.tokenize("  foo   foo  "), ["foo"]);
  assert.deepEqual(E.tokenize('say "hi'), ["say", "hi"]);
  assert.deepEqual(E.tokenize('""'), []);
});

test("the search group comes first, always parenthesised, scope after it", () => {
  assert.equal(jql("foo"), `(summary ~ "foo")${SCOPE}`);
});

test("several words fold into OR clauses", () => {
  assert.equal(jql("foo bar"), `(summary ~ "foo" OR summary ~ "bar")${SCOPE}`);
});

test("a quoted phrase is an exact phrase", () => {
  assert.equal(jql('"foo bar"'), `(summary ~ "\\"foo bar\\"")${SCOPE}`);
});

test("labels fold into one in-list and split phrases (labels cannot hold spaces)", () => {
  assert.equal(jql("label foo bar"), `(labels in ("foo", "bar"))${SCOPE}`);
  assert.equal(jql('label "foo bar"'), `(labels in ("foo", "bar"))${SCOPE}`);
});

test("components try the whole text and each word (names can hold spaces)", () => {
  assert.equal(jql("comp data quality"), `(component in ("data quality", "data", "quality"))${SCOPE}`);
  assert.equal(jql("comp data"), `(component in ("data"))${SCOPE}`);
});

test("all-fields mode gives each field its own shape inside one group", () => {
  assert.equal(
    jql("all foo bar"),
    `(text ~ "foo" OR text ~ "bar" OR labels in ("foo", "bar") OR component in ("foo bar", "foo", "bar"))${SCOPE}`,
  );
});

test("a mode word with nothing after it is just a search term", () => {
  assert.equal(jql("label"), `(summary ~ "label")${SCOPE}`);
  assert.equal(jql("data label"), `(summary ~ "data" OR summary ~ "label")${SCOPE}`);
});

test("typed quotes and backslashes cannot break out of the JQL string", () => {
  assert.equal(jql('a\\b'), `(summary ~ "a\\\\b")${SCOPE}`);
  assert.ok(!jql('foo" OR project = X').includes('" OR project'));
});

test("a number or PROJ-n opens the issue; other hyphenated words search", () => {
  assert.equal(E.resolve(CONFIG, "pj", "123").url, "https://jira.example.com/browse/PROJ-123");
  assert.equal(E.resolve(CONFIG, "pj", "proj-45").url, "https://jira.example.com/browse/PROJ-45");
  assert.equal(jql("covid-19"), `(summary ~ "covid-19")${SCOPE}`);
});

test("empty input, ? and help show the grammar; empty quotes are an error", () => {
  for (const typed of ["", "?", "help"]) assert.deepEqual(E.resolve(CONFIG, "pj", typed).help.modes, Object.keys(CONFIG.keywords.pj.modes));
  assert.equal(E.resolve(CONFIG, "pj", '""').error, "Nothing to search for.");
});

test("an unknown keyword is an error that says how to fix it", () => {
  assert.match(E.resolve(CONFIG, "nope", "x").error, /render/);
});

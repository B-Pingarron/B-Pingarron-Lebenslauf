const fs = require("fs");
const path = require("path");

const root = path.join(__dirname, "..");
const translationsDir = path.join(root, "translations");
const generatedDir = path.join(root, "src", "generated");
const outputDir = path.join(root, "dist");

fs.mkdirSync(path.join(outputDir, "mobile"), { recursive: true });

// --- translations ---------------------------------------------------------------------
const allTranslations = {};
for (const file of fs.readdirSync(translationsDir).filter((f) => f.endsWith(".json"))) {
  const t = JSON.parse(fs.readFileSync(path.join(translationsDir, file), "utf8"));
  // *_flow values are pipe-separated labels and render as a pipeline with arrows
  for (const [k, v] of Object.entries(t)) {
    if (k.endsWith("_flow") && typeof v === "string" && v.includes("|")) {
      t[k] = v
        .split("|")
        .map((node) => `<span class="fn">${node.trim()}</span>`)
        .join('<span class="fa">&#8250;</span>');
    }
  }
  allTranslations[path.basename(file, ".json")] = t;
}

// --- generated fragments (data → chart) ------------------------------------------------
// Read once, injected before translation substitution so their {{keys}} resolve per language.
const generated = {};
if (fs.existsSync(generatedDir)) {
  for (const file of fs.readdirSync(generatedDir).filter((f) => f.endsWith(".html"))) {
    generated[path.basename(file, ".html")] = fs.readFileSync(
      path.join(generatedDir, file),
      "utf8"
    );
  }
}

let computed = {};
const valuesFile = path.join(generatedDir, "values.json");
if (fs.existsSync(valuesFile)) {
  computed = JSON.parse(fs.readFileSync(valuesFile, "utf8"));
}

function substitute(html, replacements) {
  for (const [key, value] of Object.entries(replacements)) {
    // function replacement: a value containing "$&" or "$1" must never be interpreted
    html = html.replace(new RegExp(`\\{\\{${key}\\}\\}`, "g"), () => value);
  }
  return html;
}

function buildTemplate(templatePath, outPathFn) {
  let template = fs.readFileSync(templatePath, "utf8");

  // Inline the typefaces so the artifact is self-contained and the PDF is reproducible.
  const fontsFile = path.join(root, "src", "fonts.css");
  if (fs.existsSync(fontsFile)) {
    const fonts = fs.readFileSync(fontsFile, "utf8");
    template = template.replace(/<link[^>]*fonts\.googleapis[^>]*>/, () => `<style>\n${fonts}</style>`);
  }

  for (const [lang, translations] of Object.entries(allTranslations)) {
    // 1. inject generated chart fragments and computed values
    let html = substitute(template, { ...computed, ...generated });
    // 2. substitute per-language prose
    html = substitute(html, translations);

    // Whitespace inside <body> creates anonymous line boxes. In paged media the trailing one
    // lands on a second sheet even when the sheet itself fits, so it is stripped here.
    html = html.replace(/<body>\s*/, "<body>").replace(/\s*<\/body>/, "</body>");

    const leftover = html.match(/\{\{[a-z0-9_]+\}\}/gi);
    if (leftover) {
      throw new Error(
        `${path.basename(templatePath)} [${lang}]: unresolved placeholders ${[
          ...new Set(leftover),
        ].join(", ")}`
      );
    }

    fs.writeFileSync(outPathFn(lang, translations), html, "utf8");
  }
}

buildTemplate(path.join(root, "src", "template.html"), (lang) =>
  path.join(outputDir, `dashboard_${lang}.html`)
);

buildTemplate(path.join(root, "src", "template-mobile.html"), (lang) =>
  path.join(outputDir, "mobile", `dashboard_${lang}.html`)
);

// variants: src/variant-*.html -> dist/dashboard_<variant>_<lang>.html
const srcDir = path.join(root, "src");
for (const file of fs.readdirSync(srcDir).filter((n) => /^variant-.*\.html$/.test(n))) {
  const name = path.basename(file, ".html").replace(/^variant-/, "");
  buildTemplate(path.join(srcDir, file), (lang) =>
    path.join(outputDir, `dashboard_${name}_${lang}.html`)
  );
}

console.log(
  `Dashboard build complete — ${Object.keys(generated).length} generated fragment(s), ` +
    `${Object.keys(allTranslations).length} languages`
);

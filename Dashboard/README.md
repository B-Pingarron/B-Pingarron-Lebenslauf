# Dashboard — the one-page CV

`dashboard_de.html` · `dashboard_en.html` · `dashboard_es.html`

The dashboard is the one-page A4 CV: a single self-contained HTML file per language
(fonts embedded, no external asset beyond the GitHub profile link), printed to one A4
page by headless Chromium.

## Lineage

The closed design pass ended at **v33**. The earlier dashboard layout — donut, radars,
matrix — was the same document in an older design; it is retired and lives outside this
repository with the rest of the design lineage (v1 → v33, build scripts, probes, render
tools, the design contract).

## Print

A4 · margins **None** · scale **100 %** · headers/footers **off**. Background graphics may
be off: the print stylesheet carries `print-color-adjust: exact`.

The PDFs are rendered from these files and live in `../Resumes/`:

| language | html | pdf |
|---|---|---|
| de | `dashboard_de.html` | `../Resumes/b_pingarron_dashboard_DE.pdf` |
| en | `dashboard_en.html` | `../Resumes/b_pingarron_dashboard_EN.pdf` |
| es | `dashboard_es.html` | `../Resumes/b_pingarron_dashboard_ES.pdf` |

Regenerate a PDF with headless Chromium/Edge:

```
msedge --headless=new --disable-gpu --no-pdf-header-footer \
  --print-to-pdf=Resumes/b_pingarron_dashboard_DE.pdf \
  file:///.../Dashboard/dashboard_de.html
```

## Companion

`../Classic/` is the text-first one-page companion carrying the same facts.

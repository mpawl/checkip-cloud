"""Build the standalone preview: python3 design/layout-options/build_preview.py.

Uses only the standard library; no server, package install, or API calls required.
"""
import json
import base64
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
logo = (ROOT / 'app/static/favicon.svg').read_text().replace('<title>Cloud Check — checkip.cloud</title>', '')
github = (HERE / 'github.svg').read_text()
search = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/></svg>'
arrow = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M4 12h15m-6-6 6 6-6 6"/></svg>'
copy = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3"/></svg>'
providers = json.loads((HERE / 'providers.json').read_text())
for provider in providers.values():
    svg = (HERE / 'provider-logos' / provider['logo']).read_bytes()
    provider['image'] = 'data:image/svg+xml;base64,' + base64.b64encode(svg).decode('ascii')
fixtures = json.loads((HERE / 'fixtures.json').read_text())
layout = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>checkip.cloud · Layout concept</title><style>LAYOUT_CSS</style></head><body class="LAYOUT_CLASS">
<header><a class="brand" href="https://checkip.cloud" target="_blank" rel="noopener noreferrer">LOGO<span>checkip.cloud</span></a><a class="github" href="https://github.com/mpawl/checkip-cloud" target="_blank" rel="noopener noreferrer" aria-label="Run your own checkip.cloud — view the GitHub repository">GITHUB<span>Run your own ↗</span></a></header>
<main class="page"><section class="intro"><p class="eyebrow">INTRO_EYEBROW</p><h1>INTRO_TITLE</h1><p class="description">INTRO_DESCRIPTION</p></section>
<section class="lookup" aria-label="IP lookup"><form novalidate><label for="ip">IP address</label><div class="field-row"><div class="input-wrap">SEARCH<input id="ip" name="ip" type="text" placeholder="104.16.0.1" maxlength="45" autocomplete="off" autocapitalize="off" spellcheck="false" aria-describedby="examples feedback" required></div><button class="primary" type="submit">Lookup IP ARROW</button></div><div class="examples" id="examples"><span>Try</span><button type="button" class="example" data-example="104.16.0.1">104.16.0.1</button><button type="button" class="example" data-example="2606:4700::1">2606:4700::1</button><span class="support-note">IPv4 &amp; IPv6</span></div></form><div id="feedback" role="status"></div><div id="results"></div><p class="sr-only" id="announcement" role="status"></p></section>
<section class="coverage" aria-label="Supported providers"><h2 class="section-label">Across 10 providers &amp; services</h2><ul class="providers">PROVIDERS</ul><p class="coverage-note">Based on provider-published IP ranges.<br>Available fields vary by provider.</p></section>
<section class="api" aria-labelledby="api-heading"><div class="api-heading"><h2 id="api-heading">For your terminal, too.</h2><span>JSON API</span></div><p>The same lookup, ready for your scripts.</p><div class="endpoint"><span class="method">GET</span><code>/api/ip/&lt;ip&gt;</code></div><div class="code-line"><code id="curl-command">curl -sS https://checkip.cloud/api/ip/104.16.0.1</code><button class="copy" id="copy-command" data-copy-target="curl-command" type="button" aria-label="Copy curl command">COPY<span>Copy</span></button></div><details class="api-extra"><summary>Pretty-print with jq</summary><p>Requires jq to format the JSON response.</p><div class="code-line"><code id="jq-command">curl -sS https://checkip.cloud/api/ip/104.16.0.1 | jq</code><button class="copy" id="copy-jq-command" data-copy-target="jq-command" type="button" aria-label="Copy curl command with jq">COPY<span>Copy</span></button></div></details></section></main>
<footer><span>FOOTER_TEXT</span><a href="https://github.com/mpawl/checkip-cloud" target="_blank" rel="noopener noreferrer">Inspect it. Fork it. Run it. ↗</a></footer><script>LAYOUT_JS</script></body></html>'''
provider_links = ''.join(f'<li><a href="{escape(p["url"], quote=True)}" target="_blank" rel="noopener noreferrer">{escape(p["name"])}</a></li>' for p in sorted(providers.values(), key=lambda p: p['name'].casefold()))
for marker, value in [('LOGO',logo),('GITHUB',github),('SEARCH',search),('ARROW',arrow),('COPY',copy),('PROVIDERS',provider_links)]:
    layout = layout.replace(marker,value)

def js_string(value):
    return json.dumps(value).replace('<', '\\u003c')

bundle = '\n'.join([
    'const layoutTemplate = '+js_string(layout)+';',
    'const layoutCSS = '+js_string((HERE / 'layout.css').read_text())+';',
    'const layoutJS = '+js_string((HERE / 'layout.js').read_text())+';',
    'const fixtures = '+json.dumps(fixtures)+';',
    'const providers = '+js_string(providers)+';',
    (HERE / 'preview.js').read_text(),
])
preview = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>checkip.cloud · Layout studio</title><link rel="icon" type="image/svg+xml" href="FAVICON"><style>PREVIEW_CSS</style></head><body>
<header class="preview-header"><div class="topline"><h1>checkip.cloud / Layout studio</h1><span class="hint">Interactive concepts · Saved sample data · Works offline</span></div><div class="controls"><div class="segmented" role="group" aria-label="Layout direction"><button data-control="layout" data-value="air" aria-pressed="true">01 / Air</button><button data-control="layout" data-value="workbench" aria-pressed="false">02 / Workbench</button><button data-control="layout" data-value="split" aria-pressed="false">03 / Split</button></div><div class="control-right"><label>State <select id="state"><option value="home">Landing page</option><option value="match">IPv4 match</option><option value="ipv6">IPv6 match</option><option value="multiple">Multiple matches</option><option value="empty">No match</option><option value="error">Invalid IP</option><option value="custom" id="custom-option" hidden>Custom input</option></select></label><div class="segmented" role="group" aria-label="Preview width"><button data-control="viewport" data-value="desktop" aria-pressed="true">Desktop</button><button data-control="viewport" data-value="mobile" aria-pressed="false">Mobile</button></div><div class="segmented" role="group" aria-label="Color theme"><button data-control="theme" data-value="light" aria-pressed="true">Light</button><button data-control="theme" data-value="dark" aria-pressed="false">Dark</button></div></div></div></header>
<div class="view-description"><p><strong id="description-title"></strong> — <span id="description-text"></span></p><span class="viewport-note" id="viewport-note"></span></div><div class="frame-wrap"><iframe id="preview-frame" title="Layout preview"></iframe></div><p class="help">Try the lookup form, example IPs, JSON response, provider details, and Copy button. GitHub links open the real repository.<br>Only this preview changes. The application and <code>/api/ip/&lt;ip&gt;</code> endpoint are untouched.</p><script>PREVIEW_BUNDLE</script></body></html>'''
from urllib.parse import quote
preview = preview.replace('FAVICON','data:image/svg+xml,'+quote(logo)).replace('PREVIEW_CSS',(HERE/'preview.css').read_text()).replace('PREVIEW_BUNDLE',bundle)
(HERE/'preview.html').write_text(preview)
print(f'Built {HERE / "preview.html"} ({len(preview):,} characters; fully self-contained).')

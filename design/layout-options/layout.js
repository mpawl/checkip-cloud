const settings = PREVIEW_SETTINGS;
const fixtures = PREVIEW_FIXTURES;
const providers = PREVIEW_PROVIDERS;
if (settings.layout === 'air') {
  document.querySelector('.coverage').before(document.querySelector('.api'));
}
const form = document.querySelector('form');
const input = document.querySelector('#ip');
const feedback = document.querySelector('#feedback');
const results = document.querySelector('#results');
const escapeHtml = value => String(value).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const valueHtml = value => Array.isArray(value) ? value.map(v => `<span class="item">${escapeHtml(v)}</span>`).join('') : escapeHtml(value === '' ? '—' : value);
const row = ([key,value]) => `<div><dt>${escapeHtml(key)}</dt><dd>${valueHtml(value)}</dd></div>`;
const states = {home:'', match:'104.16.0.1', ipv6:'2606:4700::1', multiple:'2620:1ec:4::152', empty:'192.0.2.10', error:'not-an-ip'};
function isIP(value) {
  if (/^(\d{1,3}\.){3}\d{1,3}$/.test(value)) return value.split('.').every(n => Number(n) <= 255 && String(Number(n)) === n);
  if (!value.includes(':')) return false;
  try { const url = new URL(`http://[${value}]/`); return url.hostname.startsWith('['); } catch { return false; }
}
function render(value, notify = true) {
  input.value = value;
  input.removeAttribute('aria-invalid');
  results.innerHTML = ''; feedback.innerHTML = '';
  let state = 'home';
  if (value && fixtures[value]) {
    const matches = fixtures[value];
    state = value === states.multiple ? 'multiple' : value === states.ipv6 ? 'ipv6' : 'match';
    results.innerHTML = `<div class="results-heading"><h2>Results for <span class="mono">${escapeHtml(value)}</span></h2><span class="count">${matches.length} ${matches.length === 1 ? 'match' : 'matches'} found</span></div>` + matches.map(match => {
      const entries = Object.entries(match).filter(([key]) => key !== 'provider');
      const primary = entries.filter(([key]) => ['cidr','service','serviceAreaDisplayName','region'].includes(key));
      const extra = entries.filter(([key]) => !['cidr','service','serviceAreaDisplayName','region'].includes(key));
      const provider = providers[match.provider];
      const mark = provider ? `<span class="provider-mark" aria-hidden="true"><img src="${escapeHtml(provider.image)}" alt=""></span>` : '';
      const name = provider ? `<a href="${escapeHtml(provider.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(provider.name)}</a>` : escapeHtml(match.provider);
      return `<article class="result"><header>${mark}<div class="result-title"><h3>${name}</h3><p>Published IP range</p></div></header><dl>${primary.map(row).join('')}</dl>${extra.length ? `<details><summary>${extra.length} more provider fields</summary><dl>${extra.map(row).join('')}</dl></details>` : ''}</article>`;
    }).join('') + `<details class="json"><summary>View JSON response</summary><div class="json-toolbar"><button class="copy" type="button" data-copy-target="json-response" data-copy-label="Copy JSON" data-copy-kind="JSON"><span>Copy JSON</span></button></div><pre id="json-response">${escapeHtml(JSON.stringify({ip:value,matches},null,2))}</pre></details>`;
    document.querySelector('#announcement').textContent = `${matches.length} ${matches.length === 1 ? 'match' : 'matches'} found for ${value}.`;
  } else if (value === states.empty) {
    state = 'empty';
    feedback.innerHTML = `<div class="message"><strong>No matching cloud range</strong>${escapeHtml(value)} is not in the bundled provider data. Try another IP address.</div>`;
  } else if (value && !isIP(value)) {
    state = 'error'; input.setAttribute('aria-invalid', 'true');
    feedback.innerHTML = '<div class="message error"><strong>That doesn’t look like an IP address.</strong>Enter a valid IPv4 or IPv6 address, such as 104.16.0.1.</div>';
  } else if (value) {
    state = 'custom';
    feedback.innerHTML = '<div class="message"><strong>This preview uses saved examples.</strong>Try 104.16.0.1, 2606:4700::1, or 2620:1ec:4::152. Live lookups are available on <a href="https://checkip.cloud" target="_blank" rel="noopener noreferrer">checkip.cloud ↗</a>.</div>';
  }
  if (!results.innerHTML) document.querySelector('#announcement').textContent = '';
  const curlIP = isIP(value) ? value : '104.16.0.1';
  const command = `curl -sS https://checkip.cloud/api/ip/${curlIP}`;
  document.querySelector('#curl-command').textContent = command;
  document.querySelector('#jq-command').textContent = `${command} | jq`;
  if (notify) parent.postMessage({source:'checkip-layout-preview', type:'lookup', state, value}, '*');
}
form.addEventListener('submit', event => {
  event.preventDefault();
  if (!input.value.trim()) {
    results.innerHTML = '';
    feedback.innerHTML = '<div class="message error"><strong>Enter an IP address to continue.</strong>Use an IPv4 or IPv6 address, such as 104.16.0.1.</div>';
    input.setAttribute('aria-invalid', 'true');
    input.focus();
    return;
  }
  render(input.value.trim());
});
document.querySelectorAll('[data-example]').forEach(button => button.addEventListener('click', () => render(button.dataset.example)));
document.addEventListener('click', async event => {
  const button = event.target.closest('[data-copy-target]');
  if (!button) return;
  const text = document.getElementById(button.dataset.copyTarget).textContent;
  let copied = false;
  try { await navigator.clipboard.writeText(text); copied = true; } catch {
    const textarea = document.createElement('textarea'); textarea.value = text; textarea.style.position = 'fixed'; textarea.style.opacity = '0'; document.body.append(textarea); textarea.select(); copied = document.execCommand('copy'); textarea.remove(); button.focus();
  }
  const kind = button.dataset.copyKind || 'Command';
  document.querySelector('#announcement').textContent = copied ? `${kind} copied to clipboard.` : 'Select the text to copy it.';
  button.querySelector('span').textContent = copied ? 'Copied' : 'Select text';
  setTimeout(() => {button.querySelector('span').textContent = button.dataset.copyLabel || 'Copy';}, 1800);
});
render(settings.value === undefined ? states[settings.state] : settings.value, false);

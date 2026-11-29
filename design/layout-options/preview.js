const config = {layout:'air', state:'home', viewport:'desktop', theme:'light'};
const labels = {
  air: ['01 / Air', 'A spacious, centered lookup. Blue accents and a quiet API section. My pick for your site.'],
  workbench: ['02 / Workbench', 'Compact and practical. A left-aligned lookup with provider coverage alongside.'],
  split: ['03 / Split', 'An editorial introduction and API on the left; a focused lookup panel on the right.']
};
const content = {
  air: {eyebrow:'CLOUD IP LOOKUP', title:'Find the cloud service<br><span>behind an IP.</span>', description:'Look up an IP address to find matching cloud providers and services.'},
  workbench: {eyebrow:'THE OPEN SOURCE IP CHECKER', title:'IP lookup', description:'Find matching cloud providers and services.', footer:'A simple open source tool for curious people.'},
  split: {eyebrow:'A LITTLE CONTEXT FOR EVERY CONNECTION', title:'An IP address.<br><span>A clearer picture.</span>', description:'Find the cloud providers behind an address. A simple lookup for your browser, a JSON API for your scripts.'}
};
const frame = document.querySelector('#preview-frame');
try {
  const hash = new URLSearchParams(location.hash.slice(1));
  for (const key of Object.keys(config)) {
    const value = hash.get(key);
    const valid = {layout:Object.keys(labels),state:['home','match','ipv6','multiple','empty','error'],viewport:['desktop','mobile'],theme:['light','dark']};
    if (valid[key].includes(value)) config[key] = value;
  }
} catch {}
function updateHash() {
  try { history.replaceState(null,'','#'+new URLSearchParams(config).toString()); } catch {}
}
function refresh() {
  const copy = content[config.layout];
  const settings = JSON.stringify({...config, value:config.state === 'custom' ? frame.dataset.value : undefined});
  let html = layoutTemplate.replace('LAYOUT_CSS',layoutCSS).replace('LAYOUT_CLASS',config.layout+' '+config.theme)
    .replace('INTRO_EYEBROW',copy.eyebrow).replace('INTRO_TITLE',copy.title).replace('INTRO_DESCRIPTION',copy.description)
    .replace('FOOTER_TEXT',copy.footer || 'A simple open source tool for curious people.');
  const script = layoutJS.replace('PREVIEW_SETTINGS',settings.replace(/</g,'\\u003c')).replace('PREVIEW_FIXTURES',JSON.stringify(fixtures))
    .replace('PREVIEW_PROVIDERS', () => JSON.stringify(providers));
  html = html.replace('LAYOUT_JS', () => script);
  frame.srcdoc = html;
  frame.title = labels[config.layout][0] + ' layout preview';
  document.querySelector('.frame-wrap').classList.toggle('mobile',config.viewport === 'mobile');
  document.querySelector('#description-title').textContent = labels[config.layout][0];
  document.querySelector('#description-text').textContent = labels[config.layout][1];
  document.querySelector('#viewport-note').textContent = config.viewport === 'mobile' ? '390 px · Mobile' : 'Responsive · Desktop';
  document.querySelectorAll('[data-control]').forEach(button => button.setAttribute('aria-pressed',String(config[button.dataset.control] === button.dataset.value)));
  document.querySelector('#state').value = config.state;
  updateHash();
}
document.querySelectorAll('[data-control]').forEach(button => button.addEventListener('click',() => {config[button.dataset.control]=button.dataset.value;refresh();}));
document.querySelector('#state').addEventListener('change',event => {config.state=event.target.value;refresh();});
window.addEventListener('message',event => {
  if(event.source !== frame.contentWindow || event.data?.source !== 'checkip-layout-preview' || event.data.type !== 'lookup') return;
  config.state=event.data.state; frame.dataset.value=event.data.value;
  document.querySelector('#custom-option').hidden=config.state !== 'custom';
  document.querySelector('#state').value=config.state;updateHash();
});
refresh();

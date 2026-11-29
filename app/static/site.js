const ipInput = document.querySelector('#ip');
const curlCommand = document.querySelector('#curl-command');
const jqCommand = document.querySelector('#jq-command');
const announcement = document.querySelector('#announcement');
const themeToggle = document.querySelector('.theme-toggle');
const themeStorageKey = 'checkip.theme';

function applyTheme(dark) {
    document.documentElement.classList.toggle('dark', dark);
    themeToggle.setAttribute('aria-pressed', String(dark));
}

try {
    applyTheme(localStorage.getItem(themeStorageKey) === 'dark');
} catch {
    // The toggle still works when browser storage is unavailable.
}
themeToggle.hidden = false;
themeToggle.addEventListener('click', () => {
    const dark = themeToggle.getAttribute('aria-pressed') === 'false';
    applyTheme(dark);
    try {
        localStorage.setItem(themeStorageKey, dark ? 'dark' : 'light');
    } catch {
        // Keep the theme active for this page.
    }
});

function updateCommands(value) {
    const candidate = value.trim();
    const isSafeIPv4 = /^(\d{1,3}\.){3}\d{1,3}$/.test(candidate)
        && candidate.split('.').every((part) => Number(part) <= 255);
    let isSafeIPv6 = false;
    if (candidate.includes(':') && /^[0-9a-f:.]+$/i.test(candidate)) {
        isSafeIPv6 = URL.canParse(`http://[${candidate}]/`);
    }
    const ip = candidate.length <= 39 && (isSafeIPv4 || isSafeIPv6)
        ? candidate
        : '104.16.0.1';
    const command = `curl -sS https://checkip.cloud/api/ip/${ip}`;
    curlCommand.textContent = command;
    jqCommand.textContent = `${command} | jq`;
}

document.querySelectorAll('[data-example]').forEach((button) => {
    button.addEventListener('click', () => {
        ipInput.value = button.dataset.example;
        updateCommands(ipInput.value);
        ipInput.form.requestSubmit();
    });
});

ipInput.addEventListener('input', () => updateCommands(ipInput.value));

document.addEventListener('click', async (event) => {
    const button = event.target.closest('[data-copy-target]');
    if (!button) return;

    const target = document.getElementById(button.dataset.copyTarget);
    if (!target) return;

    const text = target.textContent;
    let copied = false;
    try {
        await navigator.clipboard.writeText(text);
        copied = true;
    } catch {
        const textarea = document.createElement('textarea');
        textarea.value = text;
        textarea.setAttribute('readonly', '');
        textarea.className = 'clipboard-fallback';
        document.body.append(textarea);
        textarea.select();
        copied = document.execCommand('copy');
        textarea.remove();
        button.focus();
    }

    const label = button.querySelector('span');
    const kind = button.dataset.copyKind || 'Command';
    announcement.textContent = copied ? `${kind} copied to clipboard.` : 'Select the text to copy it.';
    label.textContent = copied ? 'Copied' : 'Select text';
    window.setTimeout(() => {
        label.textContent = button.dataset.copyLabel || 'Copy';
    }, 1800);
});

updateCommands(ipInput.value);

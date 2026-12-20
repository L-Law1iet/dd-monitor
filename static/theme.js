// Light, dark or follow the system (the default), saved in localStorage.
// Loaded first in <head>, so the page is drawn in the right theme from the start.
const THEMES = ['light', 'dark', 'system'];
const THEME_ICONS = {light: 'sun', dark: 'moon', system: 'monitor'};
const darkQuery = matchMedia('(prefers-color-scheme: dark)');

function themePref() {
  try { const v = localStorage.getItem('theme'); if (THEMES.includes(v)) return v; } catch {}
  return 'system';
}
function applyTheme(pref = themePref()) {
  const dark = pref === 'dark' || (pref === 'system' && darkQuery.matches);
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  // The browser's bar and the phone's status bar follow the page
  document.querySelector('meta[name=theme-color]')?.setAttribute('content', dark ? '#09090b' : '#ffffff');
}
// Installable as an app; the worker caches nothing (see sw.js)
if ('serviceWorker' in navigator) addEventListener('load', () => navigator.serviceWorker.register('/sw.js').catch(() => {}));
applyTheme();
darkQuery.addEventListener('change', () => applyTheme());

// Wire a button that steps light -> dark -> system; needs icons.js and i18n.js
function themeButton(b) {
  const show = () => {
    const p = themePref(), label = t('themeIs', {m: t('theme_' + p)});
    b.replaceChildren(icon(THEME_ICONS[p], 20));
    b.title = label; b.setAttribute('aria-label', label);
  };
  b.onclick = () => setTheme(THEMES[(THEMES.indexOf(themePref()) + 1) % THEMES.length]);
  document.addEventListener('themechange', show);
  show();
}
// Save and apply a choice; every theme control listens for 'themechange'
function setTheme(p) {
  try { localStorage.setItem('theme', p); } catch {}
  applyTheme(p);
  document.dispatchEvent(new Event('themechange'));
}

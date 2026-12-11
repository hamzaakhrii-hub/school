// App shell: session, role-based navigation and hash router.
import { api, session } from './api.js';
import { $, $$, h, initials, mount, toast } from './ui.js';

const ICON = {
  dash: 'M3 13h8V3H3zm0 8h8v-6H3zm10 0h8V11h-8zm0-18v6h8V3z',
  pos: 'M4 4h16v12H4zM2 20h20M8 16v4m8-4v4',
  orders: 'M6 2h12l2 4v14H4V6zM4 6h16M9 11h6m-6 4h6',
  kitchen: 'M6 3v8a3 3 0 0 0 6 0V3M9 3v18M17 3c-2 2-2 6 0 8v10',
  tables: 'M3 8h18M6 8v12m12-12v12M4 4h16',
  res: 'M7 3v4m10-4v4M4 8h16v13H4zM8 13h3v3H8z',
  menu: 'M4 6h16M4 12h16M4 18h10',
  inv: 'M3 7l9-4 9 4v10l-9 4-9-4zm0 0l9 4 9-4M12 11v10',
  rev: 'M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z',
  chart: 'M4 20V10m6 10V4m6 16v-7m4 7H2',
  ai: 'M12 2l2 6 6 2-6 2-2 6-2-6-6-2 6-2zm7 13l1 3 3 1-3 1-1 3-1-3-3-1 3-1z',
  users: 'M16 11a4 4 0 1 0-8 0 4 4 0 0 0 8 0zM4 21a8 8 0 0 1 16 0',
  set: 'M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zm8-3l2-1-2-4-2 1-2-1V3h-4v2l-2 1-2-1-2 4 2 1v2l-2 1 2 4 2-1 2 1v2h4v-2l2-1 2 1 2-4-2-1z',
  home: 'M3 11l9-8 9 8v10h-6v-6H9v6H3z',
  user: 'M12 12a5 5 0 1 0 0-10 5 5 0 0 0 0 10zm-8 10a8 8 0 0 1 16 0',
  out: 'M15 4h4v16h-4M10 16l4-4-4-4m4 4H3',
  globe: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM3 12h18M12 3c2.5 2.5 3.8 5.5 3.8 9s-1.3 6.5-3.8 9c-2.5-2.5-3.8-5.5-3.8-9S9.5 5.5 12 3z',
};
const icon = (k) => h`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${ICON[k]}"/></svg>`;

const M = ['admin', 'manager'];
const ROUTES = {
  dashboard: { title: 'Dashboard', icon: 'dash', roles: M, view: 'dashboard', group: 'Overview' },
  pos: { title: 'New Order (POS)', icon: 'pos', roles: [...M, 'waiter'], view: 'pos', group: 'Operations' },
  orders: { title: 'Orders', icon: 'orders', roles: [...M, 'waiter'], view: 'orders', group: 'Operations' },
  kitchen: { title: 'Kitchen Display', icon: 'kitchen', roles: [...M, 'chef', 'waiter'], view: 'kitchen', group: 'Operations' },
  tables: { title: 'Tables', icon: 'tables', roles: [...M, 'waiter'], view: 'tables', group: 'Operations' },
  reservations: { title: 'Reservations', icon: 'res', roles: [...M, 'waiter'], view: 'reservations', group: 'Operations' },
  menu: { title: 'Menu', icon: 'menu', roles: [...M, 'chef'], view: 'menu', group: 'Management' },
  inventory: { title: 'Inventory', icon: 'inv', roles: [...M, 'chef'], view: 'inventory', group: 'Management' },
  reviews: { title: 'Reviews', icon: 'rev', roles: [...M, 'waiter'], view: 'reviews', group: 'Management' },
  analytics: { title: 'Analytics', icon: 'chart', roles: M, view: 'analytics', group: 'Intelligence' },
  ai: { title: 'AI Insights', icon: 'ai', roles: M, view: 'ai', group: 'Intelligence' },
  users: { title: 'Users & Roles', icon: 'users', roles: ['admin'], view: 'users', group: 'Administration' },
  settings: { title: 'Settings & Audit', icon: 'set', roles: ['admin'], view: 'settings', group: 'Administration' },
  order: { title: 'Order Food', icon: 'home', roles: ['customer'], view: 'shop', group: 'Lazeez' },
  'my-orders': { title: 'My Orders', icon: 'orders', roles: ['customer'], view: 'myorders', group: 'Lazeez' },
  'my-reservations': { title: 'Book a Table', icon: 'res', roles: ['customer'], view: 'reservations', group: 'Lazeez' },
  'my-reviews': { title: 'My Reviews', icon: 'rev', roles: ['customer'], view: 'reviews', group: 'Lazeez' },
  profile: { title: 'My Profile', icon: 'user', roles: ['admin', 'manager', 'waiter', 'chef', 'customer'], view: 'profile', group: 'Account' },
  home: { title: 'Public Website', icon: 'globe', roles: ['admin', 'manager', 'waiter', 'chef', 'customer'], view: 'landing', group: 'Account' },
};
const HOME = { admin: 'dashboard', manager: 'dashboard', waiter: 'pos', chef: 'kitchen', customer: 'order' };

const app = document.getElementById('app');
let cleanup = null;

function parseHash() {
  const [path, query] = location.hash.replace(/^#\/?/, '').split('?');
  return { name: path || '', params: new URLSearchParams(query || '') };
}

export function go(name) { location.hash = `#/${name}`; }

function shell(user, active) {
  const groups = {};
  Object.entries(ROUTES).forEach(([k, r]) => {
    if (!r.roles.includes(user.role)) return;
    (groups[r.group] ||= []).push([k, r]);
  });
  mount(app, h`<div class="shell">
    <aside class="sidebar" aria-label="Main navigation">
      <a class="brand" href="#/${HOME[user.role]}"><img src="/img/logo.svg" alt=""><span><b>Lazeez</b><small>Restaurant Manager</small></span></a>
      <nav class="nav">${Object.entries(groups).map(([g, items]) => h`<div class="group">${g}</div>${items.map(([k, r]) =>
        h`<a href="#/${k}" class="${k === active ? 'active' : ''}">${icon(r.icon)}<span>${r.title}</span></a>`)}`)}</nav>
      <div class="side-user"><div class="avatar">${initials(user.name)}</div>
        <div class="who"><b>${user.name}</b><span>${user.role}</span></div>
        </div>
      <button class="logout-btn" data-logout>${icon('out')}<span>Sign out</span></button>
    </aside>
    <div class="main">
      <div class="topbar"><button id="navtoggle" aria-label="Open menu">☰</button><b>Lazeez</b>
        <button class="top-logout" data-logout aria-label="Sign out">${icon('out')}<span>Sign out</span></button></div>
      <main class="page" id="page"></main>
    </div>
  </div>`);
  $$('[data-logout]').forEach((b) => b.addEventListener('click', logout));
  $('#navtoggle').addEventListener('click', () => $('.shell').classList.toggle('nav-open'));
  $('.sidebar').addEventListener('click', (e) => { if (e.target.closest('a')) $('.shell').classList.remove('nav-open'); });
}

export function logout() {
  session.clear();
  toast('Signed out');
  go('home');
}

function hideLoader() {
  const el = document.getElementById('lz-loader');
  if (!el || el.classList.contains('done')) return;
  el.classList.add('done');
  setTimeout(() => el.remove(), 600);
}

async function route() {
  try { await routeInner(); } finally { hideLoader(); }
}

async function routeInner() {
  if (cleanup) { try { cleanup(); } catch { /* ignore */ } cleanup = null; }
  const { name, params } = parseHash();
  const user = session.user;
  if (name === 'home' || (!user && !['login', 'register'].includes(name))) {
    if (!user && name !== 'home') history.replaceState(null, '', '#/home');
    const mod = await import('./views/landing.js');
    try { cleanup = (await mod.default(app)) || null; }
    catch (err) { mount(app, h`<div class="boot">Could not load the website: ${err.message}</div>`); }
    window.scrollTo(0, 0);
    return;
  }
  if (!user) {
    const mod = await import('./views/auth.js');
    mod[name](app);
    return;
  }
  if (name === 'login' || name === 'register' || !ROUTES[name] || !ROUTES[name].roles.includes(user.role)) {
    go(HOME[user.role]);
    return;
  }
  const r = ROUTES[name];
  if (!$('.shell') || app.dataset.user !== String(user.id) + user.role) {
    shell(user, name);
    app.dataset.user = String(user.id) + user.role;
  } else {
    document.querySelectorAll('.nav a').forEach((a) => a.classList.toggle('active', a.getAttribute('href') === `#/${name}`));
  }
  document.title = `${r.title} · Lazeez`;
  // A fresh container per navigation: a slower, older page that finishes loading late
  // writes into its own detached element instead of overwriting the current page.
  const page = document.createElement('main');
  page.className = 'page';
  page.id = 'page';
  $('#page').replaceWith(page);
  mount(page, h`<div class="page-loader" role="status"><span class="ring"></span><span>Loading…</span></div>`);
  try {
    const mod = await import(`./views/${r.view}.js`);
    cleanup = (await mod.default(page, { user, params, route: name })) || null;
  } catch (err) {
    console.error(err);
    mount(page, h`<div class="card card-pad"><h2>Could not load this page</h2><p class="muted">${err.message}</p></div>`);
  }
  window.scrollTo(0, 0);
}

// Replace any photo that fails to load with a tasteful placeholder.
document.addEventListener('error', (e) => {
  const el = e.target;
  if (el.tagName !== 'IMG' || el.dataset.failed) return;
  el.dataset.failed = '1';
  const parent = el.parentElement;
  parent?.classList.add('img-failed');
  if (parent && el.dataset.glyph !== undefined) {
    const g = document.createElement('span');
    g.className = 'glyph';
    g.textContent = el.dataset.glyph || '🍽';
    parent.appendChild(g);
  }
  el.remove();
}, true);

window.addEventListener('hashchange', route);
window.addEventListener('restolux:logout', (e) => { toast(e.detail, 'error'); go('login'); });

(async function start() {
  if (session.token) {
    try { const { user } = await api('/auth/me'); session.setUser(user); } catch { /* handled by 401 listener */ }
  }
  route();
})();

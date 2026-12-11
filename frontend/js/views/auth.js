import { api, session } from '../api.js';
import { $, field, h, mount, readForm, showErrors, sized, toast } from '../ui.js';

const ART = h`<section class="auth-art" id="art">
  <div class="auth-top"><img src="/img/logo.svg" alt="" width="44" height="44"><a href="#/home" class="back-site">← Back to website</a></div>
  <div>
    <h1>Run the whole restaurant from <em>one</em> calm screen.</h1>
    <p>Orders, kitchen, tables, stock and guests — with AI that forecasts demand, plans purchasing and reads every review.</p>
  </div>
  <div class="auth-feats">
    <div><b>Smart POS & KDS</b>Dine-in, takeaway and delivery flow straight to the kitchen.</div>
    <div><b>Demand forecasting</b>Know tomorrow's portions before you prep.</div>
    <div><b>Review sentiment</b>Spot food, service and delivery issues early.</div>
    <div><b>Live analytics</b>Revenue, peak hours and best sellers at a glance.</div>
  </div>
</section>`;

const DEMO = [
  ['Admin', 'admin@restolux.pk', 'Admin@123'], ['Manager', 'manager@restolux.pk', 'Manager@123'],
  ['Waiter', 'waiter@restolux.pk', 'Waiter@123'], ['Chef', 'chef@restolux.pk', 'Chef@123'],
  ['Customer', 'customer@restolux.pk', 'Customer@123'],
];

async function artPhoto(root) {
  try {
    const site = await api('/site');
    if (site.demo_accounts) root.querySelector('.demo')?.removeAttribute('hidden');
    const art = root.querySelector('#art');
    const pic = document.createElement('img');
    pic.className = 'auth-photo'; pic.alt = ''; pic.src = sized(site.photos.reserve || site.photos.story, innerWidth > 900 ? 1280 : 960);
    art.prepend(pic);
  } catch { /* decorative only */ }
}

function done(res) {
  session.save(res.token, res.user);
  toast(`Welcome, ${res.user.name.split(' ')[0]}`, 'success');
  location.hash = '#/';
}

export function login(root) {
  const fields = [
    { name: 'email', label: 'Email', type: 'email', required: true, full: true, autocomplete: 'username' },
    { name: 'password', label: 'Password', type: 'password', required: true, full: true, autocomplete: 'current-password' },
  ];
  mount(root, h`<div class="auth">${ART}<section class="auth-form"><div class="box">
    <h1>Sign in</h1><p class="muted">Staff and customers use the same sign-in.</p>
    <form id="f" novalidate>${fields.map((f) => field(f))}
      <button class="btn primary block" type="submit">Sign in</button></form>
    <p class="small muted" style="margin-top:16px">New customer? <a href="#/register">Create an account</a></p>
    <div class="demo" hidden><b class="small">Demo accounts</b><span class="small muted"> — tap to fill</span>
      <div class="demo-grid">${DEMO.map(([r, e, p]) => h`<button type="button" class="btn sm" data-e="${e}" data-p="${p}">${r}</button>`)}</div></div>
  </div></section></div>`);
  artPhoto(root);
  const form = $('#f');
  root.querySelector('.demo').addEventListener('click', (e) => {
    const b = e.target.closest('[data-e]'); if (!b) return;
    form.email.value = b.dataset.e; form.password.value = b.dataset.p;
  });
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = form.querySelector('button[type=submit]');
    btn.disabled = true;
    try { done(await api('/auth/login', { method: 'POST', body: readForm(form, fields) })); }
    catch (err) { showErrors(form, err); }
    finally { btn.disabled = false; }
  });
}

export function register(root) {
  const fields = [
    { name: 'name', label: 'Full name', required: true, full: true, maxlength: 80, autocomplete: 'name' },
    { name: 'email', label: 'Email', type: 'email', required: true, full: true, autocomplete: 'email' },
    { name: 'phone', label: 'Phone', type: 'tel', placeholder: '03xx-xxxxxxx', full: true, autocomplete: 'tel' },
    { name: 'password', label: 'Password', type: 'password', required: true, full: true, autocomplete: 'new-password',
      help: 'At least 8 characters with a letter and a number.' },
  ];
  mount(root, h`<div class="auth">${ART}<section class="auth-form"><div class="box">
    <h1>Create your account</h1><p class="muted">Order online, book tables and share feedback.</p>
    <form id="f" novalidate>${fields.map((f) => field(f))}
      <button class="btn primary block" type="submit">Create account</button></form>
    <p class="small muted" style="margin-top:16px">Already registered? <a href="#/login">Sign in</a></p>
  </div></section></div>`);
  artPhoto(root);
  const form = $('#f');
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    try { done(await api('/auth/register', { method: 'POST', body: readForm(form, fields) })); }
    catch (err) { showErrors(form, err); }
  });
}

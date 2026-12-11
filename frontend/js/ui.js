// UI helpers: safe HTML templating, formatting, modals, forms, toasts.
class Raw { constructor(s) { this.s = s; } toString() { return this.s; } }
export const raw = (s) => new Raw(s);

export const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

function render(v) {
  if (v instanceof Raw) return v.s;
  if (Array.isArray(v)) return v.map(render).join('');
  if (v === null || v === undefined || v === false) return '';
  return esc(v);
}

/** Tagged template that escapes every interpolated value unless wrapped in raw()/h``. */
export function h(strings, ...vals) {
  let out = '';
  strings.forEach((s, i) => { out += s; if (i < vals.length) out += render(vals[i]); });
  return new Raw(out);
}

export function mount(el, content) { el.innerHTML = render(content); return el; }
export const $ = (sel, root = document) => root.querySelector(sel);
export const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

export const money = (n, dp = 0) => 'Rs ' + Number(n || 0).toLocaleString('en-PK', { minimumFractionDigits: dp, maximumFractionDigits: dp });
export const num = (n, dp = 0) => Number(n || 0).toLocaleString('en-PK', { maximumFractionDigits: dp });
export const pct = (n) => (n === null || n === undefined ? '—' : `${n > 0 ? '+' : ''}${n}%`);
export function when(s) {
  if (!s) return '—';
  const d = new Date(s.replace(' ', 'T'));
  if (Number.isNaN(d.getTime())) return s;
  return d.toLocaleString('en-PK', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
}
export const day = (s) => new Date(s + 'T00:00').toLocaleDateString('en-PK', { day: 'numeric', month: 'short' });
export const initials = (name) => (name || '?').split(' ').map((p) => p[0]).slice(0, 2).join('').toUpperCase();
export const label = (s) => String(s || '').replace(/_/g, ' ');

const BADGE = {
  pending: 'warn', preparing: 'info', ready: 'brass', served: 'info', completed: 'good', cancelled: 'bad',
  paid: 'good', unpaid: 'warn', refunded: 'bad', confirmed: 'good', seated: 'info', no_show: 'bad',
  available: 'good', occupied: 'bad', reserved: 'info', cleaning: 'warn',
  positive: 'good', neutral: 'warn', negative: 'bad', critical: 'bad', warning: 'warn', ok: 'good',
  active: 'good', inactive: 'bad',
};
export const badge = (status, text) => h`<span class="badge ${BADGE[status] || ''}">${label(text || status)}</span>`;
export const stars = (n) => h`<span class="stars" aria-label="${n} out of 5">${'★'.repeat(n)}${'☆'.repeat(5 - n)}</span>`;

export function toast(msg, type = 'info') {
  const el = document.createElement('div');
  el.className = `toast ${type}`;
  el.textContent = msg;
  document.getElementById('toasts').appendChild(el);
  setTimeout(() => el.remove(), type === 'error' ? 5200 : 3200);
}

export function errorToast(err) { toast(err?.message || 'Something went wrong', 'error'); }

export function modal({ title, body, actions = [], wide = false, onClose }) {
  const overlay = document.createElement('div');
  overlay.className = 'overlay';
  overlay.innerHTML = render(h`<div class="modal ${wide ? 'wide' : ''}" role="dialog" aria-modal="true" aria-label="${title}">
    <div class="modal-head"><h2>${title}</h2><button class="x" data-close aria-label="Close">×</button></div>
    <div class="modal-body"></div>
    ${actions.length ? h`<div class="modal-foot"></div>` : ''}
  </div>`);
  const bodyEl = overlay.querySelector('.modal-body');
  if (body instanceof Node) bodyEl.appendChild(body); else bodyEl.innerHTML = render(body);
  const close = () => { overlay.remove(); document.removeEventListener('keydown', onKey); onClose?.(); };
  const onKey = (e) => { if (e.key === 'Escape') close(); };
  document.addEventListener('keydown', onKey);
  overlay.addEventListener('mousedown', (e) => { if (e.target === overlay) close(); });
  overlay.querySelector('[data-close]').addEventListener('click', close);
  const foot = overlay.querySelector('.modal-foot');
  actions.forEach((a) => {
    const b = document.createElement('button');
    b.className = `btn ${a.cls || ''}`;
    b.textContent = a.label;
    b.addEventListener('click', async () => {
      if (a.onClick) {
        b.disabled = true;
        try { const keep = await a.onClick({ close, body: bodyEl, button: b }); if (keep !== true && a.closes !== false) close(); }
        catch (err) { errorToast(err); }
        finally { b.disabled = false; }
      } else close();
    });
    foot.appendChild(b);
  });
  document.body.appendChild(overlay);
  setTimeout(() => overlay.querySelector('input, select, textarea, .modal-foot .btn')?.focus(), 30);
  return { el: overlay, body: bodyEl, close };
}

export function confirmDialog(message, { title = 'Please confirm', okLabel = 'Confirm', danger = false } = {}) {
  return new Promise((resolve) => {
    let answered = false;
    modal({
      title, body: h`<p>${message}</p>`,
      onClose: () => { if (!answered) resolve(false); },
      actions: [
        { label: 'Cancel' },
        { label: okLabel, cls: danger ? 'danger' : 'primary', onClick: () => { answered = true; resolve(true); } },
      ],
    });
  });
}

/** Render a field definition to HTML. */
export function field(f, value) {
  const v = value ?? f.value ?? '';
  const common = h`name="${f.name}" id="f-${f.name}" ${f.required ? raw('required') : ''} ${f.placeholder ? h`placeholder="${f.placeholder}"` : ''}`;
  let input;
  if (f.type === 'select') {
    input = h`<select ${common}>${f.empty !== undefined ? h`<option value="">${f.empty}</option>` : ''}${(f.options || []).map((o) => {
      const [val, text] = Array.isArray(o) ? o : [o, label(o)];
      return h`<option value="${val}" ${String(val) === String(v) ? raw('selected') : ''}>${text}</option>`;
    })}</select>`;
  } else if (f.type === 'textarea') {
    input = h`<textarea ${common} maxlength="${f.maxlength || 1000}">${v}</textarea>`;
  } else if (f.type === 'checkbox') {
    return h`<label class="field ${f.full ? 'full' : ''}" data-field="${f.name}"><span><input type="checkbox" name="${f.name}" ${v ? raw('checked') : ''}>${f.label}</span><div class="err"></div></label>`;
  } else {
    input = h`<input type="${f.type || 'text'}" ${common} value="${v}" ${f.min !== undefined ? h`min="${f.min}"` : ''} ${f.max !== undefined ? h`max="${f.max}"` : ''} ${f.step ? h`step="${f.step}"` : ''} ${f.maxlength ? h`maxlength="${f.maxlength}"` : ''} ${f.autocomplete ? h`autocomplete="${f.autocomplete}"` : ''}>`;
  }
  return h`<label class="field ${f.full ? 'full' : ''}" data-field="${f.name}"><span>${f.label}</span>${input}${f.help ? h`<div class="help">${f.help}</div>` : ''}<div class="err"></div></label>`;
}

export function readForm(root, fields) {
  const out = {};
  fields.forEach((f) => {
    const el = root.querySelector(`[name="${f.name}"]`);
    if (!el) return;
    if (f.type === 'checkbox') out[f.name] = el.checked;
    else if (f.type === 'number') out[f.name] = el.value === '' ? null : Number(el.value);
    else out[f.name] = el.value.trim();
  });
  return out;
}

export function showErrors(root, err) {
  root.querySelectorAll('.field').forEach((el) => { el.classList.remove('invalid'); const e = el.querySelector('.err'); if (e) e.textContent = ''; });
  let shown = false;
  Object.entries(err?.details || {}).forEach(([k, msg]) => {
    const el = root.querySelector(`[data-field="${k}"]`);
    if (el && typeof msg === 'string') { el.classList.add('invalid'); el.querySelector('.err').textContent = msg; shown = true; }
  });
  if (!shown || err.status !== 422) toast(err.message, 'error');
}

/** Modal form with server-side validation messages mapped to fields. */
export function formModal({ title, fields, values = {}, submitLabel = 'Save', onSubmit, wide = false, extra }) {
  const form = document.createElement('form');
  form.noValidate = true;
  form.innerHTML = render(h`<div class="form-grid">${fields.map((f) => field(f, values[f.name]))}</div>`);
  if (extra) form.appendChild(extra);
  const m = modal({
    title, body: form, wide,
    actions: [{ label: 'Cancel' }, {
      label: submitLabel, cls: 'primary',
      onClick: async () => {
        try { await onSubmit(readForm(form, fields), form); }
        catch (err) { showErrors(form, err); return true; }
      },
    }],
  });
  form.addEventListener('submit', (e) => { e.preventDefault(); m.el.querySelector('.modal-foot .primary').click(); });
  return m;
}

export function pager(state, total, onChange) {
  const pages = Math.max(1, Math.ceil(total / state.per_page));
  const wrap = document.createElement('div');
  wrap.className = 'pager';
  wrap.innerHTML = render(h`<span>${num(total)} records · page ${state.page} of ${pages}</span>
    <span class="actions"><button class="btn sm" data-p="-1" ${state.page <= 1 ? raw('disabled') : ''}>Previous</button>
    <button class="btn sm" data-p="1" ${state.page >= pages ? raw('disabled') : ''}>Next</button></span>`);
  wrap.addEventListener('click', (e) => {
    const b = e.target.closest('[data-p]'); if (!b) return;
    state.page += Number(b.dataset.p); onChange();
  });
  return wrap;
}

export function emptyRow(cols, text = 'Nothing here yet.') { return h`<tr><td colspan="${cols}" class="empty">${text}</td></tr>`; }

/** Delegate clicks on [data-action] elements inside root to handlers. */
export function onAction(root, handlers) {
  root.addEventListener('click', (e) => {
    const el = e.target.closest('[data-action]');
    if (!el || !root.contains(el)) return;
    const fn = handlers[el.dataset.action];
    if (fn) { e.preventDefault(); fn(el, e); }
  });
}

export function segmented(options, current, onPick) {
  const el = document.createElement('div');
  el.className = 'seg';
  el.innerHTML = render(options.map(([v, t]) => h`<button type="button" data-v="${v}" class="${String(v) === String(current) ? 'on' : ''}">${t}</button>`));
  el.addEventListener('click', (e) => {
    const b = e.target.closest('button'); if (!b) return;
    el.querySelectorAll('button').forEach((x) => x.classList.toggle('on', x === b));
    onPick(b.dataset.v);
  });
  return el;
}

/** Picture used only when a dish photo cannot load: chosen from the dish name, then its category. */
const DISH_ICONS = [
  [/soup/i, '🍜'], [/biryani/i, '🍛'], [/pulao|rice/i, '🍚'], [/karahi|handi/i, '🥘'], [/kebab|kabab|boti|seekh/i, '🍢'],
  [/tikka|chicken/i, '🍗'], [/burger/i, '🍔'], [/sandwich/i, '🥪'], [/fries/i, '🍟'], [/daal|dal|lentil/i, '🍲'],
  [/vegetable|sabzi/i, '🥗'], [/naan|roti|paratha/i, '🫓'], [/raita|yogurt/i, '🥣'], [/salad/i, '🥗'], [/margarita|mint|lemonade/i, '🍹'],
  [/lassi/i, '🥛'], [/soft drink|cola|drink/i, '🥤'], [/chai|tea|coffee/i, '☕'], [/jamun/i, '🍡'], [/kheer|pudding|dessert/i, '🍮'],
];
const CATEGORY_ICONS = { Starters: '🍢', 'BBQ & Karahi': '🥘', Rice: '🍛', 'Fast Food': '🍔', Vegetarian: '🥗', Breads: '🫓', Sides: '🥣', Drinks: '🥤', Desserts: '🍮' };
export function dishGlyph(item) {
  const hit = DISH_ICONS.find(([re]) => re.test(item.name || ''));
  return hit ? hit[1] : (CATEGORY_ICONS[item.category_name] || '🍽');
}

// Responsive photos: our self-hosted photos exist at 500, 960, 1280 and 1920 px wide,
// so phones download a small copy and large screens a sharp one.
const PHOTO_RE = /^\/photos\/\d+\//;
export const sized = (url, w) => (url && PHOTO_RE.test(url) ? url.replace(PHOTO_RE, `/photos/${w}/`) : url);
export const srcset = (url, widths = [500, 960, 1280]) => (url && PHOTO_RE.test(url) ? widths.map((w) => `${sized(url, w)} ${w}w`).join(', ') : '');

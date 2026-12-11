// Shared menu picker + cart used by the staff POS and the customer ordering page.
import { api } from '../api.js';
import { $, dishGlyph, h, money, mount, onAction, sized, srcset } from '../ui.js';

export const thumb = (item) => h`<div class="thumb">${item.image_url ? h`<img src="${sized(item.image_url, 500)}" srcset="${srcset(item.image_url, [500, 960])}" sizes="(max-width: 700px) 50vw, 240px" alt="${item.name}" loading="lazy" decoding="async" data-glyph="${dishGlyph(item)}">` : h`<span class="glyph">${dishGlyph(item)}</span>`}</div>`;

export async function orderBuilder(root, { mode, headerFields, onSubmit, personal }) {
  const [{ items: menu }, { items: categories }, settings] = await Promise.all([
    api('/menu?available=1'), api('/categories'), api('/settings'),
  ]);
  const taxRate = Number(settings.tax_rate || 0);
  const state = { cat: '', q: '', cart: new Map(), suggestions: [] };
  const byId = new Map(menu.map((m) => [m.id, m]));

  mount(root, h`<div class="pos">
    <div>
      ${personal ? h`<div id="personal"></div>` : ''}
      <div class="toolbar"><input type="search" id="q" placeholder="Search dishes…" aria-label="Search menu"></div>
      <div class="cat-tabs" id="cats"></div>
      <div class="menu-grid" id="grid"></div>
    </div>
    <aside class="card cart"><div class="card-head"><h2>${mode === 'pos' ? 'Current order' : 'Your cart'}</h2><button class="btn ghost sm" data-action="clear">Clear</button></div>
      <div class="card-body"><form id="hdr" novalidate></form><div id="lines"></div><div id="sugg"></div><div id="totals"></div>
      <button class="btn brass block" id="submit" style="margin-top:12px">${mode === 'pos' ? 'Send to kitchen' : 'Place order'}</button></div></aside>
  </div>`);
  headerFields($('#hdr', root));

  const drawCats = () => mount($('#cats', root), h`<button data-cat="" class="${state.cat === '' ? 'on' : ''}">All</button>${categories.filter((c) => c.is_active)
    .map((c) => h`<button data-cat="${c.id}" class="${String(c.id) === state.cat ? 'on' : ''}">${c.name}</button>`)}`);
  const drawGrid = () => {
    const q = state.q.toLowerCase();
    const list = menu.filter((m) => (!state.cat || String(m.category_id) === state.cat) && (!q || m.name.toLowerCase().includes(q)));
    mount($('#grid', root), list.length ? list.map((m) => h`<button class="dish" data-action="add" data-id="${m.id}">
      ${thumb(m)}<b>${m.name}</b><span class="meta">${m.is_veg ? 'Veg · ' : ''}${'🌶'.repeat(m.spice_level)}${m.avg_rating ? ` ★ ${m.avg_rating}` : ''}</span>
      <span class="price">${money(m.price)}</span></button>`) : h`<p class="muted">No dishes match.</p>`);
  };
  const totals = () => {
    let sub = 0; state.cart.forEach((q, id) => { sub += byId.get(id).price * q; });
    return { sub, tax: sub * taxRate, total: sub * (1 + taxRate) };
  };
  const drawCart = () => {
    const lines = [...state.cart.entries()];
    mount($('#lines', root), lines.length ? lines.map(([id, q]) => {
      const m = byId.get(id);
      return h`<div class="cart-line"><div class="nm"><b>${m.name}</b><span class="small muted">${money(m.price)} each</span></div>
        <div class="qty"><button type="button" data-action="dec" data-id="${id}" aria-label="Less">−</button><span>${q}</span>
        <button type="button" data-action="add" data-id="${id}" aria-label="More">+</button></div>
        <b class="num" style="min-width:72px;text-align:right">${money(m.price * q)}</b></div>`;
    }) : h`<p class="muted small">Tap dishes to add them.</p>`);
    const t = totals();
    mount($('#totals', root), h`<div class="totals"><div><span>Subtotal</span><span class="num">${money(t.sub)}</span></div>
      <div><span>Tax (${Math.round(taxRate * 100)}%)</span><span class="num">${money(t.tax)}</span></div>
      <div class="grand"><span>Total</span><span class="num">${money(t.total)}</span></div></div>`);
    $('#submit', root).disabled = !lines.length;
    refreshSuggestions();
  };
  let timer;
  let suggestSeq = 0;
  const refreshSuggestions = () => {
    clearTimeout(timer);
    timer = setTimeout(async () => {
      const ids = [...state.cart.keys()];
      if (!ids.length) { suggestSeq += 1; mount($('#sugg', root), ''); return; }
      const reqId = ++suggestSeq;
      try {
        const res = await api(`/ai/recommendations?cart=${ids.join(',')}&k=3`);
        if (reqId !== suggestSeq) return; // a newer cart state is already being fetched
        res.items = res.items.filter((s) => !state.cart.has(s.id));
        mount($('#sugg', root), res.items.length ? h`<div class="suggest"><span class="ai-tag">✦ AI suggests</span>${res.items.map((s) => h`
          <div class="row"><span><b>${s.name}</b><br><span class="small muted">${s.reason}</span></span>
          <button type="button" class="btn sm" data-action="add" data-id="${s.id}">+ ${money(s.price)}</button></div>`)}</div>` : '');
      } catch { /* suggestions are optional */ }
    }, 250);
  };

  root.addEventListener('click', (e) => {
    const c = e.target.closest('[data-cat]');
    if (c) { state.cat = c.dataset.cat; drawCats(); drawGrid(); }
  });
  onAction(root, {
    add: (el) => {
      const id = Number(el.dataset.id);
      if (!byId.has(id)) return;
      state.cart.set(id, Math.min(50, (state.cart.get(id) || 0) + 1)); drawCart();
    },
    dec: (el) => { const id = Number(el.dataset.id); const q = (state.cart.get(id) || 0) - 1; if (q <= 0) state.cart.delete(id); else state.cart.set(id, q); drawCart(); },
    clear: () => { state.cart.clear(); drawCart(); },
  });
  $('#q', root).addEventListener('input', (e) => { state.q = e.target.value; drawGrid(); });
  $('#submit', root).addEventListener('click', async () => {
    const btn = $('#submit', root);
    btn.disabled = true;
    try {
      const items = [...state.cart.entries()].map(([menu_item_id, quantity]) => ({ menu_item_id, quantity }));
      await onSubmit(items, $('#hdr', root));
      state.cart.clear(); drawCart();
    } catch { /* the caller has already shown the error */ } finally { btn.disabled = !state.cart.size; }
  });
  if (personal) {
    try {
      const rec = await api('/ai/recommendations?k=4');
      const picks = [...(rec.order_again || []), ...(rec.you_may_like || rec.items || [])].slice(0, 6);
      mount($('#personal', root), h`<div class="card card-pad" style="margin-bottom:16px"><span class="ai-tag">✦ ${rec.personalized ? 'Picked for you' : 'Popular right now'}</span>
        <div class="menu-grid" style="margin-top:10px">${picks.map((m) => h`<button class="dish" data-action="add" data-id="${m.id}">
          ${thumb(m)}<b>${m.name}</b><span class="meta">${m.reason}</span><span class="price">${money(m.price)}</span></button>`)}</div></div>`);
    } catch { /* optional */ }
  }
  drawCats(); drawGrid(); drawCart();
}

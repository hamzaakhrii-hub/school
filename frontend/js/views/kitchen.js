import { api } from '../api.js';
import { $, errorToast, h, label, mount, onAction, toast } from '../ui.js';

const COLS = [
  ['pending', 'New', 'preparing', 'Start', ['admin', 'manager', 'chef']],
  ['preparing', 'Preparing', 'ready', 'Ready', ['admin', 'manager', 'chef']],
  ['ready', 'Ready to serve', 'served', 'Served', ['admin', 'manager', 'waiter']],
];

export default async function kitchen(page, { user }) {
  mount(page, h`<div class="page-head"><div><h1>Kitchen display</h1><p>Oldest tickets first · refreshes every 15 seconds.</p></div>
    <div class="actions"><span class="small muted" id="stamp"></span><button class="btn" data-action="refresh">Refresh</button></div></div><div class="kds" id="kds"></div>`);
  const load = async () => {
    const { items } = await api('/orders/kitchen');
    mount($('#kds', page), COLS.map(([status, title, next, btn, roles]) => {
      const list = items.filter((o) => o.status === status);
      return h`<section class="kds-col"><h3>${title} <span class="badge">${list.length}</span></h3>
        ${list.length ? list.map((o) => {
          const age = o.age_minutes;
          const cls = age >= 30 ? 'late' : age >= 15 ? 'mid' : 'fresh';
          return h`<article class="ticket ${cls}"><div class="top"><span>${o.table_number ? `Table ${o.table_number}` : label(o.order_type)}</span>
            <span class="num">${age} min</span></div><div class="small muted">${o.order_number}</div>
            <ul>${o.items.map((i) => h`<li><b>${i.quantity}×</b> ${i.item_name}${i.notes ? h` <span class="small muted">(${i.notes})</span>` : ''}</li>`)}</ul>
            ${o.notes ? h`<p class="small"><b>Note:</b> ${o.notes}</p>` : ''}
            ${roles.includes(user.role) ? h`<button class="btn primary block sm" data-action="move" data-id="${o.id}" data-next="${next}">${btn}</button>` : ''}</article>`;
        }) : h`<p class="muted small">No tickets.</p>`}</section>`;
    }));
    $('#stamp', page).textContent = `Updated ${new Date().toLocaleTimeString()}`;
  };
  onAction(page, {
    refresh: () => load().catch(errorToast),
    move: async (el) => {
      el.disabled = true;
      try { await api(`/orders/${el.dataset.id}/status`, { method: 'PATCH', body: { status: el.dataset.next } }); toast('Ticket updated', 'success'); await load(); }
      catch (err) { errorToast(err); el.disabled = false; }
    },
  });
  await load();
  const timer = setInterval(() => load().catch(() => {}), 15000);
  return () => clearInterval(timer);
}

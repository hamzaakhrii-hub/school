import { api } from '../api.js';
import { $, badge, confirmDialog, errorToast, formModal, h, modal, money, mount, onAction, toast } from '../ui.js';
import { openOrder } from './orders.js';

const STATUSES = ['available', 'occupied', 'reserved', 'cleaning'];

export default async function tables(page, { user }) {
  const isMgr = ['admin', 'manager'].includes(user.role);
  const fields = [
    { name: 'number', label: 'Table number', type: 'number', min: 1, max: 999, required: true },
    { name: 'capacity', label: 'Seats', type: 'number', min: 1, max: 30, required: true },
    { name: 'location', label: 'Area', maxlength: 40, value: 'Main Hall', full: true },
  ];
  mount(page, h`<div class="page-head"><div><h1>Floor & tables</h1><p>Tap a table to open its order or change its status.</p></div>
    <div class="actions">${isMgr ? h`<button class="btn primary" data-action="add">Add table</button>` : ''}</div></div>
    <div class="toolbar">${STATUSES.map((s) => badge(s))}</div><div class="floor" id="floor"></div>`);
  let list = [];
  const load = async () => {
    list = (await api('/tables')).items;
    mount($('#floor', page), list.map((t) => h`<button class="tbl ${t.status}" data-action="open" data-id="${t.id}">
      <div class="n">${t.number}</div><div class="small muted">${t.capacity} seats · ${t.location}</div>
      <div style="margin-top:8px">${badge(t.status)}</div>
      ${t.active_order_id ? h`<div class="small" style="margin-top:6px">Open bill ${money(t.active_order_total)}</div>` : ''}</button>`));
  };
  const setStatus = async (t, status) => {
    try { await api(`/tables/${t.id}`, { method: 'PATCH', body: { status } }); toast(`Table ${t.number} is ${status}`, 'success'); load(); }
    catch (err) { errorToast(err); }
  };
  onAction(page, {
    add: () => formModal({ title: 'Add table', fields, onSubmit: async (v) => { await api('/tables', { method: 'POST', body: v }); toast('Table added', 'success'); load(); } }),
    open: (el) => {
      const t = list.find((x) => x.id === Number(el.dataset.id));
      const m = modal({
        title: `Table ${t.number}`,
        body: h`<p>${t.capacity} seats · ${t.location} · ${badge(t.status)}</p>
          <div class="actions">${t.active_order_id ? h`<button class="btn primary" data-a="order">View open order</button>`
            : h`<a class="btn primary" href="#/pos?table=${t.id}">Start order</a>`}</div>
          <h3 style="margin:18px 0 8px">Set status</h3><div class="actions">${STATUSES.filter((s) => s !== t.status).map((s) => h`<button class="btn sm" data-s="${s}">${s}</button>`)}</div>
          ${isMgr ? h`<h3 style="margin:18px 0 8px">Manage</h3><div class="actions"><button class="btn sm" data-a="edit">Edit details</button><button class="btn sm danger" data-a="del">Delete table</button></div>` : ''}`,
      });
      m.body.addEventListener('click', async (e) => {
        const b = e.target.closest('button, a'); if (!b) return;
        if (b.tagName === 'A') { m.close(); return; }
        if (b.dataset.s) { m.close(); setStatus(t, b.dataset.s); }
        if (b.dataset.a === 'order') { m.close(); openOrder(t.active_order_id, load); }
        if (b.dataset.a === 'edit') {
          m.close();
          formModal({ title: `Edit table ${t.number}`, fields, values: t, onSubmit: async (v) => { await api(`/tables/${t.id}`, { method: 'PATCH', body: v }); toast('Table updated', 'success'); load(); } });
        }
        if (b.dataset.a === 'del') {
          m.close();
          if (await confirmDialog(`Delete table ${t.number}?`, { danger: true, okLabel: 'Delete' })) {
            try { await api(`/tables/${t.id}`, { method: 'DELETE' }); toast('Table deleted'); load(); } catch (err) { errorToast(err); }
          }
        }
      });
    },
  });
  await load();
}

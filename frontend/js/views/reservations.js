import { api, qs } from '../api.js';
import { $, badge, confirmDialog, emptyRow, errorToast, formModal, h, mount, onAction, pager, segmented, toast } from '../ui.js';

const ACTIONS = {
  pending: [['confirmed', 'Confirm'], ['cancelled', 'Cancel']],
  confirmed: [['seated', 'Seat guests'], ['no_show', 'No-show'], ['cancelled', 'Cancel']],
  seated: [['completed', 'Complete']],
};

function nextSlot() {
  const d = new Date(Date.now() + 2 * 3600e3);
  d.setMinutes(d.getMinutes() < 30 ? 30 : 60, 0, 0);
  if (d.getHours() < 12) d.setHours(13, 0);
  if (d.getHours() >= 22) { d.setDate(d.getDate() + 1); d.setHours(19, 0); }
  const p = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
}

export default async function reservations(page, { user }) {
  const customer = user.role === 'customer';
  const state = { page: 1, per_page: 20, tab: 'upcoming', date: '' };
  const tables = customer ? [] : (await api('/tables')).items;
  // A booking started on the public website (date, time, guests) pre-fills the form.
  let prefill = null;
  try { prefill = JSON.parse(sessionStorage.getItem('restolux.book') || 'null'); sessionStorage.removeItem('restolux.book'); } catch { prefill = null; }
  const fields = [
    ...(customer ? [] : [{ name: 'customer_name', label: 'Guest name', required: true, maxlength: 80 }]),
    { name: 'phone', label: 'Phone', type: 'tel', required: !customer, value: user.phone || '', maxlength: 20 },
    { name: 'party_size', label: 'Guests', type: 'number', min: 1, max: 30, value: prefill?.party_size || 2, required: true },
    { name: 'reserved_for', label: 'Date & time', type: 'datetime-local', value: prefill?.reserved_for || nextSlot(), required: true },
    { name: 'duration_minutes', label: 'Duration (minutes)', type: 'number', min: 30, max: 240, value: 90 },
    ...(customer ? [] : [{ name: 'table_id', label: 'Table', type: 'select', empty: 'Auto-assign best fit', options: tables.map((t) => [t.id, `Table ${t.number} (${t.capacity} seats)`]) }]),
    { name: 'notes', label: 'Special requests', full: true, maxlength: 300 },
  ];
  mount(page, h`<div class="page-head"><div><h1>${customer ? 'Book a table' : 'Reservations'}</h1>
    <p>${customer ? 'Reserve a table — we will confirm it shortly.' : 'Bookings are checked for clashes and auto-assigned to the best-fit table.'}</p></div>
    <div class="actions"><button class="btn primary" data-action="new">New reservation</button></div></div>
    <div class="toolbar"><span id="tabs"></span>${customer ? '' : h`<input type="date" id="date" aria-label="Filter by date">`}</div>
    <div class="card"><div class="table-wrap"><table class="data"><thead><tr><th>Guest</th><th>When</th><th class="right">Guests</th><th>Table</th><th>Status</th><th>Notes</th><th></th></tr></thead>
    <tbody id="rows"></tbody></table></div><div id="pg"></div></div>`);
  $('#tabs', page).appendChild(segmented([['upcoming', 'Upcoming'], ['all', 'All']], state.tab, (v) => { state.tab = v; state.page = 1; load(); }));
  const load = async () => {
    const res = await api(`/reservations${qs({ page: state.page, per_page: state.per_page, upcoming: state.tab === 'upcoming' ? 1 : '', date: state.date })}`);
    mount($('#rows', page), res.items.length ? res.items.map((r) => h`<tr>
      <td><b>${r.customer_name}</b><div class="small muted">${r.phone}</div></td><td class="nowrap">${r.reserved_for}</td>
      <td class="right">${r.party_size}</td><td>${r.table_number ? `T${r.table_number}` : '—'}</td><td>${badge(r.status)}</td>
      <td class="small">${r.notes || ''}</td>
      <td class="right nowrap">${customer
        ? (['pending', 'confirmed'].includes(r.status) ? h`<button class="btn sm danger" data-action="set" data-id="${r.id}" data-s="cancelled">Cancel</button>` : '')
        : (ACTIONS[r.status] || []).map(([s, t]) => h`<button class="btn sm ${s === 'cancelled' || s === 'no_show' ? 'danger' : ''}" data-action="set" data-id="${r.id}" data-s="${s}">${t}</button> `)}</td></tr>`)
      : emptyRow(7, customer ? 'You have no bookings yet.' : 'No reservations.'));
    $('#pg', page).replaceChildren(pager(state, res.total, load));
  };
  onAction(page, {
    new: () => formModal({
      title: 'New reservation', fields, submitLabel: 'Book table',
      onSubmit: async (v) => {
        if (v.table_id) v.table_id = Number(v.table_id); else delete v.table_id;
        const r = await api('/reservations', { method: 'POST', body: v });
        toast(`Booked for ${r.reserved_for} · Table ${r.table_number}`, 'success'); load();
      },
    }),
    set: async (el) => {
      if (el.dataset.s === 'cancelled' && !(await confirmDialog('Cancel this reservation?', { danger: true, okLabel: 'Cancel booking' }))) return;
      try { await api(`/reservations/${el.dataset.id}`, { method: 'PATCH', body: { status: el.dataset.s } }); toast('Reservation updated', 'success'); load(); }
      catch (err) { errorToast(err); }
    },
  });
  $('#date', page)?.addEventListener('change', (e) => { state.date = e.target.value; state.tab = 'all'; state.page = 1; load(); });
  await load();
  if (prefill) $('[data-action="new"]', page)?.click();
}

import { api, qs, session } from '../api.js';
import { $, badge, confirmDialog, emptyRow, errorToast, formModal, h, label, modal, money, mount, num, onAction, pager, segmented, toast, when } from '../ui.js';

const NEXT = {
  pending: [['preparing', 'Start preparing', ['admin', 'manager', 'chef']]],
  preparing: [['ready', 'Mark ready', ['admin', 'manager', 'chef']]],
  ready: [['served', 'Mark served', ['admin', 'manager', 'waiter']]],
  served: [],
};

export function invoiceHTML(inv) {
  const o = inv.order;
  return h`<div class="invoice print-area"><h2>${inv.restaurant.name}</h2>
    <div class="c small">${inv.restaurant.address}<br>${inv.restaurant.phone}${inv.restaurant.ntn ? h`<br>NTN ${inv.restaurant.ntn}` : ''}</div><hr>
    <div>Invoice: ${o.order_number}<br>Date: ${o.created_at}<br>Type: ${label(o.order_type)}${o.table_number ? h` · Table ${o.table_number}` : ''}
    ${o.customer_name ? h`<br>Customer: ${o.customer_name}` : ''}${o.waiter_name ? h`<br>Served by: ${o.waiter_name}` : ''}</div><hr>
    <table>${o.items.map((i) => h`<tr><td>${i.quantity} × ${i.item_name}</td><td class="right">${num(i.unit_price * i.quantity, 2)}</td></tr>`)}</table><hr>
    <table><tr><td>Subtotal</td><td class="right">${num(o.subtotal, 2)}</td></tr>
      ${o.discount ? h`<tr><td>Discount</td><td class="right">-${num(o.discount, 2)}</td></tr>` : ''}
      <tr><td>Tax (${Math.round(inv.tax_rate * 100)}%)</td><td class="right">${num(o.tax, 2)}</td></tr>
      <tr><td><b>Total ${inv.currency}</b></td><td class="right"><b>${num(o.total, 2)}</b></td></tr>
      <tr><td>Payment</td><td class="right">${o.payment_status}${o.payment_method ? h` (${o.payment_method})` : ''}</td></tr></table><hr>
    <div class="c">Thank you for dining with us!</div></div>`;
}

export async function showInvoice(id) {
  const inv = await api(`/orders/${id}/invoice`);
  modal({ title: 'Invoice', body: invoiceHTML(inv), actions: [{ label: 'Close' }, { label: 'Print', cls: 'primary', onClick: () => { window.print(); return true; } }] });
}

function payDialog(order, refresh) {
  const isMgr = ['admin', 'manager'].includes(session.user.role);
  const fields = [
    { name: 'payment_method', label: 'Payment method', type: 'select', options: ['cash', 'card', 'wallet'], value: 'cash' },
    { name: 'discount_percent', label: `Discount % (max ${isMgr ? 100 : 10})`, type: 'number', min: 0, max: isMgr ? 100 : 10, step: '0.5', value: 0 },
    { name: 'amount_received', label: 'Cash received (Rs)', type: 'number', min: 0, step: '1', full: true, help: `Order total before discount: ${money(order.total, 2)}` },
  ];
  formModal({
    title: `Take payment · ${order.order_number}`, fields, submitLabel: 'Record payment',
    onSubmit: async (v) => {
      if (v.payment_method !== 'cash' || v.amount_received === null) delete v.amount_received;
      const res = await api(`/orders/${order.id}/pay`, { method: 'POST', body: v });
      toast(res.change_due ? `Paid. Change due: ${money(res.change_due, 2)}` : 'Payment recorded', 'success');
      refresh();
    },
  });
}

function addItemsDialog(order, refresh) {
  api('/menu?available=1').then(({ items }) => {
    const fields = [
      { name: 'menu_item_id', label: 'Dish', type: 'select', full: true, options: items.map((m) => [m.id, `${m.name} — ${money(m.price)}`]) },
      { name: 'quantity', label: 'Quantity', type: 'number', min: 1, max: 50, value: 1 },
      { name: 'notes', label: 'Notes', maxlength: 200 },
    ];
    formModal({
      title: 'Add items', fields, submitLabel: 'Add to order',
      onSubmit: async (v) => {
        await api(`/orders/${order.id}/items`, { method: 'POST', body: { items: [{ ...v, menu_item_id: Number(v.menu_item_id) }] } });
        toast('Items added', 'success'); refresh();
      },
    });
  }).catch(errorToast);
}

export async function openOrder(id, onChange = () => {}) {
  const role = session.user.role;
  let m;
  const draw = async () => {
    const o = await api(`/orders/${id}`);
    const open = !['completed', 'cancelled'].includes(o.status);
    const staff = role !== 'customer';
    const body = h`
      <div class="actions" style="margin-bottom:12px">${badge(o.status)} ${badge(o.payment_status)} <span class="chip">${label(o.order_type)}</span>
        ${o.table_number ? h`<span class="chip">Table ${o.table_number}</span>` : ''}</div>
      <div class="small muted">Placed ${when(o.created_at)}${o.waiter_name ? h` · by ${o.waiter_name}` : ''}${o.customer_name ? h` · for ${o.customer_name}` : ''}</div>
      ${o.delivery_address ? h`<p class="small"><b>Deliver to:</b> ${o.delivery_address}</p>` : ''}
      ${o.notes ? h`<p class="small"><b>Notes:</b> ${o.notes}</p>` : ''}
      <table class="data" style="margin-top:10px"><thead><tr><th>Item</th><th class="right">Qty</th><th class="right">Amount</th><th></th></tr></thead><tbody>
        ${o.items.map((i) => h`<tr><td>${i.item_name}${i.notes ? h`<div class="small muted">${i.notes}</div>` : ''}</td><td class="right">${i.quantity}</td>
          <td class="right num">${money(i.unit_price * i.quantity)}</td>
          <td class="right">${staff && o.status === 'pending' && o.items.length > 1 ? h`<button class="btn sm danger" data-action="rm" data-line="${i.id}">Remove</button>` : ''}</td></tr>`)}
      </tbody></table>
      <div class="totals" style="max-width:280px;margin-left:auto">
        <div><span>Subtotal</span><span class="num">${money(o.subtotal, 2)}</span></div>
        ${o.discount ? h`<div><span>Discount</span><span class="num">−${money(o.discount, 2)}</span></div>` : ''}
        <div><span>Tax</span><span class="num">${money(o.tax, 2)}</span></div>
        <div class="grand"><span>Total</span><span class="num">${money(o.total, 2)}</span></div></div>
      <div class="actions" style="margin-top:16px">
        ${(NEXT[o.status] || []).filter(([, , roles]) => roles.includes(role)).map(([s, t]) => h`<button class="btn primary" data-action="status" data-s="${s}">${t}</button>`)}
        ${staff && role !== 'chef' && open && o.payment_status === 'unpaid' ? h`<button class="btn brass" data-action="pay">Take payment</button>` : ''}
        ${staff && role !== 'chef' && open && o.payment_status === 'paid' && ['ready', 'served'].includes(o.status) ? h`<button class="btn primary" data-action="status" data-s="completed">Complete order</button>` : ''}
        ${staff && role !== 'chef' && open && o.payment_status === 'unpaid' ? h`<button class="btn" data-action="additems">Add items</button>` : ''}
        <button class="btn" data-action="invoice">Invoice</button>
        ${(staff && role !== 'chef' && ['pending', 'preparing'].includes(o.status)) || (role === 'customer' && o.status === 'pending')
          ? h`<button class="btn danger" data-action="cancel">Cancel order</button>` : ''}
      </div>`;
    if (!m) {
      m = modal({ title: `Order ${o.order_number}`, body, wide: true, onClose: onChange });
      onAction(m.body, handlers);
    } else mount(m.body, body);
    return o;
  };
  const refresh = () => draw().catch(errorToast);
  const setStatus = async (status) => {
    try { await api(`/orders/${id}/status`, { method: 'PATCH', body: { status } }); toast(`Order ${label(status)}`, 'success'); refresh(); }
    catch (err) { errorToast(err); }
  };
  const handlers = {
    status: (el) => setStatus(el.dataset.s),
    cancel: async () => { if (await confirmDialog('Cancel this order? This cannot be undone.', { danger: true, okLabel: 'Cancel order' })) setStatus('cancelled'); },
    pay: async () => payDialog(await api(`/orders/${id}`), refresh),
    additems: async () => addItemsDialog(await api(`/orders/${id}`), refresh),
    invoice: () => showInvoice(id).catch(errorToast),
    rm: async (el) => {
      try { await api(`/orders/${id}/items/${el.dataset.line}`, { method: 'DELETE' }); refresh(); } catch (err) { errorToast(err); }
    },
  };
  try { await draw(); } catch (err) { errorToast(err); }
}

export default async function orders(page, { params }) {
  const state = { page: 1, per_page: 20, tab: 'open', q: '', order_type: '', date: '' };
  mount(page, h`<div class="page-head"><div><h1>Orders</h1><p>Track every order from kitchen to payment.</p></div>
    <div class="actions"><a class="btn primary" href="#/pos">New order</a></div></div>
    <div class="toolbar"><span id="tabs"></span>
      <input type="search" id="q" placeholder="Order # or customer" aria-label="Search orders">
      <select id="type" aria-label="Order type"><option value="">All types</option><option value="dine_in">Dine-in</option><option value="takeaway">Takeaway</option><option value="delivery">Delivery</option></select>
      <input type="date" id="date" aria-label="Date"></div>
    <div class="card"><div class="table-wrap"><table class="data"><thead><tr><th>Order</th><th>Type</th><th>Customer / Table</th><th class="right">Items</th>
      <th class="right">Total</th><th>Status</th><th>Payment</th><th>Time</th></tr></thead><tbody id="rows"></tbody></table></div><div id="pg"></div></div>`);
  $('#tabs', page).appendChild(segmented([['open', 'Open'], ['completed', 'Completed'], ['cancelled', 'Cancelled'], ['all', 'All']], state.tab, (v) => { state.tab = v; state.page = 1; load(); }));
  const load = async () => {
    const query = { page: state.page, per_page: state.per_page, q: state.q, order_type: state.order_type, date: state.date };
    if (state.tab === 'open') query.open = 1; else if (state.tab !== 'all') query.status = state.tab;
    const res = await api(`/orders${qs(query)}`);
    mount($('#rows', page), res.items.length ? res.items.map((o) => h`<tr class="click" data-action="open" data-id="${o.id}">
      <td><b>${o.order_number}</b></td><td>${label(o.order_type)}</td>
      <td>${o.customer_name || 'Walk-in'}${o.table_number ? h` · T${o.table_number}` : ''}</td><td class="right">${o.item_count}</td>
      <td class="right num">${money(o.total)}</td><td>${badge(o.status)}</td><td>${badge(o.payment_status)}</td><td class="nowrap small">${when(o.created_at)}</td></tr>`)
      : emptyRow(8, 'No orders match these filters.'));
    $('#pg', page).replaceChildren(pager(state, res.total, load));
  };
  onAction(page, { open: (el) => openOrder(Number(el.dataset.id), load) });
  let t;
  $('#q', page).addEventListener('input', (e) => { clearTimeout(t); t = setTimeout(() => { state.q = e.target.value; state.page = 1; load(); }, 300); });
  $('#type', page).addEventListener('change', (e) => { state.order_type = e.target.value; state.page = 1; load(); });
  $('#date', page).addEventListener('change', (e) => { state.date = e.target.value; state.page = 1; load(); });
  await load();
  if (params.get('id')) openOrder(Number(params.get('id')), load);
}

import { api, qs } from '../api.js';
import { $, badge, emptyRow, h, label, money, mount, onAction, pager, when } from '../ui.js';
import { openOrder } from './orders.js';

export default async function myorders(page) {
  const state = { page: 1, per_page: 15 };
  mount(page, h`<div class="page-head"><div><h1>My orders</h1><p>Live status of your orders. This page refreshes every 20 seconds.</p></div>
    <div class="actions"><a class="btn primary" href="#/order">Order again</a></div></div>
    <div class="card"><div class="table-wrap"><table class="data"><thead><tr><th>Order</th><th>Type</th><th class="right">Items</th><th class="right">Total</th><th>Status</th><th>Placed</th></tr></thead>
    <tbody id="rows"></tbody></table></div><div id="pg"></div></div>`);
  const load = async () => {
    const res = await api(`/orders${qs(state)}`);
    mount($('#rows', page), res.items.length ? res.items.map((o) => h`<tr class="click" data-action="open" data-id="${o.id}"><td><b>${o.order_number}</b></td>
      <td>${label(o.order_type)}</td><td class="right">${o.item_count}</td><td class="right num">${money(o.total)}</td><td>${badge(o.status)}</td>
      <td class="small">${when(o.created_at)}</td></tr>`) : emptyRow(6, 'No orders yet — your first one is a tap away.'));
    $('#pg', page).replaceChildren(pager(state, res.total, load));
  };
  onAction(page, { open: (el) => openOrder(Number(el.dataset.id), load) });
  await load();
  const timer = setInterval(() => load().catch(() => {}), 20000);
  return () => clearInterval(timer);
}

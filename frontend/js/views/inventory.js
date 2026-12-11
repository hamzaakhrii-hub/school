import { api, qs } from '../api.js';
import { $, badge, confirmDialog, emptyRow, errorToast, formModal, h, label, money, mount, num, onAction, pager, segmented, toast, when } from '../ui.js';

const UNITS = ['kg', 'g', 'l', 'ml', 'pcs', 'dozen', 'pack'];

export default async function inventory(page, { user }) {
  const isMgr = ['admin', 'manager'].includes(user.role);
  const state = { tab: 'stock', q: '', low: false, mv: { page: 1, per_page: 25 } };
  let items = [];
  mount(page, h`<div class="page-head"><div><h1>Inventory</h1><p>Stock is deducted automatically from recipes when the kitchen starts an order.</p></div>
    <div class="actions">${isMgr ? h`<button class="btn primary" data-action="new">Add ingredient</button>` : ''}</div></div>
    <div class="grid g3" id="tiles"></div>
    <div class="toolbar" style="margin-top:16px"><span id="tabs"></span></div><div id="body"></div>`);
  $('#tabs', page).appendChild(segmented([['stock', 'Stock'], ['plan', '✦ AI reorder plan'], ['moves', 'Movements']], state.tab, (v) => { state.tab = v; draw(); }));

  const fields = [
    { name: 'name', label: 'Name', required: true, maxlength: 60 },
    { name: 'unit', label: 'Unit', type: 'select', options: UNITS },
    { name: 'stock_qty', label: 'Opening stock', type: 'number', min: 0, step: '0.01', value: 0 },
    { name: 'reorder_level', label: 'Reorder level', type: 'number', min: 0, step: '0.01', value: 0 },
    { name: 'unit_cost', label: 'Unit cost (Rs)', type: 'number', min: 0, step: '0.01', value: 0 },
    { name: 'supplier', label: 'Supplier', maxlength: 100 },
  ];

  const loadStock = async () => {
    const res = await api(`/inventory${qs({ q: state.q, low: state.low ? 1 : '' })}`);
    items = res.items;
    mount($('#tiles', page), h`<div class="card kpi"><div class="label">Ingredients</div><div class="value">${res.summary.count}</div></div>
      <div class="card kpi"><div class="label">Below reorder level</div><div class="value">${res.summary.low_stock}</div></div>
      <div class="card kpi"><div class="label">Stock value</div><div class="value">${money(res.summary.stock_value)}</div></div>`);
    return res;
  };

  const draw = async () => {
    const body = $('#body', page);
    mount(body, h`<p class="muted">Loading…</p>`);
    if (state.tab === 'stock') {
      await loadStock();
      mount(body, h`<div class="toolbar"><input type="search" id="q" placeholder="Search ingredient" value="${state.q}" aria-label="Search">
        <label class="small"><input type="checkbox" id="low" ${state.low ? 'checked' : ''}>Low stock only</label></div>
        <div class="card"><div class="table-wrap"><table class="data"><thead><tr><th>Ingredient</th><th class="right">In stock</th><th class="right">Reorder at</th>
        <th class="right">Unit cost</th><th class="right">Value</th><th>Supplier</th><th>Status</th><th></th></tr></thead><tbody>
        ${items.length ? items.map((i) => h`<tr><td><b>${i.name}</b></td><td class="right num">${num(i.stock_qty, 2)} ${i.unit}</td>
          <td class="right num">${num(i.reorder_level, 2)}</td><td class="right num">${money(i.unit_cost)}</td><td class="right num">${money(i.stock_value)}</td>
          <td class="small">${i.supplier || '—'}</td><td>${i.is_low ? badge('warning', 'Low') : badge('ok', 'OK')}</td>
          <td class="right nowrap"><button class="btn sm" data-action="adjust" data-id="${i.id}">Adjust</button>
          ${isMgr ? h` <button class="btn sm" data-action="edit" data-id="${i.id}">Edit</button> <button class="btn sm danger" data-action="del" data-id="${i.id}">Delete</button>` : ''}</td></tr>`)
          : emptyRow(8, 'No ingredients found.')}</tbody></table></div></div>`);
      let t;
      $('#q', body).addEventListener('input', (e) => { clearTimeout(t); t = setTimeout(() => { state.q = e.target.value; draw(); }, 300); });
      $('#low', body).addEventListener('change', (e) => { state.low = e.target.checked; draw(); });
    } else if (state.tab === 'plan') {
      const plan = await api('/ai/inventory-plan?days=7');
      mount(body, h`<div class="card"><div class="card-head"><div><h2><span class="ai-tag">✦ AI</span> 7-day purchase plan</h2>
        <p>Forecast dish demand × recipes → ingredient usage, days of cover and suggested order (20% safety buffer).</p></div>
        <div class="right"><div class="small muted">Estimated spend</div><b>${money(plan.total_estimated_cost)}</b></div></div>
        <div class="card-body table-wrap"><table class="data"><thead><tr><th>Ingredient</th><th class="right">In stock</th><th class="right">Forecast use (7d)</th>
        <th class="right">Days of cover</th><th class="right">Suggested order</th><th class="right">Est. cost</th><th>Supplier</th><th>Risk</th></tr></thead><tbody>
        ${plan.items.map((p) => h`<tr><td><b>${p.name}</b></td><td class="right num">${num(p.stock_qty, 2)} ${p.unit}</td>
          <td class="right num">${num(p.forecast_usage, 2)} ${p.unit}</td><td class="right num">${p.days_of_cover ?? '—'}</td>
          <td class="right num">${p.suggested_order_qty ? `${num(p.suggested_order_qty, 1)} ${p.unit}` : '—'}</td>
          <td class="right num">${p.estimated_cost ? money(p.estimated_cost) : '—'}</td><td class="small">${p.supplier || '—'}</td><td>${badge(p.risk)}</td></tr>`)}
        </tbody></table></div></div>`);
    } else {
      const res = await api(`/inventory/movements${qs({ page: state.mv.page, per_page: state.mv.per_page })}`);
      mount(body, h`<div class="card"><div class="table-wrap"><table class="data"><thead><tr><th>When</th><th>Ingredient</th><th>Reason</th>
        <th class="right">Change</th><th>Reference</th><th>By</th></tr></thead><tbody>
        ${res.items.length ? res.items.map((m) => h`<tr><td class="nowrap small">${when(m.created_at)}</td><td>${m.ingredient_name}</td><td>${label(m.reason)}</td>
          <td class="right num" style="color:${m.change_qty < 0 ? 'var(--bad)' : 'var(--good)'}">${m.change_qty > 0 ? '+' : ''}${num(m.change_qty, 3)} ${m.unit}</td>
          <td class="small">${m.reference || ''}</td><td class="small">${m.user_name || '—'}</td></tr>`) : emptyRow(6)}</tbody></table></div><div id="pg"></div></div>`);
      $('#pg', body).replaceChildren(pager(state.mv, res.total, draw));
    }
  };

  onAction(page, {
    new: () => formModal({ title: 'Add ingredient', fields, onSubmit: async (v) => { await api('/inventory', { method: 'POST', body: v }); toast('Ingredient added', 'success'); draw(); } }),
    edit: (el) => {
      const i = items.find((x) => x.id === Number(el.dataset.id));
      formModal({ title: `Edit ${i.name}`, fields: fields.filter((f) => f.name !== 'stock_qty'), values: i,
        onSubmit: async (v) => { await api(`/inventory/${i.id}`, { method: 'PATCH', body: v }); toast('Ingredient updated', 'success'); draw(); } });
    },
    adjust: (el) => {
      const i = items.find((x) => x.id === Number(el.dataset.id));
      const reasons = isMgr ? ['purchase', 'waste', 'adjustment'] : ['waste', 'adjustment'];
      formModal({
        title: `Adjust stock · ${i.name}`, submitLabel: 'Save adjustment',
        fields: [
          { name: 'reason', label: 'Reason', type: 'select', options: reasons },
          { name: 'change_qty', label: `Quantity (${i.unit})`, type: 'number', step: '0.001', required: true, help: 'Positive adds stock. For adjustments use a negative number to reduce.' },
          { name: 'reference', label: 'Reference / note', full: true, maxlength: 200, placeholder: 'e.g. PO-1203 or spoiled batch' },
        ],
        onSubmit: async (v) => { await api(`/inventory/${i.id}/adjust`, { method: 'POST', body: v }); toast('Stock updated', 'success'); draw(); },
      });
    },
    del: async (el) => {
      const i = items.find((x) => x.id === Number(el.dataset.id));
      if (!(await confirmDialog(`Delete ${i.name}?`, { danger: true, okLabel: 'Delete' }))) return;
      try { await api(`/inventory/${i.id}`, { method: 'DELETE' }); toast('Ingredient deleted'); draw(); } catch (err) { errorToast(err); }
    },
  });
  await draw();
}

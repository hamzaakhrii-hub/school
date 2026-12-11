import { api, qs } from '../api.js';
import { $, emptyRow, field, h, mount, pager, readForm, showErrors, toast, when } from '../ui.js';

export default async function settings(page) {
  const s = await api('/settings');
  const fields = [
    { name: 'restaurant_name', label: 'Restaurant name', required: true },
    { name: 'phone', label: 'Phone' },
    { name: 'address', label: 'Address', full: true },
    { name: 'ntn', label: 'NTN (tax number)' },
    { name: 'currency', label: 'Currency', type: 'select', options: ['PKR', 'USD', 'AED', 'GBP', 'EUR'] },
    { name: 'tax_rate', label: 'Sales tax rate (0.16 = 16%)', type: 'number', min: 0, max: 0.5, step: '0.01' },
    { name: 'open_hour', label: 'Opening hour (0–23)', type: 'number', min: 0, max: 23 },
    { name: 'close_hour', label: 'Last booking hour (1–24)', type: 'number', min: 1, max: 24 },
  ];
  const audit = { page: 1, per_page: 20 };
  mount(page, h`<div class="page-head"><div><h1>Settings & audit log</h1><p>Invoice details, tax and booking hours. Every change in the system is recorded below.</p></div></div>
    <div class="card card-pad"><form id="f" novalidate><div class="form-grid">${fields.map((f) => field(f, s[f.name]))}</div>
      <button class="btn primary" type="submit">Save settings</button></form></div>
    <div class="card" style="margin-top:16px"><div class="card-head"><h2>Audit log</h2></div><div class="card-body table-wrap">
      <table class="data"><thead><tr><th>When</th><th>User</th><th>Action</th><th>Entity</th><th>Details</th><th>IP</th></tr></thead><tbody id="rows"></tbody></table></div><div id="pg"></div></div>`);
  const form = $('#f', page);
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    try { await api('/settings', { method: 'PATCH', body: readForm(form, fields) }); toast('Settings saved', 'success'); loadAudit(); }
    catch (err) { showErrors(form, err); }
  });
  const loadAudit = async () => {
    const res = await api(`/audit-logs${qs(audit)}`);
    mount($('#rows', page), res.items.length ? res.items.map((a) => h`<tr><td class="small nowrap">${when(a.created_at)}</td>
      <td>${a.user_name || 'System'} <span class="small muted">${a.user_role || ''}</span></td><td>${a.action}</td>
      <td>${a.entity}${a.entity_id ? ` #${a.entity_id}` : ''}</td><td class="small" style="max-width:320px;word-break:break-word">${a.details || ''}</td><td class="small">${a.ip || ''}</td></tr>`) : emptyRow(6));
    $('#pg', page).replaceChildren(pager(audit, res.total, loadAudit));
  };
  await loadAudit();
}

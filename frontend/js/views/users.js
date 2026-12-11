import { api, qs, session } from '../api.js';
import { $, badge, confirmDialog, emptyRow, errorToast, formModal, h, mount, onAction, pager, toast, when } from '../ui.js';

const ROLES = ['admin', 'manager', 'waiter', 'chef', 'customer'];

export default async function users(page) {
  const state = { page: 1, per_page: 20, role: '', q: '' };
  let list = [];
  mount(page, h`<div class="page-head"><div><h1>Users & roles</h1><p>Staff accounts and their permissions. Customers can also self-register.</p></div>
    <div class="actions"><button class="btn primary" data-action="new">Add user</button></div></div>
    <div class="toolbar"><input type="search" id="q" placeholder="Name or email" aria-label="Search users">
      <select id="role" aria-label="Role"><option value="">All roles</option>${ROLES.map((r) => h`<option value="${r}">${r}</option>`)}</select></div>
    <div class="card"><div class="table-wrap"><table class="data"><thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Status</th><th>Last sign-in</th><th></th></tr></thead>
    <tbody id="rows"></tbody></table></div><div id="pg"></div></div>
    <div class="card card-pad" style="margin-top:16px"><h3>Role permissions</h3><table class="data small" style="margin-top:8px"><tbody>
      <tr><td><b>Admin</b></td><td>Everything, including users, settings and audit log</td></tr>
      <tr><td><b>Manager</b></td><td>Menu, inventory, tables, orders, reservations, analytics, AI insights; discounts up to 100%</td></tr>
      <tr><td><b>Waiter</b></td><td>POS orders, payments (discount up to 10%), tables, reservations, serving</td></tr>
      <tr><td><b>Chef</b></td><td>Kitchen display, dish availability, stock waste/adjustments</td></tr>
      <tr><td><b>Customer</b></td><td>Online ordering, own orders, table booking, reviews</td></tr></tbody></table></div>`);
  const load = async () => {
    const res = await api(`/users${qs(state)}`);
    list = res.items;
    mount($('#rows', page), list.length ? list.map((u) => h`<tr><td><b>${u.name}</b><div class="small muted">${u.phone || ''}</div></td><td>${u.email}</td>
      <td><span class="chip">${u.role}</span></td><td>${badge(u.is_active ? 'active' : 'inactive')}</td><td class="small">${when(u.last_login)}</td>
      <td class="right nowrap"><button class="btn sm" data-action="edit" data-id="${u.id}">Edit</button>
      ${u.id !== session.user.id ? h` <button class="btn sm danger" data-action="del" data-id="${u.id}">Delete</button>` : ''}</td></tr>`) : emptyRow(6));
    $('#pg', page).replaceChildren(pager(state, res.total, load));
  };
  onAction(page, {
    new: () => formModal({
      title: 'Add user', fields: [
        { name: 'name', label: 'Full name', required: true, maxlength: 80 }, { name: 'email', label: 'Email', type: 'email', required: true },
        { name: 'phone', label: 'Phone', type: 'tel' }, { name: 'role', label: 'Role', type: 'select', options: ROLES, value: 'waiter' },
        { name: 'password', label: 'Temporary password', type: 'password', required: true, full: true, help: '8+ characters with a letter and a number' }],
      onSubmit: async (v) => { await api('/users', { method: 'POST', body: v }); toast('User created', 'success'); load(); },
    }),
    edit: (el) => {
      const u = list.find((x) => x.id === Number(el.dataset.id));
      formModal({
        title: `Edit ${u.name}`, values: u, fields: [
          { name: 'name', label: 'Full name', required: true }, { name: 'phone', label: 'Phone', type: 'tel' },
          { name: 'role', label: 'Role', type: 'select', options: ROLES }, { name: 'is_active', label: 'Account active', type: 'checkbox' },
          { name: 'password', label: 'Reset password (optional)', type: 'password', full: true }],
        onSubmit: async (v) => {
          if (!v.password) delete v.password;
          if (!v.phone) delete v.phone;
          await api(`/users/${u.id}`, { method: 'PATCH', body: v }); toast('User updated', 'success'); load();
        },
      });
    },
    del: async (el) => {
      const u = list.find((x) => x.id === Number(el.dataset.id));
      if (!(await confirmDialog(`Delete ${u.name}? Accounts with order history are deactivated instead.`, { danger: true, okLabel: 'Delete' }))) return;
      try { const r = await api(`/users/${u.id}`, { method: 'DELETE' }); toast(r.message); load(); } catch (err) { errorToast(err); }
    },
  });
  let t;
  $('#q', page).addEventListener('input', (e) => { clearTimeout(t); t = setTimeout(() => { state.q = e.target.value; state.page = 1; load(); }, 300); });
  $('#role', page).addEventListener('change', (e) => { state.role = e.target.value; state.page = 1; load(); });
  await load();
}

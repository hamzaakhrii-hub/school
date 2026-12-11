import { api, session } from '../api.js';
import { $, field, h, mount, readForm, showErrors, toast } from '../ui.js';

export default async function profile(page) {
  const { user } = await api('/auth/me');
  const info = [{ name: 'name', label: 'Full name', required: true, full: true }, { name: 'phone', label: 'Phone', type: 'tel', full: true }];
  const pwd = [
    { name: 'current_password', label: 'Current password', type: 'password', required: true, full: true, autocomplete: 'current-password' },
    { name: 'new_password', label: 'New password', type: 'password', required: true, full: true, autocomplete: 'new-password', help: '8+ characters with a letter and a number' },
  ];
  mount(page, h`<div class="page-head"><div><h1>My profile</h1><p>${user.email} · <span style="text-transform:capitalize">${user.role}</span></p></div></div>
    <div class="grid g2"><div class="card card-pad"><h2 style="margin-bottom:14px">Details</h2><form id="a" novalidate><div class="form-grid">${info.map((f) => field(f, user[f.name]))}</div>
      <button class="btn primary">Save details</button></form></div>
    <div class="card card-pad"><h2 style="margin-bottom:14px">Change password</h2><form id="b" novalidate><div class="form-grid">${pwd.map((f) => field(f))}</div>
      <button class="btn primary">Update password</button></form></div></div>`);
  $('#a', page).addEventListener('submit', async (e) => {
    e.preventDefault();
    const v = readForm(e.target, info); if (!v.phone) delete v.phone;
    try { const r = await api('/auth/me', { method: 'PATCH', body: v }); session.setUser(r.user); toast('Profile saved', 'success'); }
    catch (err) { showErrors(e.target, err); }
  });
  $('#b', page).addEventListener('submit', async (e) => {
    e.preventDefault();
    try { await api('/auth/change-password', { method: 'POST', body: readForm(e.target, pwd) }); e.target.reset(); toast('Password updated', 'success'); }
    catch (err) { showErrors(e.target, err); }
  });
}

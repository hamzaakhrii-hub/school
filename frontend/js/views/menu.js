import { api } from '../api.js';
import { thumb } from './_builder.js';
import { $, badge, confirmDialog, emptyRow, errorToast, formModal, h, money, mount, onAction, toast } from '../ui.js';

export default async function menu(page, { user }) {
  const isMgr = ['admin', 'manager'].includes(user.role);
  let categories = [], items = [], ingredients = [];
  const state = { cat: '' };
  mount(page, h`<div class="page-head"><div><h1>Menu</h1><p>${isMgr ? 'Dishes, prices, recipes and categories.' : 'Mark dishes unavailable when the kitchen runs out.'}</p></div>
    <div class="actions">${isMgr ? h`<button class="btn" data-action="cats">Categories</button><button class="btn primary" data-action="new">Add dish</button>` : ''}</div></div>
    <div class="toolbar"><select id="cat" aria-label="Category"></select><input type="search" id="q" placeholder="Search dishes" aria-label="Search"></div>
    <div class="card"><div class="table-wrap"><table class="data"><thead><tr><th>Dish</th><th>Category</th><th class="right">Price</th><th>Rating</th><th>Available</th><th></th></tr></thead>
    <tbody id="rows"></tbody></table></div></div>`);

  const itemFields = () => [
    { name: 'name', label: 'Name', required: true, maxlength: 80 },
    { name: 'category_id', label: 'Category', type: 'select', options: categories.map((c) => [c.id, c.name]) },
    { name: 'price', label: 'Price (Rs)', type: 'number', min: 0, step: '1', required: true },
    { name: 'prep_minutes', label: 'Prep time (min)', type: 'number', min: 1, max: 240, value: 15 },
    { name: 'spice_level', label: 'Spice level', type: 'select', options: [[0, 'None'], [1, 'Mild'], [2, 'Medium'], [3, 'Hot']] },
    { name: 'image_url', label: 'Image URL (optional)', type: 'url', placeholder: 'https://…' },
    { name: 'description', label: 'Description', type: 'textarea', full: true, maxlength: 500 },
    { name: 'is_veg', label: 'Vegetarian', type: 'checkbox' },
    { name: 'is_available', label: 'Available to order', type: 'checkbox', value: true },
  ];

  const recipeEditor = (recipe = []) => {
    const box = document.createElement('div');
    box.innerHTML = '<h3 style="margin:6px 0 4px">Recipe (per portion)</h3><p class="small muted" style="margin:0 0 8px">Used for automatic stock deduction and AI purchase planning.</p><div class="lines"></div><button type="button" class="btn sm" data-add>+ Ingredient</button>';
    const lines = box.querySelector('.lines');
    const addLine = (l = {}) => {
      const row = document.createElement('div');
      row.className = 'actions'; row.style.marginBottom = '6px';
      mount(row, h`<select data-ing aria-label="Ingredient" style="flex:2">${ingredients.map((i) => h`<option value="${i.id}" ${i.id === l.ingredient_id ? 'selected' : ''}>${i.name} (${i.unit})</option>`)}</select>
        <input data-qty type="number" min="0" step="0.001" value="${l.quantity ?? ''}" placeholder="Qty" aria-label="Quantity" style="flex:1">
        <button type="button" class="btn sm danger" data-del aria-label="Remove">×</button>`);
      lines.appendChild(row);
    };
    recipe.forEach(addLine);
    box.addEventListener('click', (e) => {
      if (e.target.closest('[data-add]')) addLine();
      if (e.target.closest('[data-del]')) e.target.closest('.actions').remove();
    });
    box.read = () => [...lines.children].map((r) => ({ ingredient_id: Number(r.querySelector('[data-ing]').value), quantity: Number(r.querySelector('[data-qty]').value) }))
      .filter((l) => l.quantity > 0);
    return box;
  };

  const draw = () => {
    const q = $('#q', page).value.toLowerCase();
    const list = items.filter((i) => (!state.cat || String(i.category_id) === state.cat) && (!q || i.name.toLowerCase().includes(q)));
    mount($('#rows', page), list.length ? list.map((i) => h`<tr>
      <td><div class="dish-row">${thumb(i)}<div><b>${i.name}</b><div class="small muted">${i.description || ''}</div></div></div></td><td>${i.category_name}</td>
      <td class="right num">${money(i.price)}</td><td>${i.avg_rating ? `★ ${i.avg_rating}` : '—'}</td>
      <td><label><input type="checkbox" data-action="avail" data-id="${i.id}" ${i.is_available ? 'checked' : ''}>${i.is_available ? 'Yes' : 'No'}</label></td>
      <td class="right nowrap">${isMgr ? h`<button class="btn sm" data-action="edit" data-id="${i.id}">Edit</button>
        <button class="btn sm danger" data-action="del" data-id="${i.id}">Remove</button>` : ''}</td></tr>`) : emptyRow(6, 'No dishes found.'));
  };
  const load = async () => {
    [{ items: categories }, { items }] = await Promise.all([api('/categories'), api('/menu')]);
    mount($('#cat', page), h`<option value="">All categories</option>${categories.map((c) => h`<option value="${c.id}" ${String(c.id) === state.cat ? 'selected' : ''}>${c.name}</option>`)}`);
    draw();
  };
  if (isMgr) ingredients = (await api('/inventory')).items;

  const openItem = async (id) => {
    const item = id ? await api(`/menu/${id}`) : { is_available: true, category_id: categories[0]?.id };
    const editor = recipeEditor(item.recipe || []);
    formModal({
      title: id ? `Edit ${item.name}` : 'Add dish', fields: itemFields(), values: item, wide: true, extra: editor,
      onSubmit: async (v) => {
        const body = { ...v, category_id: Number(v.category_id), spice_level: Number(v.spice_level), recipe: editor.read(), image_url: v.image_url || null };
        await api(id ? `/menu/${id}` : '/menu', { method: id ? 'PATCH' : 'POST', body });
        toast(id ? 'Dish updated' : 'Dish added', 'success'); load();
      },
    });
  };

  onAction(page, {
    new: () => openItem(null).catch(errorToast),
    edit: (el) => openItem(Number(el.dataset.id)).catch(errorToast),
    del: async (el) => {
      const it = items.find((i) => i.id === Number(el.dataset.id));
      if (!(await confirmDialog(`Remove ${it.name} from the menu? Past orders are kept.`, { danger: true, okLabel: 'Remove' }))) return;
      try { await api(`/menu/${it.id}`, { method: 'DELETE' }); toast('Dish removed'); load(); } catch (err) { errorToast(err); }
    },
    cats: () => {
      const fields = [{ name: 'name', label: 'Name', required: true, maxlength: 60 }, { name: 'sort_order', label: 'Sort order', type: 'number', min: 0, value: categories.length },
        { name: 'description', label: 'Description', full: true, maxlength: 300 }];
      const list = document.createElement('div');
      mount(list, h`<table class="data" style="margin-top:8px"><tbody>${categories.map((c) => h`<tr><td>${c.name} ${c.is_active ? '' : badge('inactive')}</td><td class="right small muted">${c.item_count} dishes</td>
        <td class="right"><button type="button" class="btn sm danger" data-cdel="${c.id}">Delete</button></td></tr>`)}</tbody></table>`);
      const m = formModal({ title: 'Categories — add new', fields, extra: list, submitLabel: 'Add category',
        onSubmit: async (v) => { await api('/categories', { method: 'POST', body: v }); toast('Category added', 'success'); load(); } });
      list.addEventListener('click', async (e) => {
        const b = e.target.closest('[data-cdel]'); if (!b) return;
        try { const r = await api(`/categories/${b.dataset.cdel}`, { method: 'DELETE' }); toast(r.message); m.close(); load(); } catch (err) { errorToast(err); }
      });
    },
  });
  page.addEventListener('change', async (e) => {
    if (e.target.id === 'cat') { state.cat = e.target.value; draw(); }
    if (e.target.dataset.action === 'avail') {
      try { await api(`/menu/${e.target.dataset.id}`, { method: 'PATCH', body: { is_available: e.target.checked } }); toast('Availability updated', 'success'); load(); }
      catch (err) { errorToast(err); e.target.checked = !e.target.checked; }
    }
  });
  $('#q', page).addEventListener('input', draw);
  await load();
}

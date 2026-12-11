import { api } from '../api.js';
import { field, h, mount, readForm, showErrors, toast } from '../ui.js';
import { orderBuilder } from './_builder.js';
import { openOrder } from './orders.js';

export default async function pos(page, { params }) {
  const { items: tables } = await api('/tables');
  const preTable = params.get('table') || '';
  mount(page, h`<div class="page-head"><div><h1>New order</h1><p>Build the order and send it straight to the kitchen display.</p></div></div><div id="b"></div>`);
  const fields = (type) => [
    { name: 'order_type', label: 'Order type', type: 'select', options: [['dine_in', 'Dine-in'], ['takeaway', 'Takeaway'], ['delivery', 'Delivery']], value: type },
    ...(type === 'dine_in' ? [{ name: 'table_id', label: 'Table', type: 'select', empty: 'Choose table…', value: preTable,
      options: tables.map((t) => [t.id, `Table ${t.number} · ${t.capacity} seats · ${t.status}`]) }] : []),
    ...(type === 'delivery' ? [{ name: 'delivery_address', label: 'Delivery address', full: true, maxlength: 300 }] : []),
    { name: 'notes', label: 'Kitchen notes', full: true, maxlength: 300, placeholder: 'e.g. less spicy' },
  ];
  let type = 'dine_in';
  const drawHeader = (form) => {
    mount(form, h`<div class="form-grid">${fields(type).map((f) => field(f))}</div>`);
    form.order_type.addEventListener('change', (e) => { type = e.target.value; drawHeader(form); });
  };
  await orderBuilder(page.querySelector('#b'), {
    mode: 'pos',
    headerFields: drawHeader,
    onSubmit: async (items, form) => {
      const values = readForm(form, fields(type));
      const body = { ...values, items };
      if (body.table_id) body.table_id = Number(body.table_id);
      try {
        const order = await api('/orders', { method: 'POST', body });
        toast(`Order ${order.order_number} sent to kitchen`, 'success');
        openOrder(order.id);
      } catch (err) { showErrors(form, err); throw err; }
    },
  });
}

import { api } from '../api.js';
import { field, h, mount, readForm, showErrors, sized, srcset, toast } from '../ui.js';
import { orderBuilder } from './_builder.js';
import { openOrder } from './orders.js';

export default async function shop(page, { user }) {
  const pub = await api('/reviews/public').catch(() => ({ stats: {} }));
  const site = await api('/site').catch(() => null);
  mount(page, h`<div class="hero photo-hero" style="margin-bottom:18px">${site ? h`<img class="hero-bg" src="${sized(site.photos.hero, 960)}" srcset="${srcset(site.photos.hero, [960, 1280, 1920])}" sizes="(max-width: 900px) 100vw, 80vw" alt="" data-glyph="">` : ''}<div><h1>Hungry, ${user.name.split(' ')[0]}?</h1>
    <p>Order takeaway or delivery from the Lazeez kitchen. Suggestions below are personalised from your past orders.</p></div>
    ${pub.stats?.count ? h`<div><span class="stars">★</span> <b style="color:#fff">${Number(pub.stats.average).toFixed(1)}</b> <span class="small">from ${pub.stats.count} guest reviews</span></div>` : ''}</div>
    <div id="b"></div>`);
  let type = 'takeaway';
  const fields = () => [
    { name: 'order_type', label: 'How would you like it?', type: 'select', options: [['takeaway', 'Takeaway (pick up)'], ['delivery', 'Delivery']], value: type, full: true },
    ...(type === 'delivery' ? [{ name: 'delivery_address', label: 'Delivery address', full: true, required: true, maxlength: 300 }] : []),
    { name: 'notes', label: 'Notes for the kitchen', full: true, maxlength: 300 },
  ];
  const drawHeader = (form) => {
    mount(form, h`<div class="form-grid">${fields().map((f) => field(f))}</div>`);
    form.order_type.addEventListener('change', (e) => { type = e.target.value; drawHeader(form); });
  };
  await orderBuilder(page.querySelector('#b'), {
    mode: 'shop', personal: true, headerFields: drawHeader,
    onSubmit: async (items, form) => {
      try {
        const order = await api('/orders', { method: 'POST', body: { ...readForm(form, fields()), items } });
        toast(`Order ${order.order_number} placed! Track it under My Orders.`, 'success');
        openOrder(order.id);
      } catch (err) { showErrors(form, err); throw err; }
    },
  });
}

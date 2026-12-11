import { api, session } from '../api.js';
import { barChart, hbars, heatmap, lineChart } from '../charts.js';
import { $, errorToast, h, label, money, mount, num, pct, segmented } from '../ui.js';

export default async function analytics(page) {
  let days = 30;
  mount(page, h`<div class="page-head"><div><h1>Analytics</h1><p>Paid orders only · compare periods, find peaks and best sellers.</p></div>
    <div class="actions"><span id="period"></span><button class="btn" id="export">Export CSV</button></div></div><div id="body"></div>`);
  $('#period', page).appendChild(segmented([[7, '7 days'], [30, '30 days'], [90, '90 days']], days, (v) => { days = Number(v); load().catch(errorToast); }));
  $('#export', page).addEventListener('click', async () => {
    try {
      const res = await fetch(`/api/analytics/export?days=${days}`, { headers: { Authorization: `Bearer ${session.token}` } });
      if (!res.ok) throw new Error('Export failed');
      const url = URL.createObjectURL(await res.blob());
      const a = Object.assign(document.createElement('a'), { href: url, download: `restolux-orders-${days}d.csv` });
      document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url);
    } catch (err) { errorToast(err); }
  });

  const load = async () => {
    const [s, sales, top, cats, peak, types, staff] = await Promise.all([
      api(`/analytics/summary?days=${days}`), api(`/analytics/sales?days=${days}`), api(`/analytics/top-items?days=${days}&limit=10`),
      api(`/analytics/categories?days=${days}`), api(`/analytics/peak-hours?days=${days}`), api(`/analytics/order-types?days=${days}`),
      api(`/analytics/staff?days=${days}`),
    ]);
    const totalRev = types.items.reduce((a, b) => a + b.revenue, 0) || 1;
    mount($('#body', page), h`
      <div class="grid g4">
        <div class="card kpi"><div class="label">Revenue</div><div class="value">${money(s.revenue)}</div><div class="delta ${s.revenue_change_pct >= 0 ? 'up' : 'down'}">${pct(s.revenue_change_pct)} vs prior ${days}d</div></div>
        <div class="card kpi"><div class="label">Orders</div><div class="value">${num(s.orders)}</div><div class="delta ${s.orders_change_pct >= 0 ? 'up' : 'down'}">${pct(s.orders_change_pct)}</div></div>
        <div class="card kpi"><div class="label">Avg order value</div><div class="value">${money(s.avg_order_value)}</div><div class="delta ${s.aov_change_pct >= 0 ? 'up' : 'down'}">${pct(s.aov_change_pct)}</div></div>
        <div class="card kpi"><div class="label">Customers ordering</div><div class="value">${num(s.unique_customers)}</div><div class="delta">registered accounts</div></div>
      </div>
      <div class="card" style="margin-top:16px"><div class="card-head"><div><h2>Revenue trend</h2><p>Daily paid revenue</p></div></div><div class="card-body"><div id="rev"></div></div></div>
      <div class="grid g2" style="margin-top:16px">
        <div class="card"><div class="card-head"><div><h2>Top dishes</h2><p>Portions sold</p></div></div><div class="card-body"><div id="top"></div></div></div>
        <div class="card"><div class="card-head"><div><h2>Revenue by category</h2></div></div><div class="card-body"><div id="cats"></div></div></div>
      </div>
      <div class="grid g2" style="margin-top:16px">
        <div class="card"><div class="card-head"><div><h2>Peak hours</h2><p>Orders by weekday and hour</p></div></div><div class="card-body"><div id="heat"></div></div></div>
        <div class="card"><div class="card-head"><div><h2>Channels & payments</h2></div></div><div class="card-body">
          <table class="data"><thead><tr><th>Channel</th><th class="right">Orders</th><th class="right">Revenue</th><th class="right">Share</th></tr></thead><tbody>
          ${types.items.map((t) => h`<tr><td>${label(t.type)}</td><td class="right num">${num(t.orders)}</td><td class="right num">${money(t.revenue)}</td><td class="right num">${Math.round(t.revenue / totalRev * 100)}%</td></tr>`)}</tbody></table>
          <table class="data" style="margin-top:14px"><thead><tr><th>Payment</th><th class="right">Orders</th><th class="right">Revenue</th></tr></thead><tbody>
          ${types.payment_methods.map((t) => h`<tr><td>${label(t.method)}</td><td class="right num">${num(t.orders)}</td><td class="right num">${money(t.revenue)}</td></tr>`)}</tbody></table>
        </div></div>
      </div>
      <div class="grid g2" style="margin-top:16px">
        <div class="card"><div class="card-head"><div><h2>Orders per day</h2></div></div><div class="card-body"><div id="ord"></div></div></div>
        <div class="card"><div class="card-head"><div><h2>Waiter performance</h2><p>Dine-in orders handled</p></div></div><div class="card-body">
          <table class="data"><thead><tr><th>Waiter</th><th class="right">Orders</th><th class="right">Revenue</th><th class="right">Avg ticket</th></tr></thead><tbody>
          ${staff.items.map((w) => h`<tr><td>${w.name}</td><td class="right num">${num(w.orders)}</td><td class="right num">${money(w.revenue)}</td><td class="right num">${money(w.avg_order_value)}</td></tr>`)}</tbody></table></div></div>
      </div>`);
    const labels = sales.series.map((d) => new Date(`${d.date}T00:00`).toLocaleDateString('en-PK', { day: 'numeric', month: 'short' }));
    lineChart($('#rev', page), { labels, series: [{ name: 'Revenue', values: sales.series.map((d) => d.revenue) }], tipFmt: (v) => money(v), height: 260 });
    barChart($('#ord', page), { labels, values: sales.series.map((d) => d.orders), tipFmt: (v) => `${v} orders` });
    hbars($('#top', page), top.items.map((i) => ({ name: i.name, value: i.quantity, display: num(i.quantity) })));
    hbars($('#cats', page), cats.items.map((c) => ({ name: c.name, value: c.revenue, display: money(c.revenue) })));
    heatmap($('#heat', page), peak.cells);
  };
  await load();
}

import { api } from '../api.js';
import { barChart, hbars, lineChart } from '../charts.js';
import { $, badge, day, h, money, mount, num, pct } from '../ui.js';

export const insightList = (items) => items.length
  ? h`${items.map((i) => h`<div class="insight ${i.level}"><div class="dot">${{ info: 'i', danger: '!', warning: '!', success: '✓' }[i.level] || 'i'}</div>
      <div><b>${i.title}</b><p>${i.text}</p></div></div>`)}`
  : h`<p class="muted">No insights yet — more data is needed.</p>`;

const delta = (v, invert = false) => {
  if (v === null || v === undefined) return h`<div class="delta">No previous data</div>`;
  const good = invert ? v < 0 : v > 0;
  return h`<div class="delta ${good ? 'up' : 'down'}">${v > 0 ? '▲' : '▼'} ${pct(v)} vs previous 30 days</div>`;
};

export default async function dashboard(page, { user }) {
  const [s, sales, top, insights, plan, res] = await Promise.all([
    api('/analytics/summary?days=30'), api('/analytics/sales?days=30'), api('/analytics/top-items?days=30&limit=6'),
    api('/ai/insights'), api('/ai/inventory-plan'), api('/reservations?upcoming=1&per_page=5'),
  ]);
  const live = s.live_orders;
  mount(page, h`
    <div class="page-head"><div><h1>Good ${new Date().getHours() < 12 ? 'morning' : new Date().getHours() < 17 ? 'afternoon' : 'evening'}, ${user.name.split(' ')[0]}</h1>
      <p>Here is how the restaurant did over the last 30 full days, plus what is happening right now.</p></div>
      <div class="actions"><a class="btn" href="#/analytics">Full analytics</a><a class="btn primary" href="#/pos">New order</a></div></div>
    <div class="grid g4">
      <div class="card kpi"><div class="label">Revenue (30d)</div><div class="value">${money(s.revenue)}</div>${delta(s.revenue_change_pct)}</div>
      <div class="card kpi"><div class="label">Paid orders</div><div class="value">${num(s.orders)}</div>${delta(s.orders_change_pct)}</div>
      <div class="card kpi"><div class="label">Avg order value</div><div class="value">${money(s.avg_order_value)}</div>${delta(s.aov_change_pct)}</div>
      <div class="card kpi"><div class="label">Guest rating</div><div class="value">${s.avg_rating ?? '—'} <span class="small muted">/ 5</span></div>
        <div class="delta">${s.sentiment.positive || 0} positive · ${s.sentiment.negative || 0} negative reviews</div></div>
    </div>
    <div class="grid g-2-1" style="margin-top:16px">
      <div class="card"><div class="card-head"><div><h2>Daily revenue</h2><p>Paid orders, last 30 full days</p></div></div>
        <div class="card-body"><div id="rev"></div></div></div>
      <div class="card"><div class="card-head"><div><h2><span class="ai-tag">✦ AI</span> Smart insights</h2><p>From forecasting, sentiment and segmentation models</p></div></div>
        <div class="card-body">${insightList(insights.items)}</div></div>
    </div>
    <div class="grid g3" style="margin-top:16px">
      <div class="card"><div class="card-head"><h2>Right now</h2><a class="btn sm" href="#/kitchen">Kitchen</a></div><div class="card-body">
        <div class="metric-row"><div><span>Today orders</span><b>${s.today.orders}</b></div><div><span>Today revenue</span><b>${money(s.today.revenue)}</b></div></div>
        <div class="metric-row"><div><span>Pending</span><b>${live.pending}</b></div><div><span>Preparing</span><b>${live.preparing}</b></div>
          <div><span>Ready</span><b>${live.ready}</b></div><div><span>Served</span><b>${live.served}</b></div></div>
        <div class="metric-row"><div><span>Tables occupied</span><b>${s.tables.occupied || 0} / ${s.tables.total}</b></div>
          <div><span>Bookings today</span><b>${s.upcoming_reservations}</b></div></div></div></div>
      <div class="card"><div class="card-head"><div><h2>Best sellers</h2><p>Portions sold, 30 days</p></div></div><div class="card-body"><div id="top"></div></div></div>
      <div class="card"><div class="card-head"><div><h2>Stock at risk</h2><p>AI forecast of days of cover</p></div><a class="btn sm" href="#/inventory">Inventory</a></div>
        <div class="card-body"><table class="data"><tbody>${plan.items.filter((p) => p.risk !== 'ok').slice(0, 6).map((p) => h`<tr>
          <td>${p.name}</td><td class="num">${p.days_of_cover ?? '—'} days</td><td>${badge(p.risk)}</td></tr>`)}</tbody></table></div></div>
    </div>
    <div class="grid g2" style="margin-top:16px">
      <div class="card"><div class="card-head"><div><h2>Orders per day</h2><p>Paid orders, last 30 days</p></div></div><div class="card-body"><div id="ord"></div></div></div>
      <div class="card"><div class="card-head"><h2>Upcoming reservations</h2><a class="btn sm" href="#/reservations">All</a></div>
        <div class="card-body"><table class="data"><tbody>${res.items.length ? res.items.map((r) => h`<tr>
          <td><b>${r.customer_name}</b><div class="small muted">${r.party_size} guests · Table ${r.table_number ?? '—'}</div></td>
          <td class="nowrap">${r.reserved_for}</td><td>${badge(r.status)}</td></tr>`) : h`<tr><td class="empty">No upcoming bookings</td></tr>`}</tbody></table></div></div>
    </div>`);
  const labels = sales.series.map((d) => day(d.date));
  lineChart($('#rev'), { labels, height: 330, series: [{ name: 'Revenue', values: sales.series.map((d) => d.revenue) }], tipFmt: (v) => money(v) });
  barChart($('#ord'), { labels, values: sales.series.map((d) => d.orders), tipFmt: (v) => `${v} orders` });
  hbars($('#top'), top.items.map((i) => ({ name: i.name, value: i.quantity, display: num(i.quantity) })));
}

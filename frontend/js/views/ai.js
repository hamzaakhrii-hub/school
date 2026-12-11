import { api } from '../api.js';
import { hbars, lineChart } from '../charts.js';
import { $, badge, errorToast, h, money, mount, num, segmented } from '../ui.js';
import { insightList } from './dashboard.js';

export default async function ai(page) {
  let tab = 'forecast';
  mount(page, h`<div class="page-head"><div><h1><span class="ai-tag" style="font-size:13px">✦</span> AI Insights</h1>
    <p>Four machine-learning models trained on this restaurant's own data, retrained automatically as new orders arrive.</p></div></div>
    <div class="toolbar"><span id="tabs"></span></div><div id="body"></div>`);
  $('#tabs', page).appendChild(segmented([['forecast', 'Demand forecast'], ['segments', 'Customer segments'], ['basket', 'Menu pairings'], ['sentiment', 'Review sentiment'], ['insights', 'Insights']],
    tab, (v) => { tab = v; draw().catch(errorToast); }));
  const body = () => $('#body', page);

  const metric = (k, v) => h`<div><span>${k}</span><b>${v}</b></div>`;

  const views = {
    async forecast() {
      const fc = await api('/ai/forecast?days=7');
      if (!fc.ready) { mount(body(), h`<div class="card card-pad">${fc.message}</div>`); return; }
      const m = fc.metrics;
      mount(body(), h`<div class="card"><div class="card-head"><div><h2>Revenue: last 4 weeks and next 7 days</h2><p>Generated ${fc.generated_at}. Net sales before tax; forecast = predicted portions × menu price.</p></div></div>
        <div class="card-body"><div id="fc"></div>
        <div class="metric-row">${metric('Model', 'Gradient boosting')}${metric('Hold-out MAE', `${m.mae} portions/day`)}${metric('Baseline MAE', m.baseline_mae)}
          ${metric('Better than baseline', `${m.improvement_vs_baseline_pct}%`)}${metric('WAPE', `${m.wape_pct}%`)}${metric('Training rows', num(m.training_rows))}</div>
        <p class="small muted">Evaluated on the most recent ${m.holdout_days} days, compared with a seasonal-naive baseline (same weekday last week).</p></div></div>
        <div class="card" style="margin-top:16px"><div class="card-head"><div><h2>Dish forecast, next 7 days</h2></div></div>
        <div class="card-body table-wrap"><table class="data"><thead><tr><th>Dish</th>${fc.daily_totals.map((d) => h`<th class="right">${new Date(`${d.date}T00:00`).toLocaleDateString('en-PK', { weekday: 'short' })}</th>`)}
          <th class="right">Total</th><th class="right">Last 7d</th><th class="right">Trend</th><th class="right">Revenue</th></tr></thead><tbody>
          ${fc.items.map((i) => h`<tr><td><b>${i.name}</b></td>${i.forecast.map((f) => h`<td class="right num">${Math.round(f.qty)}</td>`)}
            <td class="right num"><b>${Math.round(i.forecast_total)}</b></td><td class="right num">${Math.round(i.last_7_days)}</td>
            <td class="right num" style="color:${(i.trend_pct || 0) >= 0 ? 'var(--good)' : 'var(--bad)'}">${i.trend_pct === null ? '—' : `${i.trend_pct > 0 ? '+' : ''}${i.trend_pct}%`}</td>
            <td class="right num">${money(i.expected_revenue)}</td></tr>`)}</tbody></table></div></div>`);
      const hist = fc.history, fut = fc.daily_totals;
      const labels = [...hist, ...fut].map((d) => new Date(`${d.date}T00:00`).toLocaleDateString('en-PK', { day: 'numeric', month: 'short' }));
      lineChart($('#fc', page), {
        labels, height: 260, tipFmt: (v) => money(v),
        series: [
          { name: 'Actual', values: [...hist.map((d) => d.revenue), ...fut.map(() => null)] },
          { name: 'Forecast', values: [...hist.map((d, i) => (i === hist.length - 1 ? d.revenue : null)), ...fut.map((d) => d.revenue)], color: 'var(--series-2)', dashed: true },
        ],
      });
    },
    async segments() {
      const s = await api('/ai/segments');
      if (!s.ready) { mount(body(), h`<div class="card card-pad">${s.message}</div>`); return; }
      mount(body(), h`<p class="muted small">${s.model} · silhouette score ${s.silhouette} (higher means better-separated groups).</p>
        <div class="grid g4">${s.segments.map((g) => h`<div class="card card-pad"><h3>${g.segment}</h3><p class="small muted" style="margin:2px 0 10px">${g.description}</p>
          <div class="metric-row">${metric('Customers', g.customers)}${metric('Revenue share', `${g.revenue_share_pct}%`)}</div>
          <div class="metric-row">${metric('Avg orders', g.avg_orders)}${metric('Avg spend', money(g.avg_spend))}${metric('Last order', `${g.avg_recency_days}d ago`)}</div>
          <p class="small" style="margin-bottom:0"><b>Next step:</b> ${g.suggested_action}</p></div>`)}</div>
        <div class="card" style="margin-top:16px"><div class="card-head"><h2>Customers</h2></div><div class="card-body table-wrap"><table class="data">
          <thead><tr><th>Customer</th><th>Segment</th><th class="right">Orders</th><th class="right">Spend</th><th class="right">Days since last order</th></tr></thead><tbody>
          ${s.customers.map((c) => h`<tr><td><b>${c.name}</b><div class="small muted">${c.email}</div></td><td>${badge(c.segment === 'At Risk' ? 'negative' : c.segment === 'Champions' ? 'positive' : 'neutral', c.segment)}</td>
            <td class="right num">${c.orders}</td><td class="right num">${money(c.spend)}</td><td class="right num">${c.recency_days}</td></tr>`)}</tbody></table></div></div>`);
    },
    async basket() {
      const r = await api('/ai/associations');
      mount(body(), h`<div class="card"><div class="card-head"><div><h2>Dishes ordered together</h2>
        <p>Association rules mined from ${num(r.baskets)} orders. Lift above 1 means the pair appears together more than chance; these also power the in-cart suggestions.</p></div></div>
        <div class="card-body table-wrap"><table class="data"><thead><tr><th>If a guest orders</th><th>They also order</th><th class="right">Confidence</th><th class="right">Lift</th><th class="right">Support</th><th class="right">Orders</th></tr></thead><tbody>
        ${r.rules.map((x) => h`<tr><td><b>${x.if_item}</b></td><td>${x.then_item}</td><td class="right num">${Math.round(x.confidence * 100)}%</td>
          <td class="right num">${x.lift}</td><td class="right num">${(x.support * 100).toFixed(1)}%</td><td class="right num">${num(x.orders)}</td></tr>`)}</tbody></table></div></div>`);
    },
    async sentiment() {
      const s = await api('/ai/sentiment/summary');
      mount(body(), h`<div class="grid g2"><div class="card"><div class="card-head"><div><h2>Model</h2></div></div><div class="card-body">
          <p>${s.model.model}</p><div class="metric-row">${metric('Training examples', s.model.training_examples)}${metric('5-fold CV accuracy', `${Math.round(s.model.cv_accuracy * 100)}% ± ${Math.round(s.model.cv_accuracy_std * 100)}`)}
          ${metric('Agrees with star rating', s.rating_agreement_pct === null ? '—' : `${s.rating_agreement_pct}%`)}</div>
          <p class="small muted">Understands English and Roman Urdu ("khana bohat acha tha"). Each aspect is scored on the clause that mentions it.</p></div></div>
        <div class="card"><div class="card-head"><div><h2>Aspects, last 90 days</h2><p>Share of mentions that were negative</p></div></div><div class="card-body"><div id="asp"></div></div></div></div>
        <div class="card" style="margin-top:16px"><div class="card-head"><div><h2>Weekly positivity index</h2><p>Model polarity rescaled: 0 = all negative, 50 = neutral, 100 = all positive</p></div></div><div class="card-body"><div id="wk"></div></div></div>`);
      hbars($('#asp', page), s.aspects.map((a) => {
        const total = a.positive + a.neutral + a.negative || 1;
        return { name: a.aspect[0].toUpperCase() + a.aspect.slice(1), value: a.negative / total * 100, display: `${Math.round(a.negative / total * 100)}% of ${total}` };
      }), { color: 'var(--series-2)' });
      lineChart($('#wk', page), { labels: s.weekly.map((w) => w.week_start), series: [{ name: 'Positivity', values: s.weekly.map((w) => Math.round((w.avg_score + 1) * 50)) }],
        tipFmt: (v) => `${v} / 100`, height: 200 });
    },
    async insights() {
      const r = await api('/ai/insights');
      mount(body(), h`<div class="card"><div class="card-body">${insightList(r.items)}</div></div>`);
    },
  };
  const draw = async () => { mount(body(), h`<p class="muted">Running models…</p>`); await views[tab](); };
  await draw();
}

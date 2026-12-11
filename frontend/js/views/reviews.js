import { api, qs } from '../api.js';
import { $, badge, confirmDialog, emptyRow, errorToast, formModal, h, mount, onAction, pager, stars, toast, when } from '../ui.js';

const aspectChips = (aspects) => aspects.map((a) => h`<span class="chip">${a.aspect}: <b style="color:${a.sentiment === 'positive' ? 'var(--good)' : a.sentiment === 'negative' ? 'var(--bad)' : 'var(--warn)'}">${a.sentiment}</b></span>`);

export default async function reviews(page, { user }) {
  const customer = user.role === 'customer';
  const isMgr = ['admin', 'manager'].includes(user.role);
  const state = { page: 1, per_page: 15, sentiment: '', rating: '' };
  mount(page, h`<div class="page-head"><div><h1>${customer ? 'My reviews' : 'Guest reviews'}</h1>
    <p>${customer ? 'Tell us how we did — every review is read by the team.' : 'Each review is scored by the sentiment model, including food, service, price, ambience and delivery aspects.'}</p></div>
    <div class="actions">${customer ? h`<button class="btn primary" data-action="write">Write a review</button>` : ''}</div></div>
    ${customer ? '' : h`<div class="card card-pad" style="margin-bottom:16px"><h3><span class="ai-tag">✦ AI</span> Try the sentiment model</h3>
      <div class="actions" style="margin-top:8px"><input id="probe" placeholder="e.g. Karahi was tasty but service was slow" aria-label="Text to analyse" style="flex:1;min-width:220px">
      <button class="btn" data-action="probe">Analyse</button></div><div id="probe-out" style="margin-top:8px"></div></div>
      <div class="toolbar"><select id="sent" aria-label="Sentiment"><option value="">All sentiment</option><option value="positive">Positive</option><option value="neutral">Neutral</option><option value="negative">Negative</option></select>
      <select id="rating" aria-label="Rating"><option value="">All ratings</option>${[5, 4, 3, 2, 1].map((r) => h`<option value="${r}">${r} stars</option>`)}</select></div>`}
    <div class="card"><div class="table-wrap"><table class="data"><thead><tr><th>Review</th><th>Rating</th><th>Sentiment</th><th>Aspects</th><th>Date</th><th></th></tr></thead>
    <tbody id="rows"></tbody></table></div><div id="pg"></div></div>`);
  let list = [];
  const load = async () => {
    const res = await api(`/reviews${qs({ page: state.page, per_page: state.per_page, sentiment: state.sentiment, rating: state.rating })}`);
    list = res.items;
    mount($('#rows', page), list.length ? list.map((r) => h`<tr>
      <td style="max-width:420px"><div>${r.comment}</div><div class="small muted">${customer ? (r.order_number || '') : `${r.customer_name || 'Guest'}${r.order_number ? ` · ${r.order_number}` : ''}`}</div>
        ${r.staff_reply ? h`<div class="small" style="margin-top:6px;padding:6px 10px;background:var(--surface-2);border-radius:8px"><b>RestoLux:</b> ${r.staff_reply}</div>` : ''}</td>
      <td class="nowrap">${stars(r.rating)}</td><td>${badge(r.sentiment_label || 'neutral')}<div class="small muted num">${r.sentiment_score ?? ''}</div></td>
      <td>${aspectChips(r.aspects)}</td><td class="small nowrap">${when(r.created_at)}</td>
      <td class="right nowrap">${customer ? '' : h`<button class="btn sm" data-action="reply" data-id="${r.id}">Reply</button>`}
        ${isMgr ? h` <button class="btn sm danger" data-action="del" data-id="${r.id}">Delete</button>` : ''}</td></tr>`)
      : emptyRow(6, customer ? 'You have not written any reviews yet.' : 'No reviews match.'));
    $('#pg', page).replaceChildren(pager(state, res.total, load));
  };
  onAction(page, {
    write: async () => {
      const { items } = await api('/orders?status=completed&per_page=50');
      const reviewed = new Set(list.map((r) => r.order_number));
      formModal({
        title: 'Write a review', submitLabel: 'Submit review',
        fields: [
          { name: 'order_id', label: 'Order (optional)', type: 'select', full: true, empty: 'General feedback',
            options: items.filter((o) => !reviewed.has(o.order_number)).map((o) => [o.id, `${o.order_number} · ${when(o.created_at)}`]) },
          { name: 'rating', label: 'Rating', type: 'select', options: [[5, '★★★★★ Excellent'], [4, '★★★★ Good'], [3, '★★★ Okay'], [2, '★★ Poor'], [1, '★ Bad']] },
          { name: 'comment', label: 'Your review', type: 'textarea', full: true, required: true, maxlength: 1000 },
        ],
        onSubmit: async (v) => {
          const body = { rating: Number(v.rating), comment: v.comment };
          if (v.order_id) body.order_id = Number(v.order_id);
          const r = await api('/reviews', { method: 'POST', body });
          toast(`Thank you! Our model read this as ${r.sentiment_label}.`, 'success'); load();
        },
      });
    },
    reply: (el) => {
      const r = list.find((x) => x.id === Number(el.dataset.id));
      formModal({ title: 'Reply to guest', fields: [{ name: 'staff_reply', label: 'Reply', type: 'textarea', full: true, required: true }], values: r,
        onSubmit: async (v) => { await api(`/reviews/${r.id}/reply`, { method: 'PATCH', body: v }); toast('Reply saved', 'success'); load(); } });
    },
    del: async (el) => {
      if (!(await confirmDialog('Delete this review?', { danger: true, okLabel: 'Delete' }))) return;
      try { await api(`/reviews/${el.dataset.id}`, { method: 'DELETE' }); toast('Review deleted'); load(); } catch (err) { errorToast(err); }
    },
    probe: async () => {
      const text = $('#probe', page).value.trim(); if (!text) return;
      try {
        const r = await api('/ai/sentiment', { method: 'POST', body: { text } });
        mount($('#probe-out', page), h`${badge(r.label)} <span class="small muted">confidence ${Math.round(r.confidence * 100)}% · polarity ${r.score}</span> ${aspectChips(r.aspects)}`);
      } catch (err) { errorToast(err); }
    },
  });
  $('#sent', page)?.addEventListener('change', (e) => { state.sentiment = e.target.value; state.page = 1; load(); });
  $('#rating', page)?.addEventListener('change', (e) => { state.rating = e.target.value; state.page = 1; load(); });
  await load();
}

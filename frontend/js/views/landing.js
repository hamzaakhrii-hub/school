// Public website: hero, chef's picks, menu, story, reviews, booking CTA and footer.
import { api, session } from '../api.js';
import { $, $$, dishGlyph, h, initials, modal, money, mount } from '../ui.js';

const GLYPH = { Starters: '🥣', 'BBQ & Karahi': '🍢', Rice: '🍛', 'Fast Food': '🍔', Vegetarian: '🥗', Breads: '🫓', Sides: '🥒', Drinks: '🥤', Desserts: '🍮' };
const I = {
  arrow: h`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg>`,
  leaf: h`<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M5 19c8 0 14-6 14-14-8 0-14 6-14 14zm0 0l7-7"/></svg>`,
  star: h`<svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor"><path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z"/></svg>`,
  flame: h`<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 22c4 0 7-3 7-7 0-5-5-8-5-13-3 2-6 6-6 10-1-1-2-2-2-4-1 2-1 4-1 6 0 5 3 8 7 8z"/></svg>`,
  spark: h`<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 2l2 6 6 2-6 2-2 6-2-6-6-2 6-2z"/></svg>`,
  family: h`<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="8" cy="7" r="3"/><circle cx="17" cy="9" r="2.5"/><path d="M2 21a6 6 0 0 1 12 0M13 21a4.5 4.5 0 0 1 9 0"/></svg>`,
  scooter: h`<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="6" cy="17" r="3"/><circle cx="18" cy="17" r="3"/><path d="M9 17h6l2-7h3M6 14V9h5l2 5"/></svg>`,
  cal: h`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M7 3v4m10-4v4M4 8h16v13H4z"/></svg>`,
};
const squiggle = h`<svg class="squiggle" viewBox="0 0 46 10" fill="none"><path d="M1 6c5-6 9 4 14 0s9-6 14 0 9 4 16-2" stroke="#f07b22" stroke-width="2.5" stroke-linecap="round"/></svg>`;

const img = (src, alt, glyph, cls = '') => (src
  ? h`<img src="${src}" alt="${alt}" loading="lazy" decoding="async" class="${cls}" data-glyph="${glyph || ''}">`
  : h`<span class="glyph">${glyph || '🍽'}</span>`);

function orderHref() {
  const u = session.user;
  if (!u) return '#/register';
  return u.role === 'customer' ? '#/order' : '#/';
}
function bookHref() {
  const u = session.user;
  if (!u) return '#/register';
  return u.role === 'customer' ? '#/my-reservations' : '#/reservations';
}

export default async function landing(root) {
  const [site, { items: menu }, { items: categories }, reviews, popular] = await Promise.all([
    api('/site'), api('/menu?available=1'), api('/categories'),
    api('/reviews/public').catch(() => ({ items: [], stats: {} })),
    api('/ai/recommendations?k=12').catch(() => ({ items: [] })),
  ]);
  const s = site.settings;
  const byId = new Map(menu.map((m) => [m.id, m]));
  const SIDE_CATS = ['Sides', 'Breads', 'Drinks'];
  const picks = (popular.items || []).map((p) => byId.get(p.id)).filter((m) => m && !SIDE_CATS.includes(m.category_name)).slice(0, 3);
  const user = session.user;
  const rating = reviews.stats?.average;

  mount(root, h`<div class="site">
  <header class="snav" id="snav"><div class="wrap">
    <a class="slogo" href="#/home"><img src="/img/logo.svg" alt=""><span><b>RestoLux</b><small>Pakistani Kitchen</small></span></a>
    <nav class="slinks" id="slinks" aria-label="Website">
      <a href="#top" data-scroll="top" class="on">Home</a><a href="#menu" data-scroll="menu">Menu</a>
      <a href="#story" data-scroll="story">Our Story</a><a href="#reviews" data-scroll="reviews">Reviews</a><a href="#visit" data-scroll="visit">Visit</a>
    </nav>
    <div class="acts">
      ${user ? h`<a class="sbtn ghost sm" href="#/">Dashboard</a>` : h`<a class="sbtn ghost sm" href="#/login">Sign in</a>`}
      <a class="sbtn ember sm" href="${orderHref()}">Order Online ${I.arrow}</a>
    </div>
    <button class="sburger" id="sburger" aria-label="Open menu" aria-expanded="false">☰</button>
  </div></header>

  <section class="shero" id="top"><div class="wrap">
    <div>
      <span class="eyebrow reveal">Lahore · Since 2026</span>
      <h1 class="reveal d1">Authentic Pakistani.<br>Made with <em>Passion.</em></h1>
      ${squiggle}
      <p class="lead reveal d2">Charcoal-grilled kebabs, slow-cooked karahi and fragrant biryani — made fresh every day from premium ingredients, served at your table or delivered to your door.</p>
      <div class="ctas reveal d3">
        <a class="sbtn herb" href="#menu" data-scroll="menu">View Menu ${I.arrow}</a>
        <a class="sbtn outline" href="${orderHref()}">Order Online ${I.arrow}</a>
        <a class="sbtn ghost" href="${bookHref()}">${I.cal} Book a Table</a>
      </div>
      <div class="stats reveal d3">
        <div><b>${rating ?? '4.8'}★</b><span>${reviews.stats?.count || 0} guest reviews</span></div>
        <div><b>${site.stats.dishes}+</b><span>dishes on the menu</span></div>
        <div><b>${site.stats.tables}</b><span>tables · family halls</span></div>
      </div>
    </div>
    <div class="plate reveal d2">
      <div class="glow"></div><div class="ring"></div>
      <div class="disc">${img(site.photos.hero, 'Chicken karahi', '🍲')}</div>
      <div class="float-card b"><div class="ic">${I.star}</div><div><b>${rating ?? '4.8'} / 5 rating</b><span>Loved by Lahore</span></div></div>
      <div class="float-card a"><div class="ic">${I.leaf}</div><div><b>Fresh Ingredients</b><span>Sourced daily, made with love</span></div></div>
    </div>
  </div><div class="scroll-cue" aria-hidden="true"></div></section>

  ${site.gallery?.length ? h`<section class="section" id="gallery" style="padding-bottom:40px"><div class="wrap">
    <div class="section-head"><div><span class="eyebrow reveal">Food Gallery</span><h2 class="reveal d1">A feast for every craving</h2></div>
      <p class="reveal d2">From smoky kebabs to dum biryani and crispy fast food, here is a taste of what comes out of our kitchen.</p></div>
    <div class="sgallery">${site.gallery.map((g, i) => h`<figure class="gtile reveal d${(i % 3) + 1} g${i}">
      ${img(g.src, g.title, '🍽')}<figcaption><b>${g.title}</b><span>${g.text}</span></figcaption></figure>`)}</div>
  </div></section>` : ''}

  ${picks.length ? h`<section class="section" id="picks"><div class="wrap">
    <div class="section-head"><div><span class="eyebrow reveal">Chef's Picks</span><h2 class="reveal d1">Our guests' favourites</h2></div>
      <p class="reveal d2">Ranked live by what our guests order most — updated automatically from real orders.</p></div>
    <div class="picks">${picks.map((m, i) => h`<article class="pick reveal d${i + 1}">
      <div>${i === 0 ? h`<span class="tag">Most popular</span>` : h`<span class="tag">${m.category_name}</span>`}
        <h3>${m.name}</h3><div class="price">${money(m.price)}</div><p>${m.description || ''}</p>
        <a class="linkarrow" href="${orderHref()}">Order now ${I.arrow}</a></div>
      <div class="round" data-view="${m.id}" role="button" tabindex="0" aria-label="View ${m.name} photo">${img(m.image_url, m.name, dishGlyph(m))}</div></article>`)}</div>
  </div></section>` : ''}

  <section class="section" id="menu" style="background:var(--s-bg-2)"><div class="wrap">
    <div class="section-head"><div><span class="eyebrow reveal">The Menu</span><h2 class="reveal d1">Something for every craving</h2></div>
      <p class="reveal d2">From the tandoor to the karahi, every dish is cooked to order. Prices include no hidden charges; tax is added at checkout.</p></div>
    <div class="spills reveal" id="spills"></div>
    <div class="sgrid" id="sgrid"></div>
  </div></section>

  <section class="section" id="story"><div class="wrap story">
    <div class="pic reveal">${img(site.photos.story, 'A spread of kebabs, karahi and curry', '🍽')}
      <div class="badge"><b>100%</b><span class="small">fresh, halal ingredients</span></div></div>
    <div>
      <span class="eyebrow reveal">Our Story</span>
      <h2 class="reveal d1" style="font-size:clamp(30px,4vw,44px);line-height:1.1;margin-top:10px">Recipes from home,<br>served with luxury.</h2>${squiggle}
      <p class="reveal d2" style="color:var(--s-ink-2)">RestoLux began with a simple idea: the flavours of a Lahori family kitchen, cooked with care and served in a warm, modern setting. Our cooks still grind spices every morning and fire the tandoor long before the doors open.</p>
      <div class="feats">
        <div class="feat reveal d1"><div class="ic">${I.flame}</div><b>Charcoal & tandoor</b><span>Real fire for smoky kebabs and fresh naan.</span></div>
        <div class="feat reveal d2"><div class="ic">${I.leaf}</div><b>Fresh every day</b><span>Meat, vegetables and dairy bought daily.</span></div>
        <div class="feat reveal d1"><div class="ic">${I.spark}</div><b>Smart ordering</b><span>Order online and get dishes picked for your taste.</span></div>
        <div class="feat reveal d2"><div class="ic">${I.family}</div><b>Family halls</b><span>Private, comfortable seating for every group.</span></div>
      </div>
    </div>
  </div></section>

  ${reviews.items?.length ? h`<section class="section" id="reviews" style="background:var(--s-bg-2)"><div class="wrap">
    <div class="section-head"><div><span class="eyebrow reveal">Reviews</span><h2 class="reveal d1">What our guests say</h2></div>
      ${rating ? h`<p class="reveal d2">Rated <b style="color:var(--s-gold)">${rating} out of 5</b> across ${reviews.stats.count} reviews.</p>` : ''}</div>
    <div class="srev">${reviews.items.slice(0, 6).map((r, i) => h`<div class="rcard reveal d${(i % 3) + 1}">
      <div class="st">${'★'.repeat(r.rating)}${'☆'.repeat(5 - r.rating)}</div><p>${r.comment}</p>
      <div class="who"><i>${initials(r.customer_name)}</i>${r.customer_name}</div></div>`)}</div>
  </div></section>` : ''}

  <section class="section" style="padding-top:70px;padding-bottom:70px"><div class="wrap">
    <div class="sbanner reveal"><div class="l"><div class="ic">${I.scooter}</div><div><h3>Craving something delicious?</h3><p>Order online for pickup or delivery — or book your table in seconds.</p></div></div>
      <div class="r"><a class="sbtn ember" href="${orderHref()}">Order Now ${I.arrow}</a><a class="sbtn ghost" href="${bookHref()}">Book a Table</a></div></div>
  </div></section>

  <footer class="sfoot" id="visit"><div class="wrap">
    <div class="cols">
      <div><a class="slogo" href="#/home"><img src="/img/logo.svg" alt=""><span><b>RestoLux</b><small>Pakistani Kitchen</small></span></a>
        <p style="margin-top:14px;max-width:300px">Authentic Pakistani cuisine with a modern, comfortable dining experience.</p></div>
      <div><h4>Visit us</h4><p>${s.address || 'Lahore, Pakistan'}</p><p>${s.phone || ''}</p></div>
      <div><h4>Hours</h4><p>Every day</p><p>${s.open_hour || 12}:00 – ${(Number(s.close_hour) || 23) > 12 ? `${Number(s.close_hour) - 12}:00 pm` : `${s.close_hour}:00`}</p></div>
      <div><h4>Explore</h4><ul><li><a href="#menu" data-scroll="menu">Menu</a></li><li><a href="${bookHref()}">Reservations</a></li>
        <li><a href="${orderHref()}">Order online</a></li><li><a href="#/login">Staff sign in</a></li></ul></div>
    </div>
    <div class="bottom"><span>© ${new Date().getFullYear()} ${s.restaurant_name || 'RestoLux'}. All rights reserved.</span>
      <button class="credit-btn" id="credits">Photo credits</button></div>
  </div></footer>
  </div>`);

  // ---- menu filter
  let cat = '';
  const drawMenu = () => {
    const list = menu.filter((m) => !cat || String(m.category_id) === cat);
    mount($('#sgrid', root), list.map((m) => h`<article class="dcard">
      <div class="ph" data-view="${m.id}" role="button" tabindex="0" aria-label="View ${m.name} photo">${img(m.image_url, m.name, dishGlyph(m))}
        ${m.is_veg ? h`<span class="chip veg">● Veg</span>` : h`<span class="chip">${m.category_name}</span>`}
        <span class="pricetag">${money(m.price)}</span></div>
      <div class="body"><h3>${m.name}</h3><p>${m.description || ''}</p>
        <div class="meta"><span>${'🌶'.repeat(m.spice_level) || 'Mild'}${m.avg_rating ? ` · ★ ${m.avg_rating}` : ''} · ${m.prep_minutes} min</span>
        <a class="sbtn ember sm add" href="${orderHref()}">Order</a></div></div></article>`));
  };
  mount($('#spills', root), h`<button data-c="" class="on">All</button>${categories.filter((c) => c.is_active && c.item_count)
    .map((c) => h`<button data-c="${c.id}">${GLYPH[c.name] || ''} ${c.name}</button>`)}`);
  $('#spills', root).addEventListener('click', (e) => {
    const b = e.target.closest('button'); if (!b) return;
    cat = b.dataset.c;
    $$('#spills button', root).forEach((x) => x.classList.toggle('on', x === b));
    drawMenu();
  });
  drawMenu();

  // ---- large photo viewer
  const viewDish = (id) => {
    const m = byId.get(Number(id)); if (!m) return;
    const box = document.createElement('div');
    box.className = 'slight';
    box.setAttribute('role', 'dialog'); box.setAttribute('aria-modal', 'true'); box.setAttribute('aria-label', m.name);
    mount(box, h`<div class="box"><div class="big"><button class="close" aria-label="Close">×</button>
      ${img(m.image_url ? m.image_url.replace(/width=\d+/, 'width=1600') : null, m.name, dishGlyph(m))}</div>
      <div class="info"><div><span class="eyebrow">${m.category_name}${m.is_veg ? ' · Veg' : ''}</span><h3>${m.name}</h3>
        <p>${m.description || ''}</p><p class="small" style="margin-top:8px">${'🌶'.repeat(m.spice_level) || 'Mild'} · ${m.prep_minutes} min${m.avg_rating ? ` · ★ ${m.avg_rating}` : ''}</p></div>
        <div><div class="pr">${money(m.price)}</div><a class="sbtn ember" href="${orderHref()}">Order now ${I.arrow}</a></div></div></div>`);
    const close = () => { box.remove(); document.removeEventListener('keydown', onKey); };
    const onKey = (e) => { if (e.key === 'Escape') close(); };
    box.addEventListener('click', (e) => { if (e.target === box || e.target.closest('.close') || e.target.closest('a')) close(); });
    document.addEventListener('keydown', onKey);
    root.querySelector('.site').appendChild(box);
    box.querySelector('.close').focus();
  };
  root.addEventListener('click', (e) => { const v = e.target.closest('[data-view]'); if (v) viewDish(v.dataset.view); });
  root.addEventListener('keydown', (e) => { const v = e.target.closest?.('[data-view]'); if (v && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); viewDish(v.dataset.view); } });

  // ---- smooth in-page scrolling (hash routing is used for pages)
  const links = $('#slinks', root);
  root.addEventListener('click', (e) => {
    const a = e.target.closest('[data-scroll]'); if (!a) return;
    e.preventDefault();
    document.getElementById(a.dataset.scroll)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    links.classList.remove('open');
  });
  $('#sburger', root).addEventListener('click', (e) => {
    const open = links.classList.toggle('open');
    e.currentTarget.setAttribute('aria-expanded', String(open));
  });

  // ---- glow that follows the pointer on chef's pick cards
  $$('.pick', root).forEach((card) => card.addEventListener('pointermove', (e) => {
    const r = card.getBoundingClientRect();
    card.style.setProperty('--mx', `${e.clientX - r.left}px`);
    card.style.setProperty('--my', `${e.clientY - r.top}px`);
  }));

  // ---- photo credits
  $('#credits', root).addEventListener('click', () => modal({
    title: 'Photo credits',
    body: h`<p class="small muted">Food photographs are from Wikimedia Commons contributors, used under their free licences (Creative Commons or public domain). Each link opens the photo's page with its author and licence.</p>
      <ul class="small" style="padding-left:18px">${site.credits.map((c) => h`<li><a href="${c.source}" target="_blank" rel="noopener noreferrer">${c.file}</a></li>`)}</ul>`,
    actions: [{ label: 'Close' }],
  }));

  // ---- nav state + reveal on scroll
  const nav = $('#snav', root);
  const sections = ['top', 'menu', 'story', 'reviews', 'visit'].map((id) => document.getElementById(id)).filter(Boolean);
  const onScroll = () => {
    nav.classList.toggle('scrolled', window.scrollY > 30);
    let current = 'top';
    sections.forEach((sec) => { if (sec.getBoundingClientRect().top < window.innerHeight * 0.35) current = sec.id; });
    $$('.slinks a', root).forEach((a) => a.classList.toggle('on', a.dataset.scroll === current));
  };
  window.addEventListener('scroll', onScroll, { passive: true });
  onScroll();
  const io = 'IntersectionObserver' in window ? new IntersectionObserver((entries) => entries.forEach((en) => {
    if (en.isIntersecting) { en.target.classList.add('in'); io.unobserve(en.target); }
  }), { threshold: 0.12 }) : null;
  $$('.reveal', root).forEach((el) => (io ? io.observe(el) : el.classList.add('in')));
  document.title = `${s.restaurant_name || 'RestoLux'} — Authentic Pakistani Kitchen, Lahore`;

  return () => { window.removeEventListener('scroll', onScroll); io?.disconnect(); };
}

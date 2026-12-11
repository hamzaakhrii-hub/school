// Public website — premium black & gold design.
// Sections: hero + booking bar, marquee, about, signature dishes, chef, menu, quote, gallery, testimonials, reservation, footer.
import { api, session } from '../api.js';
import { $, $$, dishGlyph, h, modal, money, mount, sized, srcset } from '../ui.js';

const I = {
  arrow: h`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 12h16M14 6l6 6-6 6"/></svg>`,
  zoom: h`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="M21 21l-4.5-4.5M11 8v6M8 11h6"/></svg>`,
  flame: h`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22c4 0 7-3 7-7 0-5-5-8-5-13-3 2-6 6-6 10-1-1-2-2-2-4-1 2-1 4-1 6 0 5 3 8 7 8z"/></svg>`,
  leaf: h`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M5 19c8 0 14-6 14-14-8 0-14 6-14 14zm0 0l7-7"/></svg>`,
  spark: h`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"><path d="M12 2l2 6 6 2-6 2-2 6-2-6-6-2 6-2z"/></svg>`,
  family: h`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><circle cx="8" cy="7" r="3"/><circle cx="17" cy="9" r="2.5"/><path d="M2 21a6 6 0 0 1 12 0M13 21a4.5 4.5 0 0 1 9 0"/></svg>`,
};
const ornament = h`<svg class="ornament" viewBox="0 0 120 14" fill="none" stroke="currentColor" aria-hidden="true"><path d="M0 7h46M74 7h46" stroke-width="1"/><path d="M60 1l6 6-6 6-6-6z" stroke-width="1.2"/></svg>`;

// `sizes` tells the browser how wide the picture is shown, so it picks the smallest file that looks sharp.
const img = (src, alt, glyph, cls = '', eager = false, sizes = '(max-width: 860px) 100vw, 33vw', widths) => (src
  ? h`<img src="${sized(src, 960)}" srcset="${srcset(src, widths)}" sizes="${sizes}" alt="${alt}" loading="${eager ? 'eager' : 'lazy'}" fetchpriority="${eager ? 'high' : 'auto'}" decoding="async" class="${cls}" data-glyph="${glyph || ''}">`
  : h`<span class="glyph">${glyph || '🍽'}</span>`);

const isCustomer = () => session.user?.role === 'customer';
const orderHref = () => (!session.user ? '#/register' : isCustomer() ? '#/order' : '#/');
const bookHref = () => (!session.user ? '#/register' : isCustomer() ? '#/my-reservations' : '#/reservations');
const pad = (n) => String(n).padStart(2, '0');
const hour12 = (hh) => { const n = Number(hh); return `${((n + 11) % 12) + 1}:00 ${n >= 12 ? 'PM' : 'AM'}`; };

export default async function landing(root) {
  const [site, { items: menu }, { items: categories }, reviews, popular] = await Promise.all([
    api('/site'), api('/menu?available=1'), api('/categories'),
    api('/reviews/public').catch(() => ({ items: [], stats: {} })),
    api('/ai/recommendations?k=12').catch(() => ({ items: [] })),
  ]);
  const s = site.settings;
  const P = site.photos;
  const name = s.restaurant_name || 'Lazeez';
  const byId = new Map(menu.map((m) => [m.id, m]));
  const SIDE_CATS = ['Sides', 'Breads', 'Drinks'];
  const mains = menu.filter((m) => !SIDE_CATS.includes(m.category_name));
  let picks = (popular.items || []).map((p) => byId.get(p.id)).filter((m) => m && !SIDE_CATS.includes(m.category_name)).slice(0, 3);
  if (picks.length < 3) picks = [...picks, ...mains.filter((m) => !picks.includes(m))].slice(0, 3);
  const rating = reviews.stats?.average != null ? Number(reviews.stats.average).toFixed(1) : null;
  const goodReviews = (reviews.items || []).filter((r) => r.rating >= 4 && (r.comment || '').length > 25).slice(0, 5);
  const openH = Number(s.open_hour) || 12; const closeH = Number(s.close_hour) || 23;
  const today = new Date(); const todayStr = `${today.getFullYear()}-${pad(today.getMonth() + 1)}-${pad(today.getDate())}`;
  const slots = []; for (let x = openH; x < closeH; x += 1) { slots.push(`${pad(x)}:00`); slots.push(`${pad(x)}:30`); }
  const defSlot = slots.includes('20:00') ? '20:00' : slots[Math.floor(slots.length / 2)];
  const marqueeWords = ['Charcoal Kebabs', 'Slow-cooked Karahi', 'Dum Biryani', 'Fresh Tandoori Naan', 'Family Halls', 'Desi Desserts', 'Doodh Patti Chai'];

  mount(root, h`<div class="site">
  <div class="topbar-s"><div class="wrap">
    <span>📍 ${s.address || 'Lahore, Pakistan'}</span>
    <span>Open daily <b>${hour12(openH)} – ${hour12(closeH)}</b>${s.phone ? h` · <a href="tel:${s.phone}">${s.phone}</a>` : ''}</span>
  </div></div>

  <header class="lnav" id="lnav"><div class="wrap">
    <a class="brandmark" href="#/home"><img src="/img/logo.svg" alt=""><span><b>${name}</b><small>Fine Pakistani Dining</small></span></a>
    <nav class="llinks" id="llinks" aria-label="Website">
      <a href="#top" data-scroll="top" class="on">Home</a><a href="#about" data-scroll="about">About</a>
      <a href="#menu" data-scroll="menu">Menu</a><a href="#gallery" data-scroll="gallery">Gallery</a><a href="#reserve" data-scroll="reserve">Reservations</a>
      <div class="mob-cta">${session.user ? h`<a href="#/">Dashboard</a><a href="#/home" data-logout>Sign out</a>` : h`<a href="#/login">Sign in</a><a href="${orderHref()}">Order online</a>`}</div>
    </nav>
    <div class="acts">
      ${session.user ? h`<a class="ulink" href="#/">Dashboard</a><a class="ulink" href="#/home" data-logout>Sign out</a>` : h`<a class="ulink" href="#/login">Sign in</a>`}
      <a class="lbtn sm" href="${orderHref()}">Order Online</a>
    </div>
    <button class="lburger" id="lburger" aria-label="Open menu" aria-expanded="false"><span></span><span></span><span></span></button>
  </div></header>

  <section class="lhero" id="top">
    <div class="bg">${img(P.hero, 'Guests dining in a warmly lit restaurant', '', '', true, '100vw', [960, 1280, 1920])}</div>
    <div class="wrap">
      <span class="eyebrow rv">Lahore · Fine Pakistani Dining</span>
      <h1 class="rv d1">A taste of<br><em>tradition,</em> served<br>in luxury.</h1>
      <p class="lead rv d2">Charcoal-grilled kebabs, slow-cooked karahi and fragrant dum biryani — prepared fresh every day by our chefs and served in an elegant, warm setting.</p>
      <div class="ctas rv d3">
        <a class="lbtn solid" href="#reserve" data-scroll="reserve">Reserve a Table ${I.arrow}</a>
        <a class="lbtn ghost" href="#menu" data-scroll="menu">Explore the Menu</a>
      </div>
      <div class="hero-meta rv d4">
        ${rating ? h`<div><b>${rating}</b><span>Guest rating</span></div>` : h`<div><b>100%</b><span>Halal & fresh</span></div>`}
        <div><b>${site.stats.dishes}+</b><span>Signature dishes</span></div>
        <div><b>${site.stats.tables}</b><span>Tables & family halls</span></div>
      </div>
    </div>
    <div class="badge-round" aria-hidden="true">
      <svg viewBox="0 0 150 150"><defs><path id="circ" d="M75 75m-62 0a62 62 0 1 1 124 0a62 62 0 1 1-124 0"/></defs>
        <text fill="#c9a45c" font-size="10.5" letter-spacing="4.4"><textPath href="#circ">FRESH · HALAL · HANDCRAFTED · DAILY ·</textPath></text></svg>
      <div><b>100%</b><span>Halal</span></div>
    </div>
  </section>

  <div class="bookbar"><div class="wrap">
    <form id="bookform" class="rv" aria-label="Quick table booking">
      <label><span>Date</span><input type="date" name="date" value="${todayStr}" min="${todayStr}" required></label>
      <label><span>Time</span><select name="time">${slots.map((t) => h`<option value="${t}" ${t === defSlot ? 'selected' : ''}>${hour12(t.slice(0, 2)).replace(':00', `:${t.slice(3)}`)}</option>`)}</select></label>
      <label><span>Guests</span><select name="guests">${[1, 2, 3, 4, 5, 6, 8, 10, 12].map((g) => h`<option value="${g}" ${g === 2 ? 'selected' : ''}>${g} ${g === 1 ? 'Guest' : 'Guests'}</option>`)}</select></label>
      <button class="lbtn solid" type="submit">Book Now ${I.arrow}</button>
    </form>
  </div></div>

  <div class="marquee" aria-hidden="true"><div class="track">${[0, 1].map(() => marqueeWords.map((w) => h`<span>${w}</span>`))}</div></div>

  <section class="sec" id="about"><div class="wrap about">
    <div class="collage">
      <div class="frame"></div>
      <div class="p p1 rvi">${img(P.story, 'Fresh vegetables and ingredients', '🥬')}</div>
      <div class="p p2 rvi">${img(P.spices, 'Bowls of colourful spices', '🌶')}</div>
      <div class="years"><b>25+</b><span>House spice blends</span></div>
    </div>
    <div>
      <span class="eyebrow rv">Our Story</span>
      <h2 class="title rv d1">Recipes from home,<br><em>crafted with care.</em></h2>
      <p class="lead rv d2">${name} began with a simple idea: bring the flavours of a Lahori family kitchen to an elegant dining room. Every morning our cooks grind whole spices, marinate the meat and fire the tandoor long before the doors open.</p>
      <div class="feat-list">
        <div class="rv d1"><div class="ic">${I.flame}</div><div><b>Real charcoal & tandoor</b><span>Smoky kebabs and naan straight from the fire.</span></div></div>
        <div class="rv d2"><div class="ic">${I.leaf}</div><div><b>Fresh every day</b><span>Meat, vegetables and dairy bought each morning.</span></div></div>
        <div class="rv d1"><div class="ic">${I.family}</div><div><b>Private family halls</b><span>Comfortable seating for every celebration.</span></div></div>
        <div class="rv d2"><div class="ic">${I.spark}</div><div><b>Smart ordering</b><span>Order online — dishes suggested for your taste.</span></div></div>
      </div>
      <div class="sign-row rv d3"><a class="lbtn" href="#menu" data-scroll="menu">Discover the Menu ${I.arrow}</a>
        <div class="signature">The ${name} Kitchen<small>Head Chef & Team</small></div></div>
    </div>
  </div></section>

  ${picks.length ? h`<section class="sec alt" id="signature"><div class="wrap">
    <div class="sec-head center"><span class="eyebrow both rv">Signature Dishes</span><h2 class="title rv d1">Our guests' <em>favourites</em></h2>${ornament}
      <p class="lead rv d2" style="margin-top:18px">Ranked automatically from real orders — the dishes Lahore keeps coming back for.</p></div>
    <div class="sig-grid">${picks.map((m, i) => h`<article class="sig rv d${i + 1}" data-view="${m.id}" role="button" tabindex="0" aria-label="View ${m.name}">
      ${img(m.image_url, m.name, dishGlyph(m))}
      <span class="num">0${i + 1}</span><span class="tag">${i === 0 ? 'Most loved' : m.category_name}</span>
      <div class="body"><h3>${m.name}</h3><div class="price">${money(m.price)}</div><p>${m.description || ''}</p>
        <span class="ulink">View dish ${I.arrow}</span></div></article>`)}</div>
  </div></section>` : ''}

  <section class="chef" id="chef">
    <div class="pic rvi">${img(P.chef, 'Chefs preparing food in the kitchen', '👨‍🍳')}</div>
    <div class="txt">
      <div class="spice" aria-hidden="true">${img(P.spices, '', '')}</div>
      <span class="eyebrow rv">The Kitchen</span>
      <h2 class="title rv d1">Where fire meets<br><em>fine craft.</em></h2>
      <p class="lead rv d2" style="margin-top:22px">Our chefs cook every order fresh. Nothing waits under a heat lamp — the karahi is finished in front of the flame and the naan comes out of the tandoor the moment you order.</p>
      <div class="steps">
        <div class="rv d1"><i>01</i><div><b>Hand-picked ingredients</b><span>Quality meat, seasonal vegetables and pure desi ghee.</span></div></div>
        <div class="rv d2"><i>02</i><div><b>Spices ground in-house</b><span>Whole spices roasted and ground fresh every morning.</span></div></div>
        <div class="rv d3"><i>03</i><div><b>Cooked to order</b><span>Every plate prepared when you order it, never before.</span></div></div>
      </div>
    </div>
  </section>

  <section class="sec" id="menu"><div class="wrap">
    <div class="sec-head center"><span class="eyebrow both rv">The Menu</span><h2 class="title rv d1">Crafted for <em>every craving</em></h2>${ornament}</div>
    <div class="mtabs rv" id="mtabs" role="tablist"></div>
    <div class="mgrid" id="mgrid"></div>
    <div class="menu-more"><a class="lbtn" href="${orderHref()}">Order Online ${I.arrow}</a></div>
  </div></section>

  <section class="quote-band">
    <div class="bg" id="qbg">${img(P.spices, '', '')}</div>
    <div class="wrap"><span class="eyebrow both">Our Philosophy</span>
      <blockquote>“Good food is made slowly, with patience, fresh spices and a lot of love.”</blockquote>
      <cite>— The ${name} Kitchen</cite></div>
  </section>

  ${site.gallery?.length ? h`<section class="sec" id="gallery"><div class="wrap">
    <div class="sec-head center"><span class="eyebrow both rv">Gallery</span><h2 class="title rv d1">Moments at <em>${name}</em></h2>${ornament}</div>
    <div class="lgallery">${site.gallery.map((g, i) => h`<figure class="gitem rv d${(i % 3) + 1} g${i}">
      ${img(g.src, g.title, '🍽', '', false, '(max-width: 860px) 100vw, 50vw')}<figcaption><b>${g.title}</b><span>${g.text}</span></figcaption></figure>`)}</div>
  </div></section>` : ''}

  ${goodReviews.length ? h`<section class="sec alt" id="reviews"><div class="wrap">
    <div class="sec-head center" style="margin-bottom:30px"><span class="eyebrow both rv">Testimonials</span><h2 class="title rv d1">What our <em>guests say</em></h2></div>
    <div class="tslider rv d2" id="tslider">${goodReviews.map((r, i) => h`<div class="tslide ${i === 0 ? 'on' : ''}">
      <span class="qmark">“</span><p>${r.comment}</p><div class="stars">${'★'.repeat(r.rating)}</div><div class="who">${r.customer_name}</div></div>`)}
      <div class="tdots">${goodReviews.map((_, i) => h`<button class="${i === 0 ? 'on' : ''}" data-i="${i}" aria-label="Show review ${i + 1}"></button>`)}</div>
      ${rating ? h`<div class="rating-line">Rated <b>${rating} / 5</b> from ${reviews.stats.count} verified guest reviews</div>` : ''}
    </div>
  </div></section>` : ''}

  <section class="reserve" id="reserve">
    <div class="pic rvi">${img(P.reserve, 'An elegantly set dinner table', '🍷')}</div>
    <div class="panel">
      <span class="eyebrow rv">Reservations</span>
      <h2 class="title rv d1">Book your<br><em>evening with us.</em></h2>
      <div class="hours rv d2">
        <div><span>Monday – Thursday</span><i></i><b>${hour12(openH)} – ${hour12(closeH)}</b></div>
        <div><span>Friday – Sunday</span><i></i><b>${hour12(openH)} – ${hour12(closeH)}</b></div>
        <div><span>Family halls</span><i></i><b>Book in advance</b></div>
      </div>
      ${s.phone ? h`<a class="phone rv d3" href="tel:${s.phone}">${s.phone}</a>` : ''}
      <div class="ctas rv d3"><a class="lbtn solid" href="${bookHref()}">Reserve a Table ${I.arrow}</a><a class="lbtn ghost" href="${orderHref()}">Order Online</a></div>
    </div>
  </section>

  <footer class="lfoot" id="visit"><div class="wrap">
    <div class="cols">
      <div><a class="brandmark" href="#/home"><img src="/img/logo.svg" alt=""><span><b>${name}</b><small>Fine Pakistani Dining</small></span></a>
        <p style="margin-top:18px;max-width:320px">Authentic Pakistani cuisine, crafted with care and served in an elegant, welcoming setting.</p>
        <div class="socials"><a href="#/home" aria-label="Facebook">Fb</a><a href="#/home" aria-label="Instagram">Ig</a><a href="#/home" aria-label="YouTube">Yt</a></div></div>
      <div><h4>Visit us</h4><p>${s.address || 'Lahore, Pakistan'}</p>${s.phone ? h`<p><a href="tel:${s.phone}">${s.phone}</a></p>` : ''}</div>
      <div><h4>Opening hours</h4><p>Every day</p><p>${hour12(openH)} – ${hour12(closeH)}</p></div>
      <div><h4>Explore</h4><ul><li><a href="#menu" data-scroll="menu">Menu</a></li><li><a href="${bookHref()}">Reservations</a></li>
        <li><a href="${orderHref()}">Order online</a></li><li><a href="#/login">Staff sign in</a></li></ul></div>
    </div>
    <div class="bottom"><span>© ${new Date().getFullYear()} ${name}. All rights reserved.</span>
      <button class="credit-btn" id="credits">Photo credits</button></div>
  </div></footer>
  <button class="totop" id="totop" aria-label="Back to top">↑</button>
  </div>`);

  // ---- menu tabs
  let cat = '';
  const cats = categories.filter((c) => c.is_active && c.item_count);
  const drawMenu = () => {
    const list = menu.filter((m) => !cat || String(m.category_id) === cat);
    mount($('#mgrid', root), list.map((m, i) => h`<article class="mcard" style="animation-delay:${Math.min(i, 8) * 60}ms">
      <div class="ph" data-view="${m.id}" role="button" tabindex="0" aria-label="View ${m.name} photo">${img(m.image_url, m.name, dishGlyph(m))}
        <span class="zoom">${I.zoom}</span>${m.is_veg ? h`<span class="veg">Vegetarian</span>` : ''}</div>
      <div class="row1"><h3>${m.name}</h3><span class="dots"></span><span class="pr">${money(m.price)}</span></div>
      <p>${m.description || ''}</p>
      <div class="meta"><span>${m.category_name} · ${m.prep_minutes} min${m.avg_rating ? ` · ★ ${m.avg_rating}` : ''}</span>
        <a class="ulink" href="${orderHref()}">Order</a></div></article>`));
  };
  mount($('#mtabs', root), h`<button data-c="" class="on" role="tab">All</button>${cats.map((c) => h`<button data-c="${c.id}" role="tab">${c.name}</button>`)}`);
  $('#mtabs', root).addEventListener('click', (e) => {
    const b = e.target.closest('button'); if (!b) return;
    cat = b.dataset.c;
    $$('#mtabs button', root).forEach((x) => x.classList.toggle('on', x === b));
    drawMenu();
  });
  drawMenu();

  // ---- quick booking bar → reservation form (pre-filled)
  $('#bookform', root).addEventListener('submit', (e) => {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    try { sessionStorage.setItem('restolux.book', JSON.stringify({ reserved_for: `${f.get('date')}T${f.get('time')}`, party_size: Number(f.get('guests')) })); } catch { /* storage unavailable */ }
    location.hash = bookHref();
  });

  // ---- testimonials slider
  const tsl = $('#tslider', root);
  let tIdx = 0; let tTimer = null;
  const showT = (i) => {
    if (!tsl) return;
    const slides = $$('.tslide', tsl); tIdx = (i + slides.length) % slides.length;
    slides.forEach((x, k) => x.classList.toggle('on', k === tIdx));
    $$('.tdots button', tsl).forEach((x, k) => x.classList.toggle('on', k === tIdx));
  };
  if (tsl && goodReviews.length > 1) {
    tsl.addEventListener('click', (e) => { const b = e.target.closest('[data-i]'); if (b) { showT(Number(b.dataset.i)); clearInterval(tTimer); } });
    tTimer = setInterval(() => showT(tIdx + 1), 6500);
  }

  // ---- large dish viewer
  const viewDish = (id) => {
    const m = byId.get(Number(id)); if (!m) return;
    const box = document.createElement('div');
    box.className = 'slight';
    box.setAttribute('role', 'dialog'); box.setAttribute('aria-modal', 'true'); box.setAttribute('aria-label', m.name);
    mount(box, h`<div class="box"><div class="big"><button class="close" aria-label="Close">×</button>
      ${img(m.image_url, m.name, dishGlyph(m), '', true, '(max-width: 1100px) 100vw, 600px', [960, 1280, 1920])}</div>
      <div class="info"><div><span class="eyebrow">${m.category_name}${m.is_veg ? ' · Vegetarian' : ''}</span><h3>${m.name}</h3>
        <p>${m.description || ''}</p><p style="font-size:13px;color:var(--mute)">${'🌶'.repeat(m.spice_level) || 'Mild'} · ${m.prep_minutes} min${m.avg_rating ? ` · ★ ${m.avg_rating}` : ''}</p></div>
        <div><div class="pr">${money(m.price)}</div><a class="lbtn solid" href="${orderHref()}">Order Now ${I.arrow}</a></div></div></div>`);
    const close = () => { box.remove(); document.removeEventListener('keydown', onKey); };
    const onKey = (e) => { if (e.key === 'Escape') close(); };
    box.addEventListener('click', (e) => { if (e.target === box || e.target.closest('.close') || e.target.closest('a')) close(); });
    document.addEventListener('keydown', onKey);
    root.querySelector('.site').appendChild(box);
    box.querySelector('.close').focus();
  };
  root.addEventListener('click', (e) => { const v = e.target.closest('[data-view]'); if (v) viewDish(v.dataset.view); });
  root.addEventListener('keydown', (e) => { const v = e.target.closest?.('[data-view]'); if (v && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); viewDish(v.dataset.view); } });

  // ---- in-page scrolling + mobile menu
  const links = $('#llinks', root); const burger = $('#lburger', root);
  const closeMenu = () => { links.classList.remove('open'); burger.classList.remove('open'); burger.setAttribute('aria-expanded', 'false'); };
  root.addEventListener('click', (e) => {
    const a = e.target.closest('[data-scroll]'); if (!a) return;
    e.preventDefault();
    document.getElementById(a.dataset.scroll)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    closeMenu();
  });
  burger.addEventListener('click', () => {
    const open = links.classList.toggle('open'); burger.classList.toggle('open', open);
    burger.setAttribute('aria-expanded', String(open));
  });
  // ---- sign out from the website
  $$('[data-logout]', root).forEach((a) => a.addEventListener('click', (e) => {
    e.preventDefault(); session.clear(); location.hash = "#/home"; location.reload();
  }));
  $('#totop', root).addEventListener('click', () => window.scrollTo({ top: 0, behavior: 'smooth' }));

  // ---- photo credits
  $('#credits', root).addEventListener('click', () => modal({
    title: 'Photo credits',
    body: h`<p class="small muted">Photographs are from Wikimedia Commons and Unsplash contributors, used under their free licences (Creative Commons, Unsplash licence or public domain). Each link opens the photo's page with its author and licence.</p>
      <ul class="small" style="padding-left:18px">${site.credits.map((c) => h`<li><a href="${c.source}" target="_blank" rel="noopener noreferrer">${c.file}</a></li>`)}</ul>`,
    actions: [{ label: 'Close' }],
  }));

  // ---- nav state, parallax, reveal on scroll
  const nav = $('#lnav', root); const totop = $('#totop', root); const qbg = $('#qbg', root);
  const sections = ['top', 'about', 'menu', 'gallery', 'reserve'].map((id) => document.getElementById(id)).filter(Boolean);
  let ticking = false;
  const onScroll = () => {
    if (ticking) return; ticking = true;
    requestAnimationFrame(() => {
      ticking = false;
      const y = window.scrollY;
      nav.classList.toggle('fixed', y > 140);
      totop.classList.toggle('show', y > 900);
      let current = 'top';
      sections.forEach((sec) => { if (sec.getBoundingClientRect().top < window.innerHeight * 0.35) current = sec.id; });
      $$('.llinks a[data-scroll]', root).forEach((a) => a.classList.toggle('on', a.dataset.scroll === current));
      if (qbg) { const r = qbg.parentElement.getBoundingClientRect(); if (r.bottom > 0 && r.top < innerHeight) qbg.style.transform = `translateY(${(r.top - innerHeight / 2) * -0.12}px)`; }
    });
  };
  window.addEventListener('scroll', onScroll, { passive: true });
  onScroll();
  const io = 'IntersectionObserver' in window ? new IntersectionObserver((entries) => entries.forEach((en) => {
    if (en.isIntersecting) { en.target.classList.add('in'); io.unobserve(en.target); }
  }), { threshold: 0.12 }) : null;
  $$('.rv, .rvi', root).forEach((el) => (io ? io.observe(el) : el.classList.add('in')));
  document.title = `${name} — Fine Pakistani Dining, Lahore`;

  return () => { window.removeEventListener('scroll', onScroll); io?.disconnect(); clearInterval(tTimer); };
}

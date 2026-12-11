// Lightweight SVG charts (no external library). Thin marks, recessive grid, hover tooltips.
import { esc, h, mount } from './ui.js';

const NS = 'http://www.w3.org/2000/svg';
const COLORS = ['var(--series-1)', 'var(--series-2)', 'var(--series-3)'];

function niceMax(v) {
  if (v <= 0) return 1;
  const p = 10 ** Math.floor(Math.log10(v));
  const n = v / p;
  return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 2.5 ? 2.5 : n <= 5 ? 5 : 10) * p;
}
const short = (v) => (v >= 1e6 ? `${+(v / 1e6).toFixed(1)}M` : v >= 1e3 ? `${+(v / 1e3).toFixed(1)}k` : `${+v.toFixed(1)}`);

function frame(el, height) {
  el.classList.add('chart');
  const width = Math.max(320, el.clientWidth || 600);
  const svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
  svg.setAttribute('role', 'img');
  const tip = document.createElement('div');
  tip.className = 'chart-tip';
  el.replaceChildren(svg, tip);
  return { svg, tip, width };
}

function axes(svg, { left, top, w, hgt, max, labels, every, fmt }) {
  let g = '';
  for (let i = 0; i <= 4; i++) {
    const y = top + hgt - (hgt * i) / 4;
    g += `<g class="grid"><line x1="${left}" x2="${left + w}" y1="${y}" y2="${y}"/></g>`;
    g += `<g class="axis"><text x="${left - 8}" y="${y + 4}" text-anchor="end">${esc(fmt(max * i / 4))}</text></g>`;
  }
  const step = w / labels.length;
  labels.forEach((l, i) => {
    if (i % every === 0) g += `<g class="axis"><text x="${left + step * i + step / 2}" y="${top + hgt + 18}" text-anchor="middle">${esc(l)}</text></g>`;
  });
  g += `<line class="baseline" x1="${left}" x2="${left + w}" y1="${top + hgt}" y2="${top + hgt}"/>`;
  svg.insertAdjacentHTML('beforeend', g);
}

function legend(series) {
  if (series.length < 2) return '';
  return h`<div class="legend">${series.map((s, i) => h`<span><i class="${s.dashed ? 'dash' : ''}" style="background:${s.color || COLORS[i]};color:${s.color || COLORS[i]}"></i>${s.name}</span>`)}</div>`;
}

/** Line chart. series: [{name, values:[number|null], color?, dashed?}] */
export function lineChart(el, { labels, series, height = 240, fmt = short, tipFmt = (v) => v }) {
  const holder = document.createElement('div');
  mount(el, legend(series));
  el.appendChild(holder);
  const { svg, tip, width } = frame(holder, height);
  const left = 48, top = 10, w = width - left - 12, hgt = height - 40;
  const max = niceMax(Math.max(1, ...series.flatMap((s) => s.values.filter((v) => v !== null))));
  const step = w / labels.length;
  axes(svg, { left, top, w, hgt, max, labels, every: Math.ceil(labels.length / 8), fmt });
  const x = (i) => left + step * i + step / 2;
  const y = (v) => top + hgt - (v / max) * hgt;
  series.forEach((s, si) => {
    let d = '';
    s.values.forEach((v, i) => { if (v === null) return; d += `${d ? 'L' : 'M'}${x(i).toFixed(1)},${y(v).toFixed(1)}`; });
    svg.insertAdjacentHTML('beforeend', `<path d="${d}" fill="none" stroke="${s.color || COLORS[si]}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" ${s.dashed ? 'stroke-dasharray="5 4"' : ''}/>`);
  });
  const cross = document.createElementNS(NS, 'line');
  cross.setAttribute('y1', top); cross.setAttribute('y2', top + hgt);
  cross.setAttribute('stroke', 'var(--ink-3)'); cross.setAttribute('stroke-dasharray', '3 3'); cross.style.display = 'none';
  svg.appendChild(cross);
  const dots = series.map((s, si) => {
    const c = document.createElementNS(NS, 'circle');
    c.setAttribute('r', 4.5); c.setAttribute('fill', s.color || COLORS[si]); c.setAttribute('stroke', '#fff'); c.setAttribute('stroke-width', 2);
    c.style.display = 'none'; svg.appendChild(c); return c;
  });
  const hit = document.createElementNS(NS, 'rect');
  Object.entries({ x: left, y: top, width: w, height: hgt, fill: 'transparent' }).forEach(([k, v]) => hit.setAttribute(k, v));
  svg.appendChild(hit);
  const move = (evt) => {
    const rect = svg.getBoundingClientRect();
    const px = ((evt.clientX - rect.left) / rect.width) * width;
    const i = Math.max(0, Math.min(labels.length - 1, Math.floor((px - left) / step)));
    cross.setAttribute('x1', x(i)); cross.setAttribute('x2', x(i)); cross.style.display = '';
    let rows = '';
    series.forEach((s, si) => {
      const v = s.values[i];
      if (v === null || v === undefined) { dots[si].style.display = 'none'; return; }
      dots[si].setAttribute('cx', x(i)); dots[si].setAttribute('cy', y(v)); dots[si].style.display = '';
      rows += `<div><i style="background:${s.color || COLORS[si]}"></i>${esc(s.name)}: <b>${esc(tipFmt(v))}</b></div>`;
    });
    tip.innerHTML = `<div class="muted small">${esc(labels[i])}</div>${rows}`;
    tip.style.left = `${(x(i) / width) * 100}%`;
    tip.style.top = `${(top / height) * 100}%`;
    tip.classList.add('on');
  };
  hit.addEventListener('pointermove', move);
  hit.addEventListener('pointerleave', () => { tip.classList.remove('on'); cross.style.display = 'none'; dots.forEach((d) => { d.style.display = 'none'; }); });
}

/** Vertical bar chart (single series). */
export function barChart(el, { labels, values, height = 220, color = 'var(--series-1)', fmt = short, tipFmt = (v) => v, every }) {
  const { svg, tip, width } = frame(el, height);
  const left = 44, top = 10, w = width - left - 10, hgt = height - 40;
  const max = niceMax(Math.max(1, ...values));
  axes(svg, { left, top, w, hgt, max, labels, every: every || Math.ceil(labels.length / 10), fmt });
  const step = w / labels.length;
  const bw = Math.max(2, Math.min(36, step - 2));
  values.forEach((v, i) => {
    const bh = Math.max(v > 0 ? 1 : 0, (v / max) * hgt);
    const bx = left + step * i + (step - bw) / 2, by = top + hgt - bh;
    const r = Math.min(4, bw / 2, bh);
    // rounded top, square base anchored on the baseline
    const d = `M${bx},${by + bh}V${by + r}Q${bx},${by} ${bx + r},${by}H${bx + bw - r}Q${bx + bw},${by} ${bx + bw},${by + r}V${by + bh}Z`;
    svg.insertAdjacentHTML('beforeend', `<path d="${d}" fill="${color}"/>`);
    const hit = document.createElementNS(NS, 'rect');
    Object.entries({ x: left + step * i, y: top, width: step, height: hgt, fill: 'transparent' }).forEach(([k, val]) => hit.setAttribute(k, val));
    hit.addEventListener('pointerenter', () => {
      tip.innerHTML = `<div class="muted small">${esc(labels[i])}</div><b>${esc(tipFmt(v))}</b>`;
      tip.style.left = `${((bx + bw / 2) / width) * 100}%`; tip.style.top = `${(by / height) * 100}%`; tip.classList.add('on');
    });
    hit.addEventListener('pointerleave', () => tip.classList.remove('on'));
    svg.appendChild(hit);
  });
}

/** Horizontal bars as HTML rows: items [{name, value, display}] */
export function hbars(el, items, { color = 'var(--series-1)' } = {}) {
  const max = Math.max(1, ...items.map((i) => i.value));
  mount(el, h`<div class="hbars">${items.map((i) => h`<div class="row" title="${i.name}: ${i.display ?? i.value}">
      <span class="nm">${i.name}</span><div class="track"><div class="fill" style="width:${(i.value / max * 100).toFixed(1)}%;background:${color}"></div></div>
      <span class="right num small">${i.display ?? i.value}</span></div>`)}</div>`);
}

/** Day-of-week x hour heatmap using one sequential hue. */
export function heatmap(el, cells, hours = [12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22]) {
  const days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
  const sqliteDow = [1, 2, 3, 4, 5, 6, 0];
  const map = new Map(cells.map((c) => [`${c.dow}-${c.hour}`, c.orders]));
  const max = Math.max(1, ...cells.map((c) => c.orders));
  const ramp = ['#f1f6fd', 'var(--seq-100)', 'var(--seq-250)', 'var(--seq-400)', 'var(--seq-550)', 'var(--seq-700)'];
  const col = (v) => ramp[Math.min(ramp.length - 1, Math.ceil((v / max) * (ramp.length - 1)))];
  mount(el, h`<div class="heat" style="grid-template-columns:38px repeat(${hours.length},1fr)">
    <span></span>${hours.map((hr) => h`<span class="lbl">${hr > 12 ? hr - 12 : hr}${hr >= 12 ? 'p' : 'a'}</span>`)}
    ${days.map((d, i) => h`<span class="lbl">${d}</span>${hours.map((hr) => {
      const v = map.get(`${sqliteDow[i]}-${hr}`) || 0;
      return h`<span class="c" style="background:${col(v)}" title="${d} ${hr}:00 — ${v} orders"></span>`;
    })}`)}
  </div><div class="heat-scale">Fewer ${ramp.map((c) => h`<span style="background:${c}"></span>`)} More orders</div>`);
}

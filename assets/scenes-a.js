(() => {
  const clamp = x => Math.max(0, Math.min(1, x));
  const ease = x => {
    const t = clamp(x);
    return t * t * (3 - 2 * t);
  };
  const label = (k, s, x, y, size, weight, color, align = 'center') =>
    k.say(s, x, y, { size, weight, color, align, base: 'middle' });

  function legend(c, k, groups, width, font) {
    // Estimate advances in ems even when the caller has a different font size set.
    const unit = font * 0.62 / (c.measureText('0').width || 1);
    const measure = s => Math.ceil(c.measureText(s).width * unit);
    const gap = font * 1.45;
    const rows = [{ items: [], w: 0 }];
    for (const [id, lanes] of groups) {
      let name = k.toolName(id);
      const count = k.num(lanes.length);
      const extra = measure(count) + font * 0.45;
      if (measure(name) + extra > width) {
        while (name && measure(name + '…') + extra > width) name = name.slice(0, -1);
        name += '…';
      }
      const w = measure(name) + extra;
      let row = rows[rows.length - 1];
      if (row.w && row.w + gap + w > width) {
        row = { items: [], w: 0 };
        rows.push(row);
      }
      row.w += (row.w ? gap : 0) + w;
      row.items.push({ id, name, count, w });
    }
    return { rows, gap };
  }

  SCENES.peak = (c, b, r, k) => {
    const { lanes, at } = r.peak;
    if (!lanes.length || k.t <= 0) return;
    const { w, h } = b;
    const byTool = new Map();
    const ages = [];
    for (const lane of lanes) {
      if (!byTool.has(lane[2])) byTool.set(lane[2], []);
      byTool.get(lane[2]).push(lane);
      ages.push(at - lane[0]);
    }
    const groups = [...byTool].sort((a, b) => b[1].length - a[1].length);
    ages.sort((a, b) => a - b);
    // Keep one scale on both sides. Long agents can extend beyond the paper.
    const cutoff = ages[Math.floor((ages.length - 1) * 0.9)] || ages.at(-1);
    const span = Math.max(1, cutoff * (lanes.length < 10 ? 1.4 : 1));
    const narrow = w < 540;
    const now = Math.round(w * (narrow ? 0.47 : 0.42));
    const scale = (w - now) / span;
    const font = Math.round(Math.max(w >= 600 ? 15 : 13, Math.min(19, w / 57)));
    const clock = Math.round(Math.min(48, w * 0.108, Math.max(29, h * 0.11)));
    const compact = h < 300;
    const header = Math.ceil(clock * (compact ? 1.24 : 1.45));
    const { rows, gap } = legend(c, k, groups, w, font);
    const inline = rows.length === 1 && rows[0].w + clock * 3.6 < w - now;
    const line = Math.ceil(font * 1.7);
    const footer = inline ? 0 : rows.length * line + (compact ? 0 : font * 0.55);
    const space = compact ? 3 : 7;
    const room = h - header - footer - space * (groups.length - 1);
    // Prefer whole device pixels per lane to prevent bands of uneven line weights.
    const dpr = c.getTransform().d || 1;
    const fit = room / lanes.length;
    const grid = Math.floor(fit * dpr) / dpr;
    const pitch = grid >= fit * 0.92 ? grid : fit;
    const head = header + Math.floor((room - pitch * lanes.length) / 2);
    const bottom = head + pitch * lanes.length + space * (groups.length - 1);
    const solid = pitch * dpr >= 2 && pitch === grid;
    const thick = Math.min(h * 0.17, solid
      ? Math.round(pitch * dpr * 0.7) / dpr
      : pitch * 0.78);
    const offset = (pitch - thick) / 2;
    const p = clamp(k.t / 2050);
    const sweep = 1 - (1 - p) ** 1.55;
    const edge = w - sweep * (w - now);
    const tail = 1 - (1 - clamp((k.t - 2050) / 1010)) ** 2;
    const mark = Math.max(2, Math.round(w / 300));

    c.save();
    c.translate(b.x, b.y);
    c.globalAlpha = ease(k.t / 250);
    let top = head + (solid ? Math.floor(offset * dpr) / dpr : offset);
    for (const [id, list] of groups) {
      list.sort((a, b) => a[0] - b[0]);
      c.fillStyle = k.tool(id);
      for (const [start, end] of list) {
        const y = top;
        top += pitch;
        const x = Math.min(w, now + (at - start) * scale);
        if (x < edge) continue;
        c.fillRect(edge, y, Math.max(x - edge, p === 1 ? mark * 1.8 : 0), thick);
        if (tail) {
          const len = Math.min(now * tail, (end - at) * scale);
          c.globalAlpha = 0.36;
          c.fillRect(now - len, y, len, thick);
          c.globalAlpha = 1;
        }
      }
      top += space;
    }
    c.fillStyle = k.ink;
    c.fillRect(Math.min(w - mark, edge - mark / 2), head, mark, bottom - head);
    const stamp = at - (1 - sweep) * span;
    const anchor = Math.min(edge, w - 3 * clock);
    label(k, k.clock(stamp), anchor, clock * 0.59, clock, 700, k.ink, 'left');
    label(k, k.date(stamp), anchor - clock * 0.38, clock * 0.59, font + 2, 500, k.ink, 'right');
    c.globalAlpha = ease((k.t - 2050) / 400);
    rows.forEach((row, j) => {
      let x = inline ? w : (w + row.w) / 2;
      const y = inline ? clock * 0.59 : h - (rows.length - j - 0.5) * line;
      for (const { id, name, count, w } of row.items) {
        label(k, name, x, y, font, 600, k.tool(id), 'right');
        label(k, count, x - w, y, font, 700, k.tool(id), 'left');
        x -= w + gap;
      }
    });
    c.restore();
  };

  SCENES.away = (c, b, r, k) => {
    if (k.t <= 0) return;
    const { a, b: end, runs } = r.away;
    const { w, h } = b;
    const minutes = (end - a) / 60000;
    const n = Math.max(1, Math.min(48, Math.round(minutes / 15)));
    const counts = [];
    for (let i = 0; i < n; ++i) {
      // A midpoint snapshot counts concurrent agents, even for partial intervals.
      const time = a + (end - a) * (i + 0.5) / n;
      let count = 0;
      for (const [start, stop] of runs) if (start <= time && time < stop) ++count;
      counts.push(count);
    }
    const high = Math.max(1, ...counts);
    const narrow = w < 480;
    const font = Math.round(Math.max(w >= 600 ? 15 : 13, Math.min(20, w / 53)));
    const clock = Math.round(font * 1.46);
    const ground = h - Math.round(clock * (narrow ? 3.15 : 1.8));
    const dx = w / n;
    const dy = Math.min(dx * 3.6, ground * 0.61 / high);
    const radius = Math.min(w * 0.145, ground * 0.15);
    const margin = radius * 1.23;
    const summit = radius + ground * 0.025;
    // Limit each half of the arc by the roofs within reach of the disc.
    const sag = [ground * 0.31, ground * 0.31];
    for (let i = 0; i < n; i++) {
      const room = ground - counts[i] * dy - radius - summit - ground * 0.035;
      for (let side = 0; side < 2; side++) {
        const near = (side ? n - 1 - i : i) * dx;
        const u = clamp((w / 2 - near + radius) / (w / 2 - margin));
        if (u > 0) sag[side] = Math.min(sag[side], room / (u * u));
      }
    }
    const p = clamp(k.t / 3000);
    const travel = p * (1.18 - 0.18 * p);
    const x = w - margin - (w - margin * 2) * travel;
    const y = summit + sag[travel < 0.5 ? 0 : 1] * (2 * travel - 1) ** 2;
    c.save();
    c.translate(b.x, b.y);
    c.fillStyle = k.disc ?? k.ink; // a sun when the break was by day
    c.globalAlpha = ease(k.t / 320);
    c.fillRect(0, ground, w, 2);
    c.beginPath();
    c.arc(x, y, radius, 0, Math.PI * 2);
    c.fill();

    c.lineCap = 'butt';
    c.lineWidth = dx * 0.58;
    c.strokeStyle = k.key;
    c.setLineDash([dy * 0.62, dy * 0.38]);
    c.lineDashOffset = 0;
    for (let i = 0; i < n; ++i) {
      const count = counts[i];
      if (!count) continue;
      const on = ease((travel * (n + 0.6) - i) / 1.6);
      if (!on) break;
      const left = w - (i + 1) * dx;
      const inset = dx * 0.055;
      const west = counts[i + 1] === count ? 0 : inset;
      const east = counts[i - 1] === count ? 0 : inset;
      c.globalAlpha = 0.13 * on;
      c.fillStyle = k.ink;
      c.fillRect(left + west, ground - count * dy, dx - west - east, count * dy);
      // One dash per floor keeps a full column to a single stroke.
      c.globalAlpha = on;
      c.beginPath();
      c.moveTo(left + dx / 2, ground - dy * 0.19);
      c.lineTo(left + dx / 2, ground - dy * count);
      c.stroke();
    }
    c.globalAlpha = ease(k.t / 450);
    const baseline = ground + clock * 0.98;
    label(k, k.clock(a), w, baseline, clock, 700, k.ink, 'right');
    label(k, k.clock(end), 0, baseline, clock, 700, k.ink, 'left');
    label(k, 'כל חלון הוא סוכן פעיל באותו רגע', w / 2,
      narrow ? h - font * 0.85 : baseline, font, 500, k.dim);
    c.restore();
  };
})();

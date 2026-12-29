(() => {
  const turn = 2 * Math.PI;
  function ease(x) {
    x = Math.max(0, Math.min(1, x));
    return x * x * (3 - 2 * x);
  }

  function em(c, text) {
    return c.measureText(text).width / 100;
  }

  function label(c, k, text, x, y, size, color, width, align = 'center') {
    const fit = width / Math.max(.5, em(c, text));
    size = Math.min(size, Math.max(k.portrait ? 13 : 15, fit));
    const scale = Math.min(1, fit / size);
    c.save();
    c.translate(x, y);
    c.scale(scale, 1);
    k.say(text, 0, 0, {size, weight: 700, color, align, base: 'middle'});
    c.restore();
  }

  // Join adjacent turns gradually approaching midnight, keeping most of each lap circular.
  function wind(c, radius, laps, sections, progress) {
    const track = u => Math.floor(u) + ease(((u % 1) - .63) / .37);
    const pitch = radius * .62 / (1 + track(laps));
    const depth = pitch - Math.min(.15 * pitch, 4);
    const edge = (u, inset) => {
      const r = radius - pitch * track(u) - inset;
      c.lineTo(r * Math.sin(turn * u), -r * Math.cos(turn * u));
    };
    const end = laps * progress;
    let from = 0;
    for (const s of sections) {
      const to = Math.min(end, s.end);
      if (to <= from) continue;
      const count = Math.ceil((to - from) * 144);
      c.beginPath();
      for (let i = 0; i <= count; i++) edge(Math.min(to, from + i / 144), 0);
      for (let i = count; i >= 0; i--) edge(Math.min(to, from + i / 144), depth);
      c.closePath();
      c.fillStyle = s.color;
      c.fill();
      from = to;
      if (to >= end) break;
    }
  }

  SCENES.workday = (c, b, r, k) => {
    if (k.t <= 0) return;
    const {w, h} = b;
    const {hours, tools} = r.workday;
    // Tool hours and the daily total may have been rounded separately.
    const entries = Object.entries(tools);
    const total = entries.reduce((sum, [, value]) => sum + value, 0);
    const laps = hours / 24;
    // Rounded so that the parts add up to the number in the headline: the largest fractions get the hours that are left.
    const whole = entries.map(([, value]) => Math.floor(value));
    entries.map(([, value], i) => [value - whole[i], i]).sort((x, y) => y[0] - x[0])
      .slice(0, Math.max(0, hours - whole.reduce((sum, value) => sum + value, 0))).forEach(([, i]) => whole[i]++);
    let elapsed = 0;
    const sections = entries.map(([id, value], i) => ({
      name: k.toolName(id), value: `${k.num(whole[i])} שע'`, color: k.tool(id),
      end: laps * (elapsed += value) / (total || 1)
    }));
    const n = Math.max(1, sections.length);
    const stack = k.portrait || w < h * 1.32;
    const min = w >= 700 ? 15 : 13;
    const gap = Math.min(w, h) * .045;
    const d = stack ? Math.min(w, h - gap - n * Math.min(36, h * .075)) : Math.min(h, w * .54);
    const cx = stack ? w / 2 : w - d / 2 - w * .035;
    const cy = d / 2 + (stack ? 0 : (h - d) / 2);
    const dial = Math.max(min, d * .052);
    const radius = d / 2 - dial * 1.53;
    const progress = ease(k.t / 2860);
    c.save();
    c.translate(b.x, b.y);
    c.font = '700 100px "IBM Plex Sans Hebrew", sans-serif';
    c.save();
    c.translate(cx, cy);
    c.fillStyle = k.ink;
    for (let i = 0; i < 24; i++) {
      const a = turn * i / 24;
      const show = ease((k.t - 10 * i) / 300);
      // No hour numbers: the band counts hours of work, not the time of day.
      c.save();
      c.rotate(a);
      const len = dial * (i % 6 ? .32 : .8);
      c.fillRect(-dial * .06, -radius - dial * .35, dial * .12, -len * show);
      c.restore();
    }
    wind(c, radius, laps, sections, progress);
    const core = radius * .38;
    const count = progress === 1 ? hours : Math.floor(hours * progress);
    const value = k.num(count);
    const size = Math.min(core * 1.16, core * 1.72 / Math.max(.5, em(c, k.num(hours))));
    const word = Math.max(min, core * .36);
    c.globalAlpha = ease(k.t / 360);
    label(c, k, value, 0, -word * .51, Math.max(min, size), k.ink, core * 1.72);
    label(c, k, 'שעות', 0, size * .46, word, k.ink, core * 1.36);
    c.restore();

    const left = w * (stack ? .045 : .055);
    const right = stack ? w - left : cx - d / 2 - w * .085;
    const width = right - left;
    const row = stack ? Math.min((h - d - gap) / n, width * .26) : Math.min(h * .78 / n, width * .29);
    const top = stack ? d + (h - d - row * n + gap) / 2 : (h - row * n) / 2;
    const digits = Math.max(1, ...sections.map(s => em(c, s.value)));
    const number = Math.max(min, Math.min(row * .76, width * .151, width * .34 / digits));
    const name = Math.max(min, Math.min(row * .61, width * .083));
    const swatch = Math.min(number * .7, width * .095);
    const maxNum = Math.min(width * .34, digits * number);
    sections.forEach((s, i) => {
      const enter = ease((k.t - 120 - i * 180) / 510);
      if (!enter) return;
      const y = top + (i + .5) * row;
      const x = right - swatch - width * .036;
      c.globalAlpha = enter;
      c.fillStyle = s.color;
      c.fillRect(right - swatch, y - swatch / 2, swatch, swatch);
      label(c, k, s.name, x, y, name, k.ink, x - left - maxNum - width * .04, 'right');
      label(c, k, s.value, left, y, number, k.ink, maxNum, 'left');
    });
    c.restore();
  };

  // The counter sits in a break in the ribbon, so moving marks never cross type.
  function ribbon(c, k, x, y, span, hole, thick, marks, color, start, i) {
    const half = span / 2, cut = hole / 2;
    const a = x - half, z = x + half;
    const t = k.t === Infinity ? 3200 : k.t;
    const reveal = ease((t - start) / 930);
    const tip = Math.min((half - cut) * .38, thick * .52);
    c.save();
    c.beginPath();
    c.rect(z - reveal * span, y - thick, span * reveal, 2 * thick);
    c.clip();
    c.fillStyle = color;
    if (!marks) {
      const step = Math.min(15, (half - cut) / 5);
      const dots = Math.max(2, Math.floor((half - cut) / step));
      for (let j = 0; j < dots; j++) {
        const d = j * (half - cut) / dots;
        c.fillRect(a + d, y - 1, step * .51, 2);
        c.fillRect(z - d - step * .51, y - 1, step * .51, 2);
      }
      const p = .5 + .5 * Math.cos((t - start) / 710 + i * .65);
      const dx = p * ((hole ? half - cut : span) - thick);
      c.beginPath();
      for (const left of hole ? [a, x + cut] : [a]) {
        const px = left + thick / 2 + dx;
        c.moveTo(px + thick / 2, y);
        c.arc(px, y, thick / 2, 0, turn);
      }
      c.fill();
    } else {
      const top = y - thick / 2;
      c.beginPath();
      c.moveTo(a, y);
      c.lineTo(a + tip, top);
      c.lineTo(x - cut, top);
      c.lineTo(x - cut, top + thick);
      c.lineTo(a + tip, top + thick);
      c.closePath();
      c.rect(x + cut, top, half - cut, thick);
      c.fill();
      c.clip();
      const pitch = span / marks;
      const r = Math.min(pitch * .24, thick * .32);
      const phase = ((t - start) / 7600 + i * .19) % 1;
      c.fillStyle = k.bg;
      for (let j = 0; j < marks; j++) {
        const px = z - span * ((j / marks + phase) % 1);
        if (thick < 9) {
          c.fillRect(px - r, y - r, 2 * r, 2 * r);
          continue;
        }
        c.beginPath();
        c.moveTo(px, y - r);
        c.lineTo(px - r * .78, y);
        c.lineTo(px, y + r);
        c.lineTo(px + r * .64, y + r);
        c.lineTo(px - r * .14, y);
        c.lineTo(px + r * .64, y - r);
        c.fill();
      }
    }
    c.restore();
  }

  SCENES.handoffs = (c, b, r, k) => {
    if (k.t <= 0) return;
    const {w, h} = b;
    const {pairs, advicePairs = []} = r.agents;
    const all = pairs.concat(advicePairs);
    if (!all.length) return;
    const min = w >= 700 ? 15 : 13;
    const max = Math.max(1, ...pairs.map(p => p.n));
    c.save();
    c.translate(b.x, b.y);
    c.font = '700 100px "IBM Plex Sans Hebrew", sans-serif';
    const longest = Math.max(1, ...all.map(p => Math.max(em(c, p.a), em(c, p.b))));
    const units = all.length + (pairs.length ? .68 : 0) + (advicePairs.length ? .8 : 0);
    const row = Math.min(h / units, w * .34, h * .53);
    // Narrow or sparse layouts give each ribbon a full line below its labels.
    const split = k.portrait || w < 480 || row > w * .102;
    const font = Math.max(min, Math.min(row * (split ? .45 : .64), w * (split ? .31 : .25) / longest));
    const side = Math.min(w * .265, longest * font * 1.06);
    const gap = Math.min(w * .03, row * .54);
    const span = w * .97 - (split ? 0 : 2 * (gap + side));
    const x = w / 2;
    const delay = Math.min(255, 1890 / Math.max(1, all.length - 1));
    const limit = split ? .33 : .83;
    let top = (h - row * units) / 2;
    all.forEach((p, i) => {
      const start = i * delay;
      if (k.t < start) return;
      const local = k.t - start;
      const advice = i >= pairs.length;
      const hero = !advice && !i;
      const color = hero ? k.key : k.ink;
      const amount = Math.sqrt(p.n / max);
      const thick = advice ? Math.min(11, row * .22) : 4 + amount * (row * limit - 4);
      const name = hero ? font * 1.2 : font;
      const value = k.num(p.n);
      const regular = split ? .37 + amount * .19 : .45 + amount * .41;
      const natural = row * (hero ? (split ? .87 : 1.32) : advice ? .49 : regular);
      const digits = Math.max(.5, em(c, value));
      const size = Math.max(min, Math.min(natural, span * (split ? .31 : .46) / digits));
      const width = Math.min(span * .46, size * digits);
      const hole = split ? 0 : width + Math.min(row * .5, span * .105);
      if (i === pairs.length) {
        c.globalAlpha = ease(local / 270);
        label(c, k, 'עצה', x, top + row * .41, Math.max(min, row * .47), k.ink, span);
        top += row * .8;
      }
      const height = row * (hero ? 1.68 : 1);
      const y = top + height * (split ? .255 : .5);
      const bandY = split ? top + height * .745 : y;
      const right = split ? x + span / 2 : x + span / 2 + gap;
      const room = split ? (span - width) / 2 - gap : side;
      c.globalAlpha = ease(local / 220);
      label(c, k, p.a, right, y, name, k.ink, room, split ? 'right' : 'left');
      c.globalAlpha = 1;
      const marks = advice ? 0 : Math.min(p.n, Math.max(2, Math.round(amount * Math.min(13, span / 25))));
      ribbon(c, k, x, bandY, span, hole, thick, marks, color, start, i);
      c.globalAlpha = ease((local - 215) / 315);
      label(c, k, value, x, y, size, color, width);
      c.globalAlpha = ease((local - 610) / 260);
      label(c, k, p.b, w - right, y, name, k.ink, room, split ? 'left' : 'right');
      top += height;
    });
    c.restore();
  };
})();

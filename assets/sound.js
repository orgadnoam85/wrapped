const Sound = (() => {
  const Audio = globalThis.AudioContext || globalThis.webkitAudioContext;
  const beat = 60 / 110, unit = beat / 4, output = .50; // Trim the compressor's makeup gain.
  function hash(n) {
    n = Math.imul(n ^ (n >>> 16), 0x45d9f3b);
    n = Math.imul(n ^ (n >>> 16), 0x45d9f3b);
    return ((n ^ (n >>> 16)) >>> 0) / 4294967296;
  }
  const hz = n => 440 * 2 ** ((n - 69) / 12);
  // D6/9, Dmaj9/F#, G6/9, A13, and the closing tonic.
  const chords = [[38,45,[57,64,66,71]], [42,45,[57,61,64,74]], [43,50,[59,62,64,69]],
    [33,40,[55,61,64,66]], [38,45,[54,57,64,71]]];
  const hook = [[[1,66,1],[3,66,1],[6,69,2],[9,71,4],[14,64,2]],
    [[1,66,1],[3,66,1],[6,69,2],[9,73,4],[14,69,2]],
    [[1,67,1],[3,67,1],[6,71,2],[9,74,4],[14,69,2]],
    [[0,69,3],[4,67,2],[7,66,2],[10,64,2],[14,61,2]], [[0,62,6],[7,66,3],[11,64,2],[14,62,3]]];
  // Kick, clap, and hats on a swung 16th-note grid.
  const drums = {open:[[0],[],[10]], bright:[[0,7,10],[4,12],[2,6,10,14,15]], deep:[[],[],[]],
    night:[[0,11],[8],[6,14]], rush:[[0,3,7,10,14],[4,12],[2,5,6,9,10,13,14,15]], end:[[],[],[]]};
  let live, timer, stopping, playing = false, next, step = 0, entered = 0, queued;
  let scene = {mood:'open', lift:0}, pending;
  function setup(c) {
    const sum = c.createGain(), room = c.createConvolver(), wet = c.createGain();
    const comp = c.createDynamicsCompressor(), master = c.createGain();
    comp.threshold.value = -18; comp.knee.value = 10; comp.ratio.value = 2.5;
    comp.attack.value = .006; comp.release.value = .12; master.gain.value = 0;
    sum.connect(comp).connect(master).connect(c.destination);
    room.connect(wet).connect(sum); wet.gain.value = .19;
    const impulse = c.createBuffer(2, Math.ceil(c.sampleRate * .23), c.sampleRate);
    for (let ch = 0; ch < 2; ch++) {
      const data = impulse.getChannelData(ch);
      for (let k = 0; k < data.length; k++) data[k] = (2 * hash(k + ch * 17371) - 1) * (1 - k / data.length) ** 4 * (1 - Math.exp(-k / 160));
    }
    room.buffer = impulse;
    const noise = c.createBuffer(1, Math.ceil(c.sampleRate * .5), c.sampleRate);
    const data = noise.getChannelData(0);
    for (let k = 0; k < data.length; k++) data[k] = 2 * hash(k + 697) - 1;
    const mallet = c.createPeriodicWave(new Float32Array(7), new Float32Array([0,1,.32,.18,.08,0,.026]));
    return {c, sum, room, master, noise, mallet};
  }
  function voice(g, source, t, length, level, attack, release, filter, pan = 0, room = false, offset = 0) {
    const env = g.c.createGain(), nodes = [source, env];
    let tail = source;
    if (filter) { tail = tail.connect(filter); nodes.push(filter); }
    tail = tail.connect(env);
    if (pan) { const stereo = g.c.createStereoPanner(); stereo.pan.value = pan; tail = tail.connect(stereo); nodes.push(stereo); }
    tail.connect(g.sum);
    if (room) tail.connect(g.room);
    const end = t + length + release;
    env.gain.setValueAtTime(0, t);
    env.gain.linearRampToValueAtTime(level, t + attack);
    env.gain.exponentialRampToValueAtTime(Math.max(.0001, level * .36), t + length);
    env.gain.exponentialRampToValueAtTime(.00008, end - .003);
    env.gain.linearRampToValueAtTime(0, end);
    source.onended = () => nodes.forEach(node => node.disconnect());
    source.start(t, offset); source.stop(end); g.queued?.push(source);
  }
  function tone(g, t, note, length, level, type, pan = 0, dark = false, glide = 0) {
    const osc = g.c.createOscillator(), filter = g.c.createBiquadFilter();
    const pad = type === 'pad', bass = type === 'bass', rise = type === 'rise';
    if (pad || bass) osc.type = 'triangle'; else osc.setPeriodicWave(g.mallet);
    osc.frequency.setValueAtTime(hz(note), t);
    if (glide) osc.frequency.exponentialRampToValueAtTime(hz(note + glide), t + length);
    filter.frequency.setValueAtTime(bass ? 520 : dark ? 940 : pad ? 1550 : 2900, t);
    if (!bass && !pad && !rise) filter.frequency.exponentialRampToValueAtTime(dark ? 530 : 960, t + length);
    voice(g, osc, t, length, level, pad ? .14 : rise ? .24 : .009, pad ? .34 : bass ? .085 : .105, filter, pan, !bass);
  }
  function kick(g, t, level) {
    const osc = g.c.createOscillator();
    osc.frequency.setValueAtTime(126, t);
    osc.frequency.exponentialRampToValueAtTime(49, t + .047);
    voice(g, osc, t, .063, level, .004, .092);
  }
  function dust(g, t, freq, length, level, pan, seed, room = false) {
    const source = g.c.createBufferSource(), filter = g.c.createBiquadFilter();
    source.buffer = g.noise; filter.type = freq > 4000 ? 'highpass' : 'bandpass';
    filter.frequency.value = freq; filter.Q.value = room ? .75 : .55;
    voice(g, source, t, length, level, .003, .036, filter, pan, room, hash(seed) * .27);
  }
  function play(g, t, s, bar, {mood, lift}, age) {
    const end = mood === 'end', open = mood === 'open', deep = mood === 'deep';
    const night = mood === 'night', rush = mood === 'rush', full = rush || mood === 'bright';
    const phrase = end ? (age === 0 ? 3 : 4) : bar % 4;
    const [root, fifth, notes] = chords[phrase], [kicks, claps, hats] = drums[mood];
    const seed = 37 + bar * 16 + s, feel = hash(seed), level = .92 + .16 * feel;
    t += .005 * feel;
    if (kicks.includes(s) && (!open || bar % 2 === 0)) kick(g, t, level * (rush ? .25 : full ? .225 : night ? .17 : .12));
    if (claps.includes(s)) {
      const gain = level * (night ? .076 : rush ? .125 : .105), cutoff = night ? 1120 : 1830;
      dust(g, t, cutoff, .015, gain * .63, -.12, seed, true);
      dust(g, t + .017, cutoff * 1.2, .047, gain, .12, seed + 91, true);
    }
    if (hats.includes(s)) dust(g, t, night ? 3400 : rush ? 6900 : 6200, s === 14 ? .036 : .014,
      level * (rush ? .061 : full ? .038 : .022) * (s % 2 ? .67 : 1), s % 4 === 2 ? .29 : -.22, seed + 13);
    if (rush && [5,11,15].includes(s)) dust(g, t + .008, 2820, .019, .037, -.38, seed + 597, true);
    if (s === 0 || (!open && !end && (s === 8 || (full && s === 13))))
      tone(g, t, s === 13 ? fifth : root, s === 0 ? (full ? .43 : .76) : s === 8 && !full ? .53 : .16,
        level * (full ? .17 : night || deep ? .148 : .105), 'bass');
    if (!deep && (!end || age < 2 || age % 2 === 0) && (s === 0 || (rush && s === 10))) notes.forEach((note, j) => {
      tone(g, t + j * .023, note, s ? .59 : end ? 1.26 : open ? .70 : .96,
        (night ? .027 : rush ? .035 : .026) * (j === 3 ? .75 : 1), 'pad', j * .34 - .51, night);
    });
    const melody = end && age === 0 ? [[3,66,3],[10,64,3],[14,61,2]] : hook[phrase];
    melody.forEach(([at, note, length], j) => {
      if (s !== at || (open && ![0,2].includes(j)) || (deep && j !== 3) || (night && j % 2) || (end && age > 1 && (age % 2 || j > 0))) return;
      const gain = full ? .137 + lift * .016 : open ? .086 : night ? .079 : deep ? .070 : .104;
      tone(g, t, note - (night ? 12 : 0), length * unit, gain * level * (j === 1 ? .7 : 1), 'pluck', j % 2 ? .17 : -.12, night || deep);
      if (rush && (j === 3 || j === 4)) tone(g, t + .013, note + 12, length * unit * .7, .035, 'pluck', .44);
    });
  }

  // Keep the grid anchored to the audio clock, dropping ticks that already passed.
  function pump() {
    const now = live.c.currentTime;
    next ??= now + .04;
    if (queued && queued[0] < now + .004) queued = undefined;
    while (next < now + .2) {
      const bar = Math.floor(step / 16), s = step % 16, t = next + (s % 2 ? .022 : 0);
      if (t >= now + .004) {
        if (!s) {
          queued = [next, step, scene, entered, []];
          if (pending) { if (pending.mood !== scene.mood) entered = bar; scene = pending; pending = undefined; }
        }
        live.queued = queued?.[4]; play(live, t, s, bar, scene, bar - entered);
      }
      step++; next += unit;
    }
    live.queued = undefined; timer = setTimeout(pump, 50);
  }
  let ramp = [0,0,0,0];
  function fade(to, length) {
    const t = live.c.currentTime, gain = live.master.gain, [at, until, from, target] = ramp;
    const value = t >= until ? target : from + (target - from) * (t - at) / (until - at);
    gain.cancelScheduledValues(t); gain.setValueAtTime(length ? value : to, t);
    if (length) gain.linearRampToValueAtTime(to, t + length);
    ramp = [t,t + length,value,to];
  }
  function pause() { clearTimeout(timer); timer = undefined; live.c.suspend().catch(() => {}); }
  function wake() {
    if (document.hidden) return;
    live.c.resume().then(() => { if ((playing || stopping) && !document.hidden && !timer) pump(); }).catch(() => {});
  }
  if (Audio) document.addEventListener('visibilitychange', () => {
    if (live && document.hidden) pause(); else if (playing) wake();
  });

  return {
    start() {
      if (!Audio || playing) return;
      if (!live) { try { live = setup(new Audio()); } catch { return; } }
      clearTimeout(stopping); stopping = undefined; playing = true; fade(output, 1); wake();
    },
    stop() {
      if (!playing) return;
      playing = false; fade(0, .3);
      stopping = setTimeout(() => { stopping = undefined; fade(0, 0); pause(); }, 310);
    },
    slide(i, n, mood) {
      if (!Audio || !Object.hasOwn(drums, mood)) return;
      pending = {mood, lift: Math.min(1, Math.max(0, i / Math.max(1, n - 1) || 0))};
      // Replace notes queued before an upcoming bar that has yet to sound.
      if (queued && queued[0] >= live.c.currentTime + .004) {
        [next, step, scene, entered] = queued;
        for (const source of queued[4]) source.stop(live.c.currentTime);
        queued = undefined;
        if (timer) { clearTimeout(timer); pump(); }
      }
    },
    hit(name) {
      if (!Sound.on) return;
      const t = live.c.currentTime + .012;
      if (name === 'pop') tone(live, t, 76, .066, .065, 'pluck', .29);
      if (name === 'rise') tone(live, t, 64, 1.08, .061, 'rise', -.23, false, 12);
      if (name === 'land') { tone(live, t, 57, .22, .085, 'pluck', -.18); tone(live, t + .025, 76, .24, .063, 'pluck', .2); }
    },
    get on() { return playing && live.c.state === 'running' && !document.hidden; }
  };
})();

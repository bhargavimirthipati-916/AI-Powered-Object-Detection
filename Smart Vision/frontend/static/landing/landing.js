/* Sightline: page behaviour for the landing page.
   The scrollcraft engine owns the legs (opacity, crossfades) and the copy windows.
   This file owns three things the engine does not: one shared camera over the photo,
   the detection layer's timing, and the "Close your eyes" control. */
(function () {
  'use strict';

  var docEl = document.documentElement;
  var reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Leg weights in viewport-heights; must match data-sc-w in landing.html.
  var W = [1.2, 1.2, 2.2, 1.1, 1.1, 1.2];
  var C0 = [], run = 0;
  W.forEach(function (w) { C0.push(run); run += w; });
  var TOTAL = run; // 8.0

  var clamp = function (x, a, b) { return x < a ? a : x > b ? b : x; };
  var smooth = function (x) { x = clamp(x, 0, 1); return x * x * (3 - 2 * x); };
  var ramp = function (t, a, b) { return smooth((t - a) / (b - a)); };
  var lerp = function (a, b, k) { return a + (b - a) * k; };

  // Camera path: [track t (vh), centre x, centre y (0..1 of the photo), zoom]
  var KEYS = [
    [0.0, 0.50, 0.50, 1.00],
    [1.2, 0.50, 0.53, 1.07],
    [1.6, 0.50, 0.50, 1.00],
    [2.4, 0.50, 0.49, 1.03],
    [3.1, 0.50, 0.48, 1.04],
    [4.5, 0.50, 0.47, 1.08],
    [4.8, 0.53, 0.49, 1.16],
    [5.3, 0.58, 0.52, 1.45],
    [5.7, 0.58, 0.52, 1.52],
    [6.2, 0.45, 0.58, 1.16],
    [6.8, 0.47, 0.56, 1.09],
    [7.5, 0.50, 0.51, 1.02],
    [8.0, 0.50, 0.50, 1.00]
  ];
  function camAt(t) {
    for (var i = 1; i < KEYS.length; i++) {
      if (t <= KEYS[i][0]) {
        var a = KEYS[i - 1], b = KEYS[i];
        var k = smooth((t - a[0]) / Math.max(b[0] - a[0], 1e-6));
        return [lerp(a[1], b[1], k), lerp(a[2], b[2], k), lerp(a[3], b[3], k)];
      }
    }
    var z = KEYS[KEYS.length - 1];
    return [z[1], z[2], z[3]];
  }

  // ---- geometry (measured, never read on scroll) ----
  var hudVf = document.querySelector('.hud .vf');
  var hudCam = hudVf && hudVf.querySelector('.cam');
  var vfW = 1, vfH = 1, camW = 1, camH = 1;
  function measure() {
    if (!hudVf) return;
    vfW = hudVf.offsetWidth; vfH = hudVf.offsetHeight;
    camW = hudCam.offsetWidth; camH = hudCam.offsetHeight;
  }

  // ---- detection layer ----
  var q = function (s) { return document.querySelector(s); };
  var objs = q('.hud__objs'), tags = q('.hud__tags'), hush = q('.hud__hush');
  var caution = q('.hud__caution'), ocr = q('.hud__ocr');
  var objBoxes = objs ? objs.querySelectorAll('.box[pathLength]') : [];
  var hazBox = caution ? caution.querySelector('.box') : null;
  var ocrBoxes = ocr ? ocr.querySelectorAll('.box[pathLength]') : [];

  function draw(el, k) { el.style.strokeDashoffset = reduce ? '0' : (1 - k).toFixed(4); }

  function hud(t) {
    var i;
    for (i = 0; i < objBoxes.length; i++) draw(objBoxes[i], ramp(t, 1.3 + i * 0.09, 1.75 + i * 0.09));
    objs.style.opacity = (ramp(t, 1.25, 1.35) * (1 - ramp(t, 2.3, 2.5))).toFixed(3);
    tags.style.opacity = (ramp(t, 1.65, 1.9) * (1 - ramp(t, 2.25, 2.45))).toFixed(3);
    // authored silence before the peak: the frame goes quiet, nothing is written
    hush.style.opacity = (0.78 * ramp(t, 2.3, 2.5) * (1 - ramp(t, 2.75, 3.05))).toFixed(3);
    draw(hazBox, ramp(t, 2.85, 3.2));
    caution.style.opacity = (ramp(t, 2.8, 2.9) * (1 - ramp(t, 4.45, 4.7))).toFixed(3);
    for (i = 0; i < ocrBoxes.length; i++) draw(ocrBoxes[i], ramp(t, 4.95 + i * 0.08, 5.3 + i * 0.08));
    ocr.style.opacity = (ramp(t, 4.9, 5.0) * (1 - ramp(t, 5.65, 5.85))).toFixed(3);
  }

  // ---- route map ----
  var stops = Array.prototype.slice.call(document.querySelectorAll('.route button'));
  var current = 0;
  function setLeg(k) {
    if (k === current) return;
    current = k;
    stops.forEach(function (b, i) {
      if (i === k) b.setAttribute('aria-current', 'step'); else b.removeAttribute('aria-current');
      b.parentNode.classList.toggle('is-past', i < k);
    });
  }
  function legAt(t) { var k = 0; for (var i = 0; i < C0.length; i++) if (t >= C0[i] - 0.08) k = i; return k; }
  var trackT = function () { return clamp(scrollY / Math.max(innerHeight, 1), 0, TOTAL); };
  addEventListener('sc:waypoint', function (e) { setLeg(e.detail.index); });
  // Where each stop lands: the middle of its leg, the first and last at the ends.
  var LAND = [0, 1.8, 3.6, 5.25, 6.3, TOTAL];
  stops.forEach(function (b, i) {
    b.addEventListener('click', function () {
      scrollTo({ top: Math.round(LAND[i] * innerHeight), behavior: reduce ? 'auto' : 'smooth' });
    });
  });

  // ---- the frame ----
  var ticking = false;
  function frame() {
    ticking = false;
    var t = trackT();
    setLeg(legAt(t));
    var c = reduce ? [0.5, 0.5, 1] : camAt(t);
    var s = c[2];
    var mx = Math.max(0, (camW * s - vfW) / 2), my = Math.max(0, (camH * s - vfH) / 2);
    var x = clamp((0.5 - c[0]) * camW * s, -mx, mx);
    var y = clamp((0.5 - c[1]) * camH * s, -my, my);
    var st = docEl.style;
    st.setProperty('--cam-x', x.toFixed(1) + 'px');
    st.setProperty('--cam-y', y.toFixed(1) + 'px');
    st.setProperty('--cam-s', s.toFixed(4));
    // far plane drifts against the camera, much slower: depth, not sliding
    st.setProperty('--amb-x', (reduce ? 0 : -x * 0.06).toFixed(1) + 'px');
    st.setProperty('--amb-y', (reduce ? 0 : -y * 0.06 - t * 6).toFixed(1) + 'px');
    // nearest plane: the brackets close in as the blur resolves
    st.setProperty('--br-s', (reduce ? 1 : 1.07 - 0.07 * ramp(t, 0, 1.4)).toFixed(4));
    // the close: the frame shrinks up to make room for the shutter plate
    st.setProperty('--vf-s', (1 - 0.2 * ramp(t, 6.85, 7.6)).toFixed(4));
    st.setProperty('--route-p', (t / TOTAL).toFixed(4));
    if (objs) hud(t);
  }
  function request() { if (!ticking) { ticking = true; requestAnimationFrame(frame); } }
  addEventListener('scroll', request, { passive: true });
  addEventListener('resize', function () { measure(); request(); });

  // ---- signature: close your eyes ----
  // Each line is the assistant's real output for that frame (see BRIEF.md).
  var SAY = [
    { where: 'Blur', lang: 'en', text: 'I could not confidently identify any objects in this view.' },
    { where: 'Objects', lang: 'en', text: '3 people are visible: 1 on the left, 1 on the right and 1 ahead. Possibly 1 more person on the left.' },
    { where: 'Caution', lang: 'en', text: 'Caution: a bus appears close in the camera view, ahead. Please confirm with your cane, guide dog or another person.' },
    { where: 'Text', lang: 'en', text: '2 pieces of text were too unclear to read and were skipped. The text says: elecricamEMTe. 10 cero. emisiones.' },
    { where: 'Telugu', lang: 'te', text: 'జాగ్రత్త: ముందు ఒక బస్సు కెమెరా దృశ్యంలో దగ్గరగా ఉన్నట్లు కనిపిస్తోంది.',
      en: 'Caution: a bus appears close in the camera view, ahead.' },
    { where: 'Start', lang: 'en', text: 'This is an assistive prototype. It is not a replacement for a white cane, guide dog, or human assistance, and it cannot measure exact distances.' }
  ];

  var btn = q('.eyes'), dark = q('.dark');
  var dWhere = q('.dark__where'), dSaid = q('.dark__said'), dNote = q('.dark__note');
  var synth = window.speechSynthesis;
  var open = false, latched = false;

  function voiceFor(lang) {
    if (!synth) return null;
    var vs = synth.getVoices().filter(function (v) { return v.lang && v.lang.toLowerCase().indexOf(lang) === 0; });
    if (lang === 'en') {
      var local = vs.filter(function (v) { return v.localService; });
      if (local.length) vs = local;
    }
    return vs[0] || null;
  }

  function closeEyes() {
    if (open) return;
    open = true;
    // read the position now: rAF can be throttled, the scroll offset never is
    setLeg(legAt(trackT()));
    var line = SAY[current] || SAY[0];
    var lang = line.lang, text = line.text, note = 'Release Space, press Esc, or press the button again to open your eyes.';
    dWhere.textContent = 'The assistant, on this frame · ' + line.where;
    dSaid.textContent = line.text;
    dSaid.setAttribute('lang', line.lang);
    if (!synth) {
      note = 'This browser cannot speak, so the answer is shown instead. ' + note;
    } else if (lang === 'te' && !voiceFor('te')) {
      lang = 'en'; text = line.en;
      note = 'No Telugu voice in this browser, so it speaks the English. Microsoft Edge has Telugu voices. ' + note;
    }
    dNote.textContent = note;
    dark.hidden = false;
    requestAnimationFrame(function () { dark.classList.add('is-on'); });
    btn.setAttribute('aria-pressed', 'true');
    if (synth) {
      synth.cancel();
      var u = new SpeechSynthesisUtterance(text);
      u.lang = lang === 'te' ? 'te-IN' : 'en-US';
      var v = voiceFor(lang);
      if (v) u.voice = v;
      u.rate = 0.95;
      synth.speak(u);
    }
  }
  function openEyes() {
    if (!open) return;
    open = false; latched = false;
    if (synth) synth.cancel();
    dark.classList.remove('is-on');
    btn.setAttribute('aria-pressed', 'false');
    setTimeout(function () { if (!open) dark.hidden = true; }, reduce ? 0 : 360);
  }

  if (btn) {
    btn.addEventListener('click', function () {
      if (open) openEyes(); else { closeEyes(); latched = true; }
    });
  }
  var typing = function (el) { return el && (/^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName) || el.isContentEditable); };
  addEventListener('keydown', function (e) {
    if (e.key === 'Escape') { openEyes(); return; }
    if (e.code !== 'Space' || typing(e.target)) return;
    e.preventDefault();
    if (!e.repeat && !open) closeEyes();
  });
  addEventListener('keyup', function (e) {
    if (e.code !== 'Space' || typing(e.target)) return;
    e.preventDefault();
    if (!latched) openEyes();
  });
  if (synth && 'onvoiceschanged' in synth) synth.onvoiceschanged = function () {};

  // ---- boot ----
  window.ScrollCraft && ScrollCraft.mount(document.body);
  measure();
  frame();
  // The engine sizes the scroll track once at mount; re-measure when layout settles.
  function relayout() { dispatchEvent(new Event('resize')); }
  addEventListener('load', relayout);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(relayout);
})();

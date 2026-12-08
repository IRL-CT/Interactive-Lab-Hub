/* Fit the complete live play surface. Never resize camera frames or game coordinates. */
(function () {
  'use strict';
  if (new URLSearchParams(location.search).get('mock') === '1') return;
  const main = document.querySelector('main');
  document.documentElement.classList.add('fixed-game');
  document.body.classList.add('fixed-game');
  let pending = false;
  function fit() {
    pending = false;
    const viewport = window.visualViewport;
    const width = viewport ? viewport.width : window.innerWidth;
    const height = viewport ? viewport.height : window.innerHeight;
    const gutter = 12;
    const availableWidth = Math.max(1, width - gutter * 2);
    const availableHeight = Math.max(1, height - gutter * 2);
    // Keep the two-player boards legible in narrow windows; fit as a whole below
    // their minimum useful width, rather than stacking controls off screen.
    const minimum = document.getElementById('puzzle-connection') ? 900 : 760;
    const maximum = document.getElementById('puzzle-connection') ? 1440 : 1280;
    main.style.width = Math.max(minimum, Math.min(maximum, availableWidth)) + 'px';
    // Center inside the visible viewport, including browser zoom/pan offsets.
    main.style.left = ((viewport?.offsetLeft || 0) + width / 2) + 'px';
    main.style.top = ((viewport?.offsetTop || 0) + height / 2) + 'px';
    const naturalHeight = Math.max(main.offsetHeight, main.scrollHeight);
    const scale = Math.min(1, availableWidth / main.offsetWidth, availableHeight / naturalHeight);
    main.style.setProperty('--screen-scale', String(scale));
  }
  function schedule() {
    if (!pending) { pending = true; requestAnimationFrame(fit); }
  }
  if (typeof ResizeObserver !== 'undefined') new ResizeObserver(schedule).observe(main);
  window.addEventListener('resize', schedule);
  window.visualViewport?.addEventListener('resize', schedule);
  window.visualViewport?.addEventListener('scroll', schedule);
  window.addEventListener('load', schedule);
  document.fonts?.addEventListener('loadingdone', schedule);
  document.fonts?.ready.then(schedule);
  fit();
})();

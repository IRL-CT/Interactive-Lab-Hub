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
    // Keep the two-player boards legible in narrow windows; fit as a whole below
    // their minimum useful width, rather than stacking controls off screen.
    const minimum = document.getElementById('puzzle-connection') ? 900 : 760;
    main.style.width = Math.max(minimum, Math.min(1280, width)) + 'px';
    const scale = Math.min(1, width / main.offsetWidth, height / main.offsetHeight);
    main.style.setProperty('--screen-scale', String(scale));
  }
  function schedule() {
    if (!pending) { pending = true; requestAnimationFrame(fit); }
  }
  new ResizeObserver(schedule).observe(main);
  window.addEventListener('resize', schedule);
  window.visualViewport?.addEventListener('resize', schedule);
  document.fonts?.ready.then(schedule);
  fit();
})();

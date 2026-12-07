/* =========================================================
   Oliver Muñoz Photography: shared site script
   Everything runs inside one function so nothing collides
   with the small inline menu script on each page.
   ========================================================= */
(function () {
  'use strict';

  const reduceMotion =
    window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* ---------------------------------------------------------
     1. Section fade-in (kept from the previous version)
     --------------------------------------------------------- */
  const sections = document.querySelectorAll('.section');
  if ('IntersectionObserver' in window) {
    const observer = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        if (entry.isIntersecting) entry.target.classList.add('visible');
      });
    }, { threshold: 0.1 });
    sections.forEach(sec => observer.observe(sec));
  } else {
    sections.forEach(sec => sec.classList.add('visible'));
  }

  /* ---------------------------------------------------------
     2. Highlight the current page in the navigation
     --------------------------------------------------------- */
  (function () {
    const clean = s => (s || '').replace(/\.html$/, '') || 'index';
    const current = clean(location.pathname.split('/').pop());
    document.querySelectorAll('nav a, .mobile-menu a').forEach(a => {
      if (clean(a.getAttribute('href')) === current) a.classList.add('active');
    });
  })();

  /* ---------------------------------------------------------
     3. Images fade in as soon as they have loaded
     --------------------------------------------------------- */
  document
    .querySelectorAll('.container img, .category-card img, .strip-item img, .about-image img, .hero-bg')
    .forEach(img => {
      img.classList.add('fade-img');
      const done = () => img.classList.add('loaded');
      if (img.complete) {
        done();                       // already cached: show immediately
      } else {
        img.addEventListener('load', done, { once: true });
        img.addEventListener('error', done, { once: true });  // never leave a broken image invisible
      }
    });

  /* ---------------------------------------------------------
     4. Header: hides when scrolling down, returns when scrolling up
     --------------------------------------------------------- */
  const header = document.querySelector('header');
  if (header) {
    const menu = document.getElementById('mobileMenu');
    let lastY = window.scrollY;
    let ticking = false;

    const update = () => {
      ticking = false;
      if (document.documentElement.classList.contains('lb-open')) return;

      const maxY = Math.max(document.documentElement.scrollHeight - window.innerHeight, 0);
      const y = Math.min(Math.max(window.scrollY, 0), maxY);   // ignore iOS rubber-band overscroll
      const delta = y - lastY;
      const menuOpen = menu && menu.style.display === 'flex';

      if (y < 80 || menuOpen) {
        header.classList.remove('header-hidden');
      } else if (delta > 6) {
        header.classList.add('header-hidden');
      } else if (delta < -6) {
        header.classList.remove('header-hidden');
      }
      if (Math.abs(delta) > 6 || y < 80) lastY = y;
    };

    window.addEventListener('scroll', () => {
      if (!ticking) {
        ticking = true;
        window.requestAnimationFrame(update);
      }
    }, { passive: true });

    // keyboard users tabbing into the header should always see it
    header.addEventListener('focusin', () => header.classList.remove('header-hidden'));
  }

  /* ---------------------------------------------------------
     5. Lightbox (built automatically on pages with a .gallery)
        - swipe left/right on touch screens, swipe down to close
        - arrow keys / Escape on desktop
        - counter + caption (from the image alt text)
        - preloads the next and previous image
     --------------------------------------------------------- */
  const galleryImgs = Array.from(document.querySelectorAll('.gallery img'));

  if (galleryImgs.length) {
    const lb = document.createElement('div');
    lb.id = 'lightbox';
    lb.setAttribute('role', 'dialog');
    lb.setAttribute('aria-modal', 'true');
    lb.setAttribute('aria-label', 'Image viewer');
    lb.innerHTML =
      '<button id="close-btn" type="button" aria-label="Close">&times;</button>' +
      '<button id="prev-btn" class="nav-btn" type="button" aria-label="Previous image">&#10094;</button>' +
      '<img id="lightbox-img" alt="">' +
      '<button id="next-btn" class="nav-btn" type="button" aria-label="Next image">&#10095;</button>' +
      '<div class="lb-counter" aria-hidden="true"></div>' +
      '<div class="lb-caption"></div>';
    document.body.appendChild(lb);

    const lbImg = lb.querySelector('#lightbox-img');
    const closeBtn = lb.querySelector('#close-btn');
    const prevBtn = lb.querySelector('#prev-btn');
    const nextBtn = lb.querySelector('#next-btn');
    const counter = lb.querySelector('.lb-counter');
    const caption = lb.querySelector('.lb-caption');

    const total = galleryImgs.length;

    // Keep the photo as large as possible: reserve only the height the caption
    // really needs (it can wrap to two lines on a phone), not a fixed guess.
    const fitToCaption = () => {
      const h = caption.offsetHeight;
      const bottom = parseFloat(getComputedStyle(caption).bottom) || 0;
      lb.style.setProperty('--lb-bottom', (h ? h + bottom + 10 : 16) + 'px');
    };
    if ('ResizeObserver' in window) new ResizeObserver(fitToCaption).observe(caption);
    window.addEventListener('resize', fitToCaption);
    const pad = n => String(n).padStart(2, '0');
    let index = 0;
    let token = 0;       // lets a newer request cancel an older one (fast swiping)
    let lastFocus = null;

    const thumbOf = el => el.currentSrc || el.src;               // small version shown in the grid
    const fullOf = el => el.dataset.full || thumbOf(el);          // big version for the lightbox
    const wrap = i => (i + total) % total;
    const wait = ms => new Promise(resolve => setTimeout(resolve, ms));

    function preload(i) {
      const p = new Image();
      p.src = fullOf(galleryImgs[wrap(i)]);
    }

    function show(i) {
      index = wrap(i);
      const el = galleryImgs[index];
      const mine = ++token;
      const full = fullOf(el);
      const thumb = thumbOf(el);

      lbImg.classList.add('lb-fading');

      // start loading the big photo right away
      const loader = new Image();
      const fullReady = new Promise(resolve => {
        loader.onload = resolve;
        loader.onerror = resolve;
      });
      loader.src = full;

      // wait for the fade-out, and give the big photo a moment (already cached
      // when it was preloaded). If it is slow, show the grid version first.
      const fadeOut = wait(reduceMotion ? 0 : 140);
      const patience = Promise.race([fullReady, wait(450)]);

      Promise.all([fadeOut, patience]).then(() => {
        if (mine !== token) return;             // a newer image was requested meanwhile

        const fullOk = loader.complete && loader.naturalWidth > 0;
        lbImg.src = fullOk ? full : thumb;
        lbImg.alt = el.alt || '';
        counter.textContent = pad(index + 1) + ' / ' + pad(total);
        caption.textContent = el.alt || '';
        fitToCaption();

        const reveal = () => window.requestAnimationFrame(() => lbImg.classList.remove('lb-fading'));
        if (lbImg.decode) lbImg.decode().then(reveal, reveal); else reveal();

        // slow connection: swap in the sharp version as soon as it has arrived
        if (!fullOk) {
          fullReady.then(() => {
            if (mine !== token || !(loader.naturalWidth > 0)) return;
            const swap = () => { if (mine === token) lbImg.src = full; };
            if (loader.decode) loader.decode().then(swap, swap); else swap();
          });
        }

        preload(index + 1);
        preload(index - 1);
      });
    }

    function open(i) {
      lastFocus = document.activeElement;
      lb.classList.add('active');
      document.documentElement.classList.add('lb-open');
      show(i);
      closeBtn.focus({ preventScroll: true });
    }

    function close() {
      token++;                                  // cancel anything still loading
      lb.classList.remove('active');
      document.documentElement.classList.remove('lb-open');
      if (lastFocus && lastFocus.focus) lastFocus.focus({ preventScroll: true });
    }

    galleryImgs.forEach((el, i) => el.addEventListener('click', () => open(i)));
    nextBtn.addEventListener('click', e => { e.stopPropagation(); show(index + 1); });
    prevBtn.addEventListener('click', e => { e.stopPropagation(); show(index - 1); });
    closeBtn.addEventListener('click', e => { e.stopPropagation(); close(); });
    lb.addEventListener('click', e => { if (e.target === lb) close(); });   // click the dark background

    document.addEventListener('keydown', e => {
      if (!lb.classList.contains('active')) return;
      if (e.key === 'ArrowRight') show(index + 1);
      else if (e.key === 'ArrowLeft') show(index - 1);
      else if (e.key === 'Escape') close();
    });

    // Touch: swipe left = next, swipe right = previous, swipe down = close
    let startX = 0, startY = 0, tracking = false;
    lb.addEventListener('touchstart', e => {
      if (e.touches.length !== 1) { tracking = false; return; }
      startX = e.touches[0].clientX;
      startY = e.touches[0].clientY;
      tracking = true;
    }, { passive: true });

    lb.addEventListener('touchend', e => {
      if (!tracking) return;
      tracking = false;
      const t = e.changedTouches[0];
      const dx = t.clientX - startX;
      const dy = t.clientY - startY;
      if (Math.abs(dx) > 50 && Math.abs(dx) > Math.abs(dy) * 1.5) {
        show(index + (dx < 0 ? 1 : -1));
      } else if (dy > 90 && Math.abs(dy) > Math.abs(dx) * 1.5) {
        close();
      }
    }, { passive: true });
  }

  /* ---------------------------------------------------------
     6. "Copy address" button on the Contact page
     --------------------------------------------------------- */
  document.querySelectorAll('[data-copy]').forEach(btn => {
    const original = btn.textContent;
    let timer;

    btn.addEventListener('click', async () => {
      const text = btn.getAttribute('data-copy');
      let ok = false;

      try {
        await navigator.clipboard.writeText(text);
        ok = true;
      } catch (err) {
        // fallback for older browsers
        const ta = document.createElement('textarea');
        ta.value = text;
        ta.setAttribute('readonly', '');
        ta.style.cssText = 'position:fixed;top:0;left:0;opacity:0;';
        document.body.appendChild(ta);
        ta.select();
        ta.setSelectionRange(0, text.length);
        try { ok = document.execCommand('copy'); } catch (e2) { ok = false; }
        ta.remove();
      }

      btn.textContent = ok ? 'Copied' : 'Copy failed';
      clearTimeout(timer);
      timer = setTimeout(() => { btn.textContent = original; }, 2000);
    });
  });

  /* ---------------------------------------------------------
     7. Right-click is allowed again.
        Older pages may still contain a small inline script that blocked it;
        this lets the menu through even if that script is still there.
     --------------------------------------------------------- */
  window.addEventListener('contextmenu', e => e.stopImmediatePropagation(), true);
})();

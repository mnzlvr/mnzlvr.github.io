// Intersection Observer for fade-in effect (applies only if .section exists)
const sections = document.querySelectorAll('.section');
const observer = new IntersectionObserver(entries => {
  entries.forEach(entry => {
    if (entry.isIntersecting) entry.target.classList.add('visible');
  });
}, { threshold: 0.1 });

sections.forEach(sec => observer.observe(sec));

// Highlight the current page in the desktop and mobile navigation
(function () {
  const clean = s => (s || '').replace(/\.html$/, '') || 'index';
  const current = clean(location.pathname.split('/').pop());
  document.querySelectorAll('nav a, .mobile-menu a').forEach(a => {
    if (clean(a.getAttribute('href')) === current) a.classList.add('active');
  });
})();

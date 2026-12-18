/* CivicPulse shared interface interactions. */
(() => {
  const root = document.documentElement;
  const savedTheme = localStorage.getItem('civicpulse-theme');
  if (savedTheme) root.dataset.theme = savedTheme;

  document.querySelectorAll('.theme-toggle').forEach((button) => {
    button.addEventListener('click', () => {
      const nextTheme = root.dataset.theme === 'dark' ? 'light' : 'dark';
      root.dataset.theme = nextTheme;
      localStorage.setItem('civicpulse-theme', nextTheme);
      showToast(`${nextTheme === 'dark' ? 'Dark' : 'Light'} appearance enabled.`);
    });
  });

  const menuButton = document.getElementById('mobileMenu');
  const navLinks = document.getElementById('navLinks');
  menuButton?.addEventListener('click', () => navLinks?.classList.toggle('open'));

  // Reveal sections as they enter the viewport.
  const revealItems = document.querySelectorAll('.reveal');
  if ('IntersectionObserver' in window) {
    const observer = new IntersectionObserver((entries, currentObserver) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add('visible');
          currentObserver.unobserve(entry.target);
        }
      });
    }, { threshold: 0.08 });
    revealItems.forEach((item) => observer.observe(item));
  } else {
    revealItems.forEach((item) => item.classList.add('visible'));
  }

  // Animated count-up for the homepage's real database totals.
  document.querySelectorAll('[data-count]').forEach((element) => {
    const target = Number(element.dataset.count || 0);
    if (!Number.isFinite(target) || target < 1) return;
    const start = performance.now();
    const duration = 850;
    const animate = (now) => {
      const progress = Math.min((now - start) / duration, 1);
      element.textContent = Math.round(target * (1 - Math.pow(1 - progress, 3)));
      if (progress < 1) requestAnimationFrame(animate);
    };
    requestAnimationFrame(animate);
  });

  // Keyboard command palette: Ctrl/Cmd + K.
  const overlay = document.getElementById('commandOverlay');
  const commandInput = document.getElementById('commandInput');
  const closePalette = () => {
    overlay?.classList.remove('open');
    overlay?.setAttribute('aria-hidden', 'true');
  };
  const openPalette = () => {
    if (!overlay) return;
    overlay.classList.add('open');
    overlay.setAttribute('aria-hidden', 'false');
    commandInput?.focus();
  };
  document.addEventListener('keydown', (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
      event.preventDefault();
      openPalette();
    }
    if (event.key === 'Escape') closePalette();
  });
  overlay?.addEventListener('click', (event) => {
    if (event.target === overlay) closePalette();
  });
  commandInput?.addEventListener('input', () => {
    const query = commandInput.value.toLowerCase();
    document.querySelectorAll('.command-options a').forEach((link) => {
      link.hidden = !link.textContent.toLowerCase().includes(query);
    });
  });
  overlay?.querySelectorAll('.command-options a').forEach((link) => {
    link.addEventListener('click', closePalette);
  });

  // Live local time for the operations dashboard.
  const clock = document.getElementById('liveClock');
  const date = document.getElementById('liveDate');
  if (clock) {
    const updateClock = () => {
      const now = new Date();
      clock.textContent = now.toLocaleTimeString([], { hour12: false });
      if (date) date.textContent = now.toLocaleDateString([], { weekday: 'short', day: '2-digit', month: 'short', year: 'numeric' }).toUpperCase();
    };
    updateClock();
    setInterval(updateClock, 1000);
  }
})();

function showToast(message, type = 'success') {
  let toast = document.querySelector('.toast');
  if (!toast) {
    toast = document.createElement('div');
    toast.className = 'toast';
    toast.setAttribute('role', 'status');
    document.body.appendChild(toast);
  }
  toast.textContent = message;
  toast.classList.toggle('error', type === 'error');
  toast.classList.add('show');
  clearTimeout(window.civicPulseToastTimer);
  window.civicPulseToastTimer = setTimeout(() => toast.classList.remove('show'), 2600);
}

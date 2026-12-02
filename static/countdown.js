(() => {
  const timers = [...document.querySelectorAll('.round-countdown')];
  if (!timers.length) return;

  function remaining(milliseconds) {
    const seconds = Math.max(0, Math.ceil(milliseconds / 1000));
    const days = Math.floor(seconds / 86400);
    const hours = Math.floor(seconds / 3600) % 24;
    const minutes = Math.floor(seconds / 60) % 60;
    return `${days ? `${days}d ` : ''}${hours}h ${String(minutes).padStart(2, '0')}m ${String(seconds % 60).padStart(2, '0')}s`;
  }

  function update() {
    const now = Date.now();
    for (const timer of timers) {
      const opens = Date.parse(timer.dataset.opensAt);
      const ends = Date.parse(timer.dataset.endsAt);
      let label = '';
      let state = 'unreleased';
      if (timer.dataset.roundState === 'closed' || (Number.isFinite(ends) && now >= ends)) {
        label = 'Round ended';
        state = 'closed';
      } else if (Number.isFinite(opens) && now < opens) {
        label = `Opens in ${remaining(opens - now)}`;
      } else if (Number.isFinite(opens) || timer.dataset.roundState === 'open') {
        state = 'open';
        label = Number.isFinite(ends) ? `Closes in ${remaining(ends - now)}` : 'Round open';
      }
      timer.textContent = label;
      timer.hidden = !label;
      const card = timer.closest('.round-card');
      if (card) {
        card.classList.toggle('round-card-open', state === 'open');
      }
      const badge = (card || timer.closest('.page-heading'))?.querySelector('.badge');
      if (badge) {
        badge.textContent = { unreleased: 'Upcoming', open: 'Open', closed: 'Closed' }[state];
        badge.classList.remove('unreleased', 'open', 'closed');
        badge.classList.add(state);
      }
    }
  }

  update();
  window.setInterval(update, 1000);
  document.addEventListener('visibilitychange', update);
})();

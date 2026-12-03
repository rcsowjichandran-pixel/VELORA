const overview = document.querySelector('#store-overview-data');
const tools = document.querySelector('#store-overview-tools');

if (overview && tools) {
  const status = document.querySelector('#store-overview-status');
  const toggle = document.querySelector('#store-overview-toggle');
  const interval = 30_000;
  let paused = false;
  let refreshing = false;

  async function refresh() {
    if (paused || refreshing || document.hidden || overview.contains(document.activeElement)) return;
    refreshing = true;
    try {
      const response = await fetch(window.location.pathname, { cache: 'no-store' });
      if (!response.ok || response.redirected) throw new Error('Dashboard unavailable');

      const page = new DOMParser().parseFromString(await response.text(), 'text/html');
      const updated = page.querySelector('#store-overview-data');
      if (!updated) throw new Error('Dashboard unavailable');
      if (paused || document.hidden || overview.contains(document.activeElement)) return;

      const sections = [...updated.children];
      const ids = new Set(sections.map(section => section.id));
      for (const current of [...overview.children]) {
        if (!ids.has(current.id)) current.remove();
      }
      sections.forEach((section, index) => {
        const current = overview.children[index];
        if (current?.id !== section.id) overview.insertBefore(section, current ?? null);
        else if (current.outerHTML !== section.outerHTML) current.replaceWith(section);
      });
      status.textContent = 'Updates every 30 seconds';
    } catch {
      if (!paused) status.textContent = 'Could not refresh. Retrying in 30 seconds.';
    } finally {
      refreshing = false;
    }
  }

  toggle.addEventListener('click', () => {
    paused = !paused;
    toggle.textContent = paused ? 'Resume updates' : 'Pause updates';
    status.textContent = paused ? 'Updates paused' : 'Updates every 30 seconds';
    if (!paused) refresh();
  });

  tools.hidden = false;
  window.setInterval(refresh, interval);
}

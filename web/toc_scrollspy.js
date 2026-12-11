(() => {
  const tocLinks = Array.from(document.querySelectorAll('nav.toc a[href^="#"]'));
  if (!tocLinks.length) return;

  const entries = tocLinks
    .map((link) => {
      const id = link.getAttribute("href").slice(1);
      const section = document.getElementById(id);
      return section ? { link, section, id } : null;
    })
    .filter(Boolean);

  if (!entries.length) return;

  function setActive(activeId) {
    entries.forEach(({ link, id }) => {
      const isCurrent = id === activeId;
      link.classList.toggle("active", isCurrent);
      if (isCurrent) {
        link.setAttribute("aria-current", "location");
      } else {
        link.removeAttribute("aria-current");
      }
    });
  }

  function updateActiveSection() {
    const threshold = 150;
    let current = entries[0].id;
    const atBottom =
      window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 40;

    if (atBottom) {
      current = entries[entries.length - 1].id;
    } else {
      for (const item of entries) {
        const rect = item.section.getBoundingClientRect();
        if (rect.top <= threshold) {
          current = item.id;
        }
      }
    }
    setActive(current);
  }

  let rafPending = false;
  function onScroll() {
    if (rafPending) return;
    rafPending = true;
    window.requestAnimationFrame(() => {
      rafPending = false;
      updateActiveSection();
    });
  }

  window.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("resize", onScroll, { passive: true });
  window.addEventListener("hashchange", updateActiveSection);

  entries.forEach(({ link, id }) => {
    link.addEventListener("click", () => setActive(id));
  });

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", updateActiveSection);
  } else {
    updateActiveSection();
  }
})();

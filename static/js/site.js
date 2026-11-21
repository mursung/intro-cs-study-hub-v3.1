(() => {
  const shell = document.querySelector("[data-light-background]");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

  if (shell) {
    shell.addEventListener("pointermove", (event) => {
      if (reducedMotion.matches || event.pointerType !== "mouse") {
        return;
      }

      const bounds = shell.getBoundingClientRect();
      const shiftX = ((event.clientX - bounds.left) / bounds.width - 0.5) * 18;
      const shiftY = ((event.clientY - bounds.top) / bounds.height - 0.5) * 18;
      shell.style.setProperty("--light-shift-x", `${shiftX.toFixed(1)}px`);
      shell.style.setProperty("--light-shift-y", `${shiftY.toFixed(1)}px`);
    });

    const resetLight = () => {
      shell.style.setProperty("--light-shift-x", "0px");
      shell.style.setProperty("--light-shift-y", "0px");
    };

    shell.addEventListener("pointerleave", resetLight);
    reducedMotion.addEventListener("change", resetLight);
  }

  const entries = document.querySelector(".learning-entries");
  const detailTitle = document.querySelector(".entry-detail-title");
  const detailText = document.querySelector(".entry-detail-text");

  if (entries && detailTitle && detailText) {
    const defaultTitle = detailTitle.textContent;
    const defaultText = detailText.textContent;

    const showDetails = (link) => {
      detailTitle.textContent = link.dataset.detailTitle;
      detailText.textContent = link.dataset.detailText;
    };

    const syncDetails = () => {
      const currentLink = entries.querySelector(".entry-link:focus")
        || entries.querySelector(".entry-link:hover");

      if (currentLink) {
        showDetails(currentLink);
        return;
      }

      detailTitle.textContent = defaultTitle;
      detailText.textContent = defaultText;
    };

    entries.querySelectorAll(".entry-link").forEach((link) => {
      link.addEventListener("pointerenter", () => showDetails(link));
      link.addEventListener("pointerleave", syncDetails);
      link.addEventListener("focus", () => showDetails(link));
      link.addEventListener("blur", syncDetails);
    });
  }
})();

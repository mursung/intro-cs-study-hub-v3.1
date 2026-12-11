(() => {
  const veil = document.getElementById('page-loader');
  const dots = veil ? [...veil.querySelectorAll('.loader-veil__dots span')] : [];
  let timer = null;

  /* 五点循环：. -> .. -> ... -> .... -> ..... -> . （与 CSS 动画互补，保证低端浏览器也动） */
  function cycleDots() {
    let step = 0;
    timer = setInterval(() => {
      step = (step + 1) % 6;
      dots.forEach((dot, index) => {
        dot.style.opacity = index < (step === 5 ? 1 : step) ? '1' : '.12';
      });
    }, 240);
  }

  function showLoader() {
    if (!veil) return;
    veil.classList.add('is-on');
    cycleDots();
  }

  function hideLoader() {
    if (!veil) return;
    veil.classList.remove('is-on');
    if (timer) { clearInterval(timer); timer = null; }
  }

  /* 站内跳转时显示划船加载动画（外链、锚点、下载除外） */
  document.addEventListener('click', (event) => {
    const link = event.target.closest('a[href]');
    if (!link || event.defaultPrevented || event.metaKey || event.ctrlKey || event.shiftKey) return;
    const href = link.getAttribute('href');
    if (!href || href.startsWith('#') || href.startsWith('mailto:') || href.startsWith('tel:')) return;
    if (link.target === '_blank' || link.hasAttribute('download')) return;
    let url;
    try { url = new URL(href, location.href); } catch { return; }
    if (url.origin !== location.origin) return;
    if (url.pathname === location.pathname && url.search === location.search) return;
    if (link.dataset.noLoader !== undefined) return;
    showLoader();
  });

  window.addEventListener('pageshow', hideLoader);
  window.addEventListener('beforeunload', () => { /* 保持遮罩，直到新页面接管 */ });

  /* 表单提交（非新窗口）同样走加载动画 */
  document.addEventListener('submit', (event) => {
    /* 组件自己接管了提交（如刷题页的 fetch 提交）就不要盖遮罩 */
    if (event.defaultPrevented) return;
    const form = event.target;
    if (!(form instanceof HTMLFormElement)) return;
    if (form.dataset.noLoader !== undefined) return;
    if (form.target && form.target !== '_self') return;
    showLoader();
  });

  /* 卡片入场：滚动到视口时轻微上浮 */
  const revealables = document.querySelectorAll('[data-reveal]');
  if (revealables.length) {
    document.documentElement.classList.add('js-reveal');
    if (!('IntersectionObserver' in window)) {
      revealables.forEach((node) => node.classList.add('is-in'));
    } else {
      const observer = new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add('is-in');
            observer.unobserve(entry.target);
          }
        });
      }, { rootMargin: '0px 0px -8% 0px', threshold: 0.08 });
      revealables.forEach((node) => observer.observe(node));
      /* 兜底：1 秒后仍在视口内的元素直接显现，避免观察器未触发导致空白 */
      setTimeout(() => {
        revealables.forEach((node) => {
          const rect = node.getBoundingClientRect();
          if (rect.top < window.innerHeight && rect.bottom > 0) node.classList.add('is-in');
        });
      }, 1000);
    }
  }

  /* 看板娘：只有配置了 --site-mascot-image 才显示，避免留一块空白 */
  const mascot = document.getElementById('mascot-slot');
  if (mascot) {
    const image = getComputedStyle(document.documentElement).getPropertyValue('--site-mascot-image').trim();
    if (image && image !== 'none') mascot.classList.add('is-on');
  }

  /* 按钮点击涟漪：按下位置扩散一圈，颜色继承按钮文字色 */
  document.addEventListener('pointerdown', (event) => {
    const target = event.target.closest('.btn, .chip, .learn-action, .quiz-type');
    if (!target || target.disabled) return;
    const rect = target.getBoundingClientRect();
    target.style.setProperty('--ripple-x', (event.clientX - rect.left) + 'px');
    target.style.setProperty('--ripple-y', (event.clientY - rect.top) + 'px');
    target.classList.remove('is-rippling');
    /* 强制回流，保证连续点击也能重放动画 */
    void target.offsetWidth;
    target.classList.add('is-rippling');
    target.addEventListener('animationend', () => target.classList.remove('is-rippling'), { once: true });
  });

  /* 数字滚动：data-count-to
     先把真值写进去，再做 0→目标 的补间：万一 rAF 被节流/中断，
     页面显示的仍是对的最终值，而不是停在中间数。 */
  const counters = document.querySelectorAll('[data-count-to]');
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  counters.forEach((node) => {
    const target = Number(node.dataset.countTo);
    if (!Number.isFinite(target)) return;
    node.textContent = String(target);
    if (reduceMotion) return;
    let start = null;
    const duration = 700;
    function step(timestamp) {
      if (start === null) start = timestamp;
      const progress = Math.min(1, (timestamp - start) / duration);
      const eased = 1 - Math.pow(1 - progress, 3);
      node.textContent = String(Math.round(target * eased));
      if (progress < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  });
})();

(() => {
  const view = document.querySelector('.map-viewport');
  const tree = document.querySelector('.mind-tree');
  if (!view || !tree) return;
  const [, , width, height] = tree.getAttribute('viewBox').split(/\s+/).map(Number);
  const branches = [...tree.querySelectorAll('.map-branch')];
  const label = document.getElementById('zoom-label');
  let scale = 1, start = null, manuallyZoomed = false;
  function setExpanded(branch, expanded) {
    branch.querySelector('.map-group-toggle').setAttribute('aria-expanded', String(expanded));
    branch.querySelector('.map-leaves').toggleAttribute('hidden', !expanded);
  }
  function zoom(next, center = true) {
    const old = scale;
    const x = (view.scrollLeft + view.clientWidth / 2) / old;
    const y = (view.scrollTop + view.clientHeight / 2) / old;
    scale = Math.max(.25, Math.min(1.8, next));
    tree.style.width = width * scale + 'px';
    tree.style.height = height * scale + 'px';
    label.textContent = Math.round(scale * 100) + '%';
    if (center) { view.scrollLeft = x * scale - view.clientWidth / 2; view.scrollTop = y * scale - view.clientHeight / 2; }
  }
  function fit(initial = false) {
    const fitted = Math.min(1, (view.clientWidth || width) / width);
    const narrow = view.clientWidth < 700;
    /* 窄屏：整张 1440 宽的图塞进 300px 会让字小到不可读，保留一个下限，
       让用户横向拖动看分支；配合下方知识卡片也能读完内容。 */
    zoom(initial && narrow ? Math.max(.5, fitted) : fitted, false);
    view.scrollLeft = Math.max(0, (width * scale - view.clientWidth) / 2);
    /* 树比视口高时滚到顶部只剩空白，改为纵向居中到根节点 */
    view.scrollTop = narrow ? Math.max(0, (height * scale - view.clientHeight) / 2) : 0;
  }
  branches.forEach((branch) => {
    const toggle = branch.querySelector('.map-group-toggle');
    const activate = () => setExpanded(branch, toggle.getAttribute('aria-expanded') !== 'true');
    toggle.addEventListener('click', activate);
    toggle.addEventListener('keydown', (event) => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); activate(); } });
  });
  document.getElementById('expand-all').onclick = () => branches.forEach((b) => setExpanded(b, true));
  document.getElementById('collapse-all').onclick = () => branches.forEach((b) => setExpanded(b, false));
  document.getElementById('zoom-in').onclick = () => { manuallyZoomed = true; zoom(scale + .1); };
  document.getElementById('zoom-out').onclick = () => { manuallyZoomed = true; zoom(scale - .1); };
  document.getElementById('fit-map').onclick = () => { manuallyZoomed = true; fit(); };
  function locate() {
    let id;
    try { id = decodeURIComponent(location.hash.slice(1)); } catch { return; }
    const card = id && document.getElementById(id);
    if (!card || !card.classList.contains('point-card')) return;
    tree.querySelectorAll('.map-node').forEach((node) => {
      const active = node.dataset.pointId === id;
      if (active) { setExpanded(node.closest('.map-branch'), true); node.setAttribute('aria-current', 'true'); }
      else node.removeAttribute('aria-current');
    });
    requestAnimationFrame(() => { card.scrollIntoView({ block: 'start' }); card.focus({ preventScroll: true }); });
  }
  window.addEventListener('hashchange', locate);
  window.addEventListener('resize', () => { if (!manuallyZoomed) fit(true); });
  requestAnimationFrame(() => { fit(true); locate(); });
  view.addEventListener('pointerdown', (event) => {
    if (event.target.closest('a,[role="button"]') || event.pointerType !== 'mouse') return;
    start = { x: event.clientX, y: event.clientY, left: view.scrollLeft, top: view.scrollTop };
    view.dataset.dragging = '';
    view.setPointerCapture(event.pointerId);
  });
  view.addEventListener('pointermove', (event) => { if (start) { view.scrollLeft = start.left - (event.clientX - start.x); view.scrollTop = start.top - (event.clientY - start.y); } });
  function stopDrag() { start = null; delete view.dataset.dragging; }
  view.addEventListener('pointerup', stopDrag);
  view.addEventListener('pointercancel', stopDrag);
  view.addEventListener('lostpointercapture', stopDrag);
})();

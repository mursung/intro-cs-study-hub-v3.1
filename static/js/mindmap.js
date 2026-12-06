(() => {
const view=document.querySelector('.map-viewport'), tree=document.querySelector('.mind-tree');
if(!view||!tree)return;
const branches=[...document.querySelectorAll('.map-branch')];let scale=1;
function zoom(n){scale=Math.max(.5,Math.min(1.6,n));tree.style.zoom=scale;document.getElementById('zoom-label').textContent=Math.round(scale*100)+'%';}
document.getElementById('expand-all').onclick=()=>branches.forEach(b=>b.open=true);
document.getElementById('collapse-all').onclick=()=>branches.forEach(b=>b.open=false);
document.getElementById('zoom-in').onclick=()=>zoom(scale+.1);
document.getElementById('zoom-out').onclick=()=>zoom(scale-.1);
document.getElementById('fit-map').onclick=()=>{zoom(1);view.scrollTo(0,0)};
function locate(){const id=decodeURIComponent(location.hash.slice(1));if(!id)return;const card=document.getElementById(id);if(!card)return;document.querySelectorAll('.map-node').forEach(a=>{const active=a.hash===location.hash;if(active){a.closest('details').open=true;a.setAttribute('aria-current','true')}else a.removeAttribute('aria-current')});requestAnimationFrame(()=>{card.scrollIntoView({block:'start'});card.focus({preventScroll:true})});}
window.addEventListener('hashchange',locate);locate();
let start=null;view.addEventListener('pointerdown',e=>{if(e.target.closest('a,button,summary')||e.pointerType!=='mouse')return;start={x:e.clientX,y:e.clientY,left:view.scrollLeft,top:view.scrollTop};view.setPointerCapture(e.pointerId)});view.addEventListener('pointermove',e=>{if(start){view.scrollLeft=start.left-(e.clientX-start.x);view.scrollTop=start.top-(e.clientY-start.y)}});view.addEventListener('pointerup',()=>start=null);view.addEventListener('pointercancel',()=>start=null);
})();
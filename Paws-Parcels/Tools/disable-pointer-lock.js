// Headless Chrome can confine the real Windows cursor. Simulate Unity's lock
// lifecycle inside this document without ever requesting a native lock.
(() => {
  if (window.__pawsPointerLockStub) return;
  let locked = null;
  function change(target) {
    if (locked === target) return;
    locked = target;
    setTimeout(() => document.dispatchEvent(new Event('pointerlockchange')), 0);
  }
  Object.defineProperty(document, 'pointerLockElement', { get: () => locked });
  Object.defineProperty(document, 'exitPointerLock', { value: () => change(null) });
  const request = async function () { change(this); };
  for (const name of ['requestPointerLock', 'webkitRequestPointerLock',
                      'mozRequestPointerLock', 'msRequestPointerLock']) {
    Object.defineProperty(Element.prototype, name, { value: request, writable: true });
  }
  Object.defineProperty(window, '__pawsPointerLockStub', { value: request });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') change(null);
  });
})();

import { asset } from '../store/catalog-data.js';
import { t } from './messages.js';
import { handoffURL, nativeTarget } from './targets.js';

export function createSheet(openWeb) {
  const dialog = document.createElement('dialog');
  const overlay = typeof dialog.showModal === 'function' ? null : document.createElement('div');
  let masked = [];
  dialog.id = 'ar-dialog';
  dialog.setAttribute('aria-labelledby', 'ar-title');
  dialog.setAttribute('aria-describedby', 'ar-instructions');
  dialog.innerHTML = `
    <div class="ar-heading">
      <h2 id="ar-title" tabindex="-1"></h2>
      <button type="button" data-ar-close><span aria-hidden="true">×</span></button>
    </div>
    <p class="ar-object"><strong data-ar-name></strong><span data-ar-finish></span></p>
    <p id="ar-instructions"></p><p class="ar-original" hidden></p>
    <div class="ar-apple" hidden>
      <a id="ar-quick-look" rel="ar"><img alt=""></a><span aria-hidden="true"></span>
    </div>
    <a id="ar-scene-viewer" class="ar-action" hidden></a>
    <button type="button" class="ar-action" data-ar-web></button>
    <div class="ar-handoff">
      <label for="ar-url"></label>
      <div><input id="ar-url" type="url" dir="ltr" readonly>
      <button type="button" data-ar-copy></button></div>
      <p role="status" data-ar-status></p>
    </div>`;
  if (overlay) {
    overlay.className = 'ar-overlay';
    overlay.hidden = true;
    dialog.setAttribute('role', 'dialog');
    dialog.setAttribute('aria-modal', 'true');
    overlay.append(dialog);
  }
  document.body.append(overlay || dialog);
  const find = (selector) => dialog.querySelector(selector);
  const title = find('#ar-title');
  const closeButton = find('[data-ar-close]');
  const apple = find('#ar-quick-look');
  const android = find('#ar-scene-viewer');
  const web = find('[data-ar-web]');
  const urlField = find('#ar-url');
  const status = find('[data-ar-status]');
  let opener;
  let unavailable = false;

  function render({ product, color, files, webAvailable }) {
    const any = Boolean(files.usdz || files.glb);
    const target = unavailable ? null : nativeTarget(files, handoffURL(product, color, 'fallback'));
    title.textContent = t(any ? 'place' : 'options');
    closeButton.setAttribute('aria-label', t('close'));
    find('[data-ar-name]').textContent = product.name;
    const finish = find('[data-ar-finish]');
    finish.textContent = color?.name || '';
    finish.hidden = !color;
    if (color) finish.style.setProperty('--paint', color.hex);

    let message;
    if (!any) message = 'noAsset';
    else if (unavailable) message = 'failed';
    else if (location.protocol !== 'https:') message = 'secure';
    else if (target) message = 'placement';
    else if (files.glb && files.usdz) message = 'bothPhones';
    else message = files.glb ? 'androidPhone' : 'applePhone';
    find('#ar-instructions').textContent = t(message);
    const original = find('.ar-original');
    original.hidden = !(files.original && any && product.colors?.length);
    original.textContent = t('original');

    apple.parentElement.hidden = target?.kind !== 'apple';
    android.hidden = target?.kind !== 'android';
    if (target?.kind === 'apple') {
      apple.href = target.href;
      apple.setAttribute('aria-label', t('quickLook'));
      const image =
        asset(product, product.image) || new URL('../icons/box.svg', import.meta.url).href;
      if (apple.firstElementChild.src !== image) apple.firstElementChild.src = image;
      apple.nextElementSibling.textContent = t('quickLook');
    } else apple.removeAttribute('href');
    if (target?.kind === 'android') {
      android.href = target.href;
      android.textContent = t('sceneViewer');
    } else android.removeAttribute('href');
    web.hidden = !webAvailable;
    web.textContent = t('web');
    find('label').textContent = t('link');
    urlField.value = handoffURL(product, color).href;
    find('[data-ar-copy]').textContent = t('copy');
    status.textContent = '';
  }

  function close(restore = true) {
    if (!dialog.hasAttribute('open')) return;
    if (overlay) {
      dialog.removeAttribute('open');
      overlay.hidden = true;
      for (const node of masked) node.removeAttribute('aria-hidden');
      masked = [];
    } else dialog.close();
    // Only live, visible actions hold native URLs; a hidden link must never retain another paint.
    apple.removeAttribute('href');
    android.removeAttribute('href');
    if (restore && opener?.isConnected) opener.focus({ preventScroll: true });
    const url = new URL(location.href);
    if (['1', 'fallback'].includes(url.searchParams.get('ar'))) {
      url.searchParams.delete('ar');
      history.replaceState(history.state, '', url);
    }
  }

  closeButton.addEventListener('click', () => close());
  dialog.addEventListener('cancel', (event) => {
    event.preventDefault();
    close();
  });
  dialog.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      // Do not dismiss the 3D inspection behind this sheet.
      event.preventDefault();
      event.stopPropagation();
      close();
    } else if (event.key === 'Tab' && overlay) {
      const controls = [...dialog.querySelectorAll('button, a[href], input')].filter(
        (node) => node.offsetWidth,
      );
      const first = controls[0];
      const last = controls[controls.length - 1];
      if (event.shiftKey && [title, first].includes(document.activeElement)) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }
  });
  web.addEventListener('click', () => {
    close(false);
    openWeb();
  });
  find('[data-ar-copy]').addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(urlField.value);
      status.textContent = t('copied');
    } catch {
      urlField.focus();
      urlField.select();
      status.textContent = t('manualCopy');
    }
  });
  window.addEventListener('popstate', () => close(false));

  return {
    refresh(state) {
      if (dialog.hasAttribute('open')) render(state);
    },
    open(state, trigger, mode) {
      opener = trigger;
      unavailable = mode === 'fallback';
      render(state);
      if (overlay) {
        overlay.hidden = false;
        dialog.setAttribute('open', '');
      } else dialog.showModal();
      title.focus({ preventScroll: true });
      if (overlay) {
        masked = [...document.body.children].filter(
          (node) => node !== overlay && !node.hasAttribute('aria-hidden'),
        );
        for (const node of masked) node.setAttribute('aria-hidden', 'true');
      }
    },
  };
}

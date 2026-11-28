import { mountAR } from '../../../assets/ar/entry.js';
import { entryRoute } from '../../../assets/ar/targets.js';
import { productCopy } from '../../../assets/product-copy.js';
import { asset } from '../../../assets/store/catalog-data.js';
import { byId, t } from './copy.js';

const valid = (hex) => typeof hex === 'string' && /^#[0-9a-f]{6}$/i.test(hex);

export function mountPalette(scene, { embedded }) {
  const menu = byId('paint');
  const toggle = byId('open-model');
  const arrival = embedded ? null : entryRoute();
  let color = arrival?.hex || '#edece7';
  let metadata;
  let display;
  // In an embedded exhibit the storefront owns the AR sheet, outside this frame.
  const ar = embedded
    ? null
    : mountAR({
        triggers: [byId('ar-entry')],
        openWeb() {
          if (scene.current()) byId('model').focus();
          else if (!toggle.hasAttribute('aria-busy')) {
            toggle.scrollIntoView({ block: 'center' });
            toggle.click();
          }
        },
      });

  function refreshAR() {
    if (display)
      ar?.update(
        display,
        display.colors.find(({ hex }) => hex.toLowerCase() === color),
        true,
      );
  }
  function refresh() {
    if (!metadata) return;
    display = productCopy(metadata);
    if (!display.name) display.name = t('modelName');
    for (const option of menu.options)
      option.textContent = display.colors.find(
        ({ hex }) => hex.toLowerCase() === option.value,
      )?.name;
    refreshAR();
  }
  function apply(hex) {
    if (!valid(hex)) return;
    const next = hex.toLowerCase();
    if (menu.length && !Array.from(menu.options).some((option) => option.value === next)) return;
    color = next;
    menu.value = color;
    scene.current()?.setPaint(color);
    refreshAR();
  }
  function updateVisibility() {
    byId('paint-picker').hidden =
      !menu.length || (embedded && toggle.getAttribute('aria-expanded') !== 'true');
  }
  if (embedded) {
    window.addEventListener('message', (event) => {
      if (
        event.origin === location.origin &&
        event.source === window.parent &&
        event.data?.type === 'fgk:viewer-color'
      ) {
        apply(event.data.hex);
      }
    });
  }
  menu.addEventListener('change', () => {
    apply(menu.value);
    if (embedded)
      window.parent.postMessage({ type: 'fgk:viewer-color', hex: color }, location.origin);
  });
  new MutationObserver(updateVisibility).observe(toggle, {
    attributes: true,
    attributeFilter: ['aria-expanded'],
  });
  window.addEventListener('buran:paint', ({ detail }) => apply(detail));
  window.addEventListener('buran:viewer-ready', () => {
    apply(color);
    updateVisibility();
  });

  function setup(product) {
    metadata = { ...product, slug: 'buran-vdnh', base: new URL('../', import.meta.url) };
    for (const { name, hex } of product?.colors || []) {
      if (valid(hex)) menu.add(new Option(name, hex.toLowerCase()));
    }
    if (menu.length && !Array.from(menu.options).some((option) => option.value === color)) {
      color = menu.options[0].value;
    }
    if (product) {
      const workshop = byId('usdz-download');
      const url = asset(metadata, product.usdz);
      workshop.hidden = !url;
      if (url) workshop.href = url;
      else workshop.removeAttribute('href');
    }
    refresh();
    apply(color);
    updateVisibility();
    if (arrival?.mode) ar.open(arrival.mode);
  }
  fetch('product.json')
    .then((response) => (response.ok ? response.json() : null))
    .catch(() => null)
    .then(setup);
  return { refresh };
}

import { t } from './messages.js';
import { createSheet } from './sheet.js';
import { nativeFiles } from './targets.js';

// One sheet per document. Refreshing a swatch/locale only updates DOM and URLs.
export function mountAR({ triggers, openWeb }) {
  const sheet = createSheet(openWeb);
  let state;
  for (const trigger of triggers) {
    trigger.setAttribute('aria-haspopup', 'dialog');
    trigger.setAttribute('aria-controls', 'ar-dialog');
    trigger.addEventListener('click', () => {
      if (state) sheet.open(state, trigger);
    });
  }
  return {
    update(product, color, webAvailable) {
      const files = nativeFiles(product, color?.hex);
      state = { product, color, files, webAvailable };
      const text = t(files.usdz || files.glb ? 'place' : 'options');
      for (const trigger of triggers) {
        trigger.querySelector('span').textContent = text;
        trigger.setAttribute('aria-label', `AR: ${text} — ${product.name}`);
        trigger.hidden = false;
      }
      sheet.refresh(state);
    },
    open(mode) {
      if (state) sheet.open(state, triggers[0], mode);
    },
  };
}

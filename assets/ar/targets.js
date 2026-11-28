import { getLocale } from '../i18n.js';
import { asset } from '../store/catalog-data.js';

// All entry points, including the standalone exhibit, hand off to the same product route.
const storefront = new URL('../../', import.meta.url);
const paintPattern = /^#?([a-f\d]{6})$/i;

export function entryRoute() {
  const params = new URLSearchParams(location.search);
  const paint = params.get('paint')?.match(paintPattern)?.[1];
  const mode = params.get('ar');
  return {
    model: params.get('model'),
    hex: paint ? `#${paint.toLowerCase()}` : null,
    mode: mode === '1' || mode === 'fallback' ? mode : null,
  };
}

export function handoffURL(product, color, mode = '1') {
  const url = new URL(storefront);
  url.searchParams.set('model', product.slug);
  url.searchParams.set('lang', getLocale());
  if (color?.hex) url.searchParams.set('paint', color.hex.slice(1).toLowerCase());
  url.searchParams.set('ar', mode);
  return url;
}

function file(product, path, extension) {
  const value = asset(product, path);
  if (!value) return null;
  const url = new URL(value);
  return !url.username && !url.password && url.pathname.toLowerCase().endsWith(extension)
    ? url.href
    : null;
}

export function nativeFiles(product, hex) {
  const variants = product.ar?.variants;
  // Do not substitute the workshop USDZ, another finish, an STL or the packed web scene.
  // Older explicit USDZ exports can open in Quick Look, in their original finish. A web GLB
  // may require browser-only extensions or exceed Scene Viewer's limits; it is not an AR export.
  const source = variants
    ? Object.entries(variants).find(([key]) => key.toLowerCase() === hex?.toLowerCase())?.[1]
    : product;
  return {
    usdz: file(product, source?.usdz, '.usdz'),
    glb: variants ? file(product, source?.glb, '.glb') : null,
    original: !variants,
  };
}

export function nativeTarget(files, fallbackURL) {
  if (location.protocol !== 'https:') return null;
  const ua = navigator.userAgent;
  const appleMobile =
    /iPhone|iPad|iPod/i.test(`${ua} ${navigator.platform}`) ||
    (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  if (files.usdz && appleMobile && document.createElement('a').relList.supports?.('ar')) {
    const url = new URL(files.usdz);
    url.hash = 'allowsContentScaling=0';
    return { kind: 'apple', href: url.href };
  }
  // Chrome can resolve an explicit intent or its browser_fallback_url. A UA does not tell us
  // that ARCore is installed. In-app WebViews and non-Chromium browsers get the handoff.
  const android = navigator.userAgentData?.platform === 'Android' || /Android/i.test(ua);
  const version = ua.match(/\bAndroid\s+(\d+)/i);
  const chrome = /\bChrome\//.test(ua) && !/\bwv\b|\bVersion\/4\.0/.test(ua);
  if (files.glb && android && (!version || Number(version[1]) >= 7) && chrome) {
    const query = new URLSearchParams({ file: files.glb, mode: 'ar_only', resizable: 'false' });
    const intent =
      '#Intent;scheme=https;package=com.google.ar.core;action=android.intent.action.VIEW';
    return {
      kind: 'android',
      href: `intent://arvr.google.com/scene-viewer/1.0?${query}${intent};S.browser_fallback_url=${encodeURIComponent(fallbackURL.href)};end;`,
    };
  }
  return null;
}

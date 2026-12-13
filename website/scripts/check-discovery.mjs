// Audit what the static host will actually serve, after Astro and Starlight have both run.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { JSDOM } from 'jsdom';
import { homeOf, LOCALES, LOCALE_INFO } from '../src/i18n/locales.ts';
import { DOCS_SLUGS } from '../src/lib/docs-sidebar.mjs';
import { PACKAGE, REPOSITORY, SITE, projectVersion } from '../src/lib/project.mjs';

const read = (path) => readFileSync(`dist${path}`, 'utf8');
const pathOf = (url) => {
  assert.ok(url.startsWith(`${SITE}/`), `Unexpected sitemap URL: ${url}`);
  return new URL(url).pathname;
};
function locations(path) {
  const { window } = new JSDOM(read(path), { contentType: 'application/xml' });
  const urls = Array.from(window.document.querySelectorAll('loc'), (node) => node.textContent);
  window.close();
  assert.ok(urls.length, `Empty sitemap: ${path}`);
  return urls;
}

assert.ok(read('/robots.txt').includes(`Sitemap: ${SITE}/sitemap-index.xml`));
const pages = locations('/sitemap-index.xml').flatMap((url) => locations(pathOf(url)));
const heads = new Map();
for (const url of pages) {
  const path = pathOf(url);
  assert.ok(!heads.has(path), `Duplicate sitemap entry: ${url}`);
  const html = read(`${path}index.html`);
  const head = JSDOM.fragment(html.slice(0, html.indexOf('</head>')));
  assert.equal(head.querySelectorAll('link[rel="canonical"]').length, 1, url);
  assert.equal(head.querySelector('link[rel="canonical"]').getAttribute('href'), url, url);
  assert.ok(head.querySelector('title')?.textContent.trim(), `Missing title: ${url}`);
  assert.ok(head.querySelector('meta[name="description"]')?.content.trim(), `Missing description: ${url}`);
  for (const meta of head.querySelectorAll('meta[name="robots"]')) {
    assert.doesNotMatch(meta.content, /noindex|none/i, url);
  }
  heads.set(path, head);
}

const version = projectVersion();
const index = read('/llms.txt');
assert.ok(index.includes(`${PACKAGE}${version}/`), 'Agent index must link to this PyPI version');
for (const [, url] of index.matchAll(/\]\((https?:\/\/[^)]+)\)/g)) {
  if (url.startsWith(`${SITE}/`)) assert.ok(read(pathOf(url)).trim(), url);
}

for (const locale of LOCALES) {
  const home = homeOf(locale);
  const landing = heads.get(home);
  assert.ok(landing, `Missing from sitemap: ${home}`);
  assert.ok(landing.querySelector('link[rel="help"][href="/llms.txt"]'), `Missing agent index: ${home}`);
  const schemas = Array.from(
    landing.querySelectorAll('script[type="application/ld+json"]'),
    (tag) => JSON.parse(tag.textContent),
  );
  const site = schemas.find((entry) => entry['@type'] === 'WebSite');
  assert.equal(site?.url, `${SITE}/`, home);
  assert.equal(site.about.codeRepository, REPOSITORY, home);
  assert.equal(site.about.version, version, home);
  assert.equal(site.about.sameAs, PACKAGE, home);

  for (const slug of ['', ...DOCS_SLUGS]) {
    const pathFor = (lang) => slug ? `/${lang}/${slug}/` : homeOf(lang);
    const path = pathFor(locale);
    const head = heads.get(path);
    assert.ok(head, `Missing from sitemap: ${path}`);
    for (const lang of LOCALES) {
      const link = head.querySelector(`link[rel="alternate"][hreflang="${LOCALE_INFO[lang].hreflang}"]`);
      assert.equal(link?.getAttribute('href'), SITE + pathFor(lang), `Wrong ${lang} alternate: ${path}`);
    }
    if (!slug) continue;
    const twin = `/${locale}/${slug}.md`;
    const alternate = head.querySelector('link[rel="alternate"][type="text/markdown"]');
    assert.equal(alternate?.getAttribute('href'), twin, path);
    const markdown = read(twin);
    assert.ok(markdown.includes(`[Meridian ${version}](${SITE}${path})`), `Missing source: ${twin}`);
    assert.doesNotMatch(markdown, /\]\(\/(?!\/)/, `Relative link in copied Markdown: ${twin}`);
    if (locale === 'en') assert.ok(index.includes(`(${SITE}${twin})`), `Missing from llms.txt: ${twin}`);
  }
}

console.log(`OK: ${pages.length} sitemap pages, ${LOCALES.length * DOCS_SLUGS.length} Markdown guides and agent index`);

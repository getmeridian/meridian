/** Shared blog helpers: per-locale post queries, slugs, URLs, alternates, dates, and hero artwork. */
import type { ImageMetadata } from 'astro';
import { getCollection, type CollectionEntry } from 'astro:content';
import { LOCALE_INFO, LOCALES, type Locale } from '../../i18n/locales';
import { BLOG_CATEGORIES, type BlogCategory } from '../../i18n/blog';

export type Post = CollectionEntry<'blog'>;

/** Extract locale prefix from a content entry ID like `en/01-why-vless-reality`. */
export function postLocale(post: Post): Locale {
  const [loc] = post.id.split('/', 1);
  return (LOCALES as readonly string[]).includes(loc) ? (loc as Locale) : 'en';
}

/** Extract locale-independent slug like `01-why-vless-reality`. */
export function postSlug(post: Post): string {
  const idx = post.id.indexOf('/');
  return idx >= 0 ? post.id.slice(idx + 1) : post.id;
}

/** Every post in a locale, newest first (featured pinned first if dates tie). */
export async function getPosts(locale: Locale): Promise<Post[]> {
  const all = await getCollection('blog', (entry) => entry.id.startsWith(`${locale}/`));
  return all.sort((a, b) => {
    const diff = b.data.date.getTime() - a.data.date.getTime();
    if (diff !== 0) return diff;
    return Number(Boolean(b.data.featured)) - Number(Boolean(a.data.featured));
  });
}

export function blogIndexHref(locale: Locale): string {
  return `/${locale}/blog/`;
}

export function postHref(locale: Locale, slug: string): string {
  return `/${locale}/blog/${slug}/`;
}

export function categoryHref(locale: Locale, category: BlogCategory): string {
  return `/${locale}/blog/category/${category}/`;
}

export function rssHref(locale: Locale): string {
  return `/${locale}/blog/rss.xml`;
}

/** hreflang alternates for a blog path suffix (e.g. `` for index, `07-introducing-meridian-4/` for a post). */
export function blogAlternates(site: URL | undefined, suffix = ''): { hreflang: string; href: string }[] {
  const base = site ?? new URL('https://getmeridian.org');
  return [
    ...LOCALES.map((loc) => ({
      hreflang: LOCALE_INFO[loc].hreflang,
      href: new URL(`/${loc}/blog/${suffix}`, base).href,
    })),
    { hreflang: 'x-default', href: new URL(`/en/blog/${suffix}`, base).href },
  ];
}

export function isoDate(date: Date): string {
  return date.toISOString().slice(0, 10);
}

const DATE_LOCALES: Record<Locale, string> = {
  en: 'en-US',
  ru: 'ru-RU',
  fa: 'fa-IR',
  zh: 'zh-CN',
};

export function formatDate(date: Date, locale: Locale, month: 'short' | 'long' = 'short'): string {
  return date.toLocaleDateString(DATE_LOCALES[locale], {
    year: 'numeric',
    month,
    day: 'numeric',
    timeZone: 'UTC',
  });
}

export function orderedCategories(posts: Post[]): BlogCategory[] {
  const present = new Set(posts.map((p) => p.data.category));
  return BLOG_CATEGORIES.filter((cat) => present.has(cat));
}

const heroes = import.meta.glob<{ default: ImageMetadata }>('../../assets/blog/*-hero.webp', { eager: true });

/** Shared artwork hero for a post slug, independent of locale. */
export function heroOf(postOrSlug: Post | string): ImageMetadata | undefined {
  const slug = typeof postOrSlug === 'string' ? postOrSlug : postSlug(postOrSlug);
  return heroes[`../../assets/blog/${slug}-hero.webp`]?.default;
}

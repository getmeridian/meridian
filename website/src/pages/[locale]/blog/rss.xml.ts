import rss from '@astrojs/rss';
import type { APIContext } from 'astro';
import { getPosts, postHref, postSlug } from '../../../components/blog/posts';
import { LOCALE_INFO, LOCALES, type Locale } from '../../../i18n/locales';
import { blogUi } from '../../../i18n/blog';

export function getStaticPaths() {
  return LOCALES.map((locale) => ({ params: { locale } }));
}

export async function GET(context: APIContext) {
  const locale = context.params.locale as Locale;
  const ui = blogUi(locale);
  const posts = await getPosts(locale);
  return rss({
    title: ui.rssTitle,
    description: ui.description,
    site: context.site!,
    items: posts.map((post) => ({
      title: post.data.title,
      description: post.data.description,
      pubDate: post.data.date,
      link: postHref(locale, postSlug(post)),
      categories: [ui.categories[post.data.category], ...post.data.tags],
      author: post.data.author,
    })),
    customData: `<language>${LOCALE_INFO[locale].lang}</language>`,
  });
}

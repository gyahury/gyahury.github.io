import rss from '@astrojs/rss';
import type { APIContext } from 'astro';
import { langPaths, t, type Lang } from '../../i18n';
import { getPostsByLang, postUrl } from '../../posts';

export const getStaticPaths = langPaths;

export async function GET(context: APIContext) {
  const lang = context.params.lang as Lang;
  const s = t(lang);
  const posts = await getPostsByLang(lang);
  return rss({
    title: `${s.siteTitle} (${lang})`,
    description: s.tagline,
    site: context.site!,
    items: posts.map((post) => ({
      title: post.data.title,
      description: post.data.description,
      pubDate: post.data.date,
      link: postUrl(post),
    })),
  });
}

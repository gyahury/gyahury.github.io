import { getCollection, type CollectionEntry } from 'astro:content';
import type { Lang } from './i18n';

export type Post = CollectionEntry<'posts'>;

/** "bq-write-truncate/ja" -> { slug: "bq-write-truncate", lang: "ja" } */
export function splitId(id: string) {
  const parts = id.split('/');
  const lang = parts.pop() as Lang;
  return { slug: parts.join('/'), lang };
}

/** Published posts (drafts are shown only in `astro dev`). */
export async function getPosts() {
  const all = await getCollection('posts', ({ data }) => import.meta.env.DEV || !data.draft);
  return all.sort((a, b) => b.data.date.getTime() - a.data.date.getTime());
}

export async function getPostsByLang(lang: Lang, type?: Post['data']['type']) {
  const posts = await getPosts();
  return posts.filter((p) => splitId(p.id).lang === lang && (!type || p.data.type === type));
}

export function postUrl(post: Post) {
  const { slug, lang } = splitId(post.id);
  return `/${lang}/posts/${slug}/`;
}

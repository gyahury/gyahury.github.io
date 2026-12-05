export const LANGS = ['ja', 'en', 'ko'] as const;
export type Lang = (typeof LANGS)[number];
export const DEFAULT_LANG: Lang = 'ja';

export const LANG_LABEL: Record<Lang, string> = {
  ja: '日本語',
  en: 'English',
  ko: '한국어',
};

const ui = {
  ja: {
    siteTitle: 'gyahury',
    tagline: 'データエンジニアの技術ノート',
    home: 'ホーム',
    blog: 'ブログ',
    cases: 'ケーススタディ',
    about: 'プロフィール',
    latest: '最新の記事',
    allPosts: 'すべての記事',
    noPosts: 'まだ記事がありません。',
    casesComing: 'ケーススタディは準備中です。',
    publishedOn: '公開',
    updatedOn: '更新',
    otherLangs: 'この記事の他の言語',
    tags: 'タグ',
  },
  en: {
    siteTitle: 'gyahury',
    tagline: "A data engineer's technical notes",
    home: 'Home',
    blog: 'Blog',
    cases: 'Case studies',
    about: 'About',
    latest: 'Latest posts',
    allPosts: 'All posts',
    noPosts: 'No posts yet.',
    casesComing: 'Case studies are coming soon.',
    publishedOn: 'Published',
    updatedOn: 'Updated',
    otherLangs: 'Also available in',
    tags: 'Tags',
  },
  ko: {
    siteTitle: 'gyahury',
    tagline: '데이터 엔지니어의 기술 노트',
    home: '홈',
    blog: '블로그',
    cases: '케이스 스터디',
    about: '소개',
    latest: '최신 글',
    allPosts: '전체 글',
    noPosts: '아직 글이 없습니다.',
    casesComing: '케이스 스터디는 준비 중입니다.',
    publishedOn: '게시',
    updatedOn: '수정',
    otherLangs: '다른 언어로 보기',
    tags: '태그',
  },
} as const;

export function t(lang: Lang) {
  return ui[lang];
}

export function isLang(value: string | undefined): value is Lang {
  return !!value && (LANGS as readonly string[]).includes(value);
}

export function formatDate(date: Date, lang: Lang) {
  const locale = { ja: 'ja-JP', en: 'en-US', ko: 'ko-KR' }[lang];
  return date.toLocaleDateString(locale, { year: 'numeric', month: 'short', day: 'numeric' });
}

export function langPaths() {
  return LANGS.map((lang) => ({ params: { lang } }));
}

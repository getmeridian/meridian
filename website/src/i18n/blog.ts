/** Localized strings for the 4-language blog UI (en, ru, fa, zh). */
import type { Locale } from './locales';

export const BLOG_CATEGORIES = [
  'release',
  'deep-dive',
  'security',
  'guide',
  'engineering',
  'comparison',
] as const;

export type BlogCategory = (typeof BLOG_CATEGORIES)[number];

export interface BlogUi {
  eyebrow: string;
  title: string;
  heading: string;
  description: string;
  rssTitle: string;
  rssLabel: string;
  allPosts: string;
  categoriesLabel: string;
  featuredLabel: string;
  readArticle: string;
  backToAll: string;
  published: string;
  updated: string;
  tocHeading: string;
  tocSections: (count: number) => string;
  readingTime: (minutes: number) => string;
  categoryCount: (count: number, categoryName: string) => string;
  moreHeading: string;
  prevPost: string;
  nextPost: string;
  ctaEyebrow: string;
  ctaTitle: string;
  ctaBody: string;
  ctaDocs: string;
  ctaDemo: string;
  categories: Record<BlogCategory, string>;
}

export const BLOG_UI: Record<Locale, BlogUi> = {
  en: {
    eyebrow: 'Meridian Journal',
    title: 'Meridian Blog',
    heading: 'Notes on self-hosted access, censorship resistance, and engineering',
    description:
      'Deep dives on VLESS+Reality, server hardening, VPS selection, tool comparisons, and the architecture behind Meridian 4.',
    rssTitle: 'Meridian Blog',
    rssLabel: 'RSS feed',
    allPosts: 'All posts',
    categoriesLabel: 'Filter posts by category',
    featuredLabel: 'Featured',
    readArticle: 'Read article',
    backToAll: 'All posts',
    published: 'Published',
    updated: 'Updated',
    tocHeading: 'In this article',
    tocSections: (n) => `${n} sections`,
    readingTime: (m) => `${m} min read`,
    categoryCount: (n, name) => `${n} ${n === 1 ? 'article' : 'articles'} in ${name} on the Meridian blog.`,
    moreHeading: 'Continue reading',
    prevPost: 'Older post',
    nextPost: 'Newer post',
    ctaEyebrow: 'Try Meridian 4',
    ctaTitle: 'Deploy a native, zero-Docker VPN server in minutes',
    ctaBody:
      'One guided command configures Xray, nginx SNI routing, short-lived IP certificates, a built-in web panel, and one-tap connection pages.',
    ctaDocs: 'Read getting started',
    ctaDemo: 'Explore interactive demo',
    categories: {
      release: 'Release',
      'deep-dive': 'Technical Deep-Dive',
      security: 'Security',
      guide: 'Guide',
      engineering: 'Engineering',
      comparison: 'Comparison',
    },
  },
  ru: {
    eyebrow: 'Журнал Meridian',
    title: 'Блог Meridian',
    heading: 'Статьи о своём доступе, обходе блокировок и инженерии',
    description:
      'Подробные разборы VLESS+Reality, защиты серверов, выбора VPS, сравнения инструментов и архитектуры Meridian 4.',
    rssTitle: 'Блог Meridian',
    rssLabel: 'RSS-лента',
    allPosts: 'Все статьи',
    categoriesLabel: 'Фильтр статей по рубрикам',
    featuredLabel: 'Главная статья',
    readArticle: 'Читать статью',
    backToAll: 'Все статьи',
    published: 'Опубликовано',
    updated: 'Обновлено',
    tocHeading: 'Содержание статьи',
    tocSections: (n) => `${n} разделов`,
    readingTime: (m) => `${m} мин чтения`,
    categoryCount: (n, name) => `Статьи в рубрике «${name}» в блоге Meridian (${n}).`,
    moreHeading: 'Читать дальше',
    prevPost: 'Предыдущая статья',
    nextPost: 'Следующая статья',
    ctaEyebrow: 'Попробуйте Meridian 4',
    ctaTitle: 'Разверните лёгкий VPN-сервер без Docker за несколько минут',
    ctaBody:
      'Один мастер настроит Xray, SNI-маршрутизацию nginx, сертификат на IP, встроенную панель управления и страницы подключения в одно касание.',
    ctaDocs: 'Открыть быстрый старт',
    ctaDemo: 'Посмотреть демо',
    categories: {
      release: 'Релиз',
      'deep-dive': 'Разбор протоколов',
      security: 'Безопасность',
      guide: 'Руководство',
      engineering: 'Инженерия',
      comparison: 'Сравнение',
    },
  },
  fa: {
    eyebrow: 'نشریه Meridian',
    title: 'وبلاگ Meridian',
    heading: 'یادداشت‌هایی درباره دسترسی خودمیزبان، مقاومت در برابر سانسور و مهندسی',
    description:
      'بررسی عمیق VLESS+Reality، امن‌سازی سرور، انتخاب VPS، مقایسه ابزارها و معماری Meridian 4.',
    rssTitle: 'وبلاگ Meridian',
    rssLabel: 'خوراک RSS',
    allPosts: 'همه نوشته‌ها',
    categoriesLabel: 'فیلتر نوشته‌ها بر اساس موضوع',
    featuredLabel: 'برگزیده',
    readArticle: 'خواندن مقاله',
    backToAll: 'همه نوشته‌ها',
    published: 'انتشار',
    updated: 'به‌روزرسانی',
    tocHeading: 'در این مقاله',
    tocSections: (n) => `${n} بخش`,
    readingTime: (m) => `${m} دقیقه مطالعه`,
    categoryCount: (n, name) => `${n} نوشته در دسته «${name}» در وبلاگ Meridian.`,
    moreHeading: 'ادامه مطالعه',
    prevPost: 'نوشته قدیمی‌تر',
    nextPost: 'نوشته جدیدتر',
    ctaEyebrow: 'آزمایش Meridian 4',
    ctaTitle: 'یک سرور VPN بومی و بدون Docker را در چند دقیقه راه‌اندازی کنید',
    ctaBody:
      'یک راهنمای تعاملی Xray، مسیریابی SNI در nginx، گواهی کوتاه‌مدت IP، پنل وب داخلی و صفحات اتصال تک‌لمسی را پیکربندی می‌کند.',
    ctaDocs: 'شروع کار در مستندات',
    ctaDemo: 'مشاهده دموی تعاملی',
    categories: {
      release: 'انتشار',
      'deep-dive': 'بررسی فنی عمیق',
      security: 'امنیت',
      guide: 'راهنما',
      engineering: 'مهندسی',
      comparison: 'مقایسه',
    },
  },
  zh: {
    eyebrow: 'Meridian 专栏',
    title: 'Meridian 博客',
    heading: '关于自建访问、抗审查机制与系统工程的技术文章',
    description:
      '深入解析 VLESS+Reality、服务器安全加固、VPS 挑选、工具对比以及 Meridian 4 的原生架构。',
    rssTitle: 'Meridian 博客',
    rssLabel: 'RSS 订阅',
    allPosts: '全部文章',
    categoriesLabel: '按分类筛选文章',
    featuredLabel: '精选文章',
    readArticle: '阅读全文',
    backToAll: '全部文章',
    published: '发布于',
    updated: '更新于',
    tocHeading: '文章目录',
    tocSections: (n) => `${n} 个小节`,
    readingTime: (m) => `约 ${m} 分钟`,
    categoryCount: (n, name) => `Meridian 博客「${name}」分类下共 ${n} 篇文章。`,
    moreHeading: '继续阅读',
    prevPost: '上一篇',
    nextPost: '下一篇',
    ctaEyebrow: '试用 Meridian 4',
    ctaTitle: '几分钟内部署零 Docker 的轻量原生 VPN 服务器',
    ctaBody:
      '通过引导式向导自动配置 Xray、nginx SNI 分流、短期 IP 证书、内置管理面板和一键连接页。',
    ctaDocs: '查看快速开始',
    ctaDemo: '体验交互式演示',
    categories: {
      release: '版本发布',
      'deep-dive': '技术深潜',
      security: '安全加固',
      guide: '实用指南',
      engineering: '系统工程',
      comparison: '工具对比',
    },
  },
};

export function blogUi(locale: Locale): BlogUi {
  return BLOG_UI[locale];
}

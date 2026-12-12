import { defineCollection } from 'astro:content';
import { z } from 'astro/zod';
import { glob } from 'astro/loaders';
import { i18nLoader } from '@astrojs/starlight/loaders';
import { docsSchema, i18nSchema } from '@astrojs/starlight/schema';

const docs = defineCollection({
  // [a-z]* excludes the contributor notes (CLAUDE.md) from the docs
  loader: glob({ pattern: '**/[a-z]*.md', base: './src/content/docs' }),
  schema: docsSchema(),
});

const i18n = defineCollection({
  loader: i18nLoader(),
  schema: i18nSchema({
    extend: z.object({
      'meridian.nav.blog': z.string(),
      'meridian.nav.demo': z.string(),
      'meridian.page.tools': z.string(),
      'meridian.page.copy': z.string(),
      'meridian.page.copied': z.string(),
      'meridian.page.view': z.string(),
      'meridian.page.open': z.string(),
      'meridian.page.prompt': z.string(),
    }),
  }),
});

const blog = defineCollection({
  loader: glob({ pattern: '{en,ru,fa,zh}/**/*.md', base: './src/content/blog' }),
  schema: z.object({
    title: z.string(),
    description: z.string(),
    date: z.coerce.date(),
    updated: z.coerce.date().optional(),
    author: z.string(),
    category: z.enum(['release', 'deep-dive', 'security', 'guide', 'engineering', 'comparison']),
    tags: z.array(z.string()),
    readingTime: z.number(),
    featured: z.boolean().optional(),
    heroAlt: z.string().optional(),
  }),
});

export const collections = { docs, i18n, blog };

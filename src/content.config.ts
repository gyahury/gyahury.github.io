import { defineCollection } from 'astro:content';
import { glob } from 'astro/loaders';
import { z } from 'astro/zod';

// One folder per post, one file per language:
//   src/content/posts/<slug>/ja.md | en.md | ko.md
const posts = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/posts' }),
  schema: z.object({
    title: z.string(),
    description: z.string(),
    date: z.coerce.date(),
    updated: z.coerce.date().optional(),
    tags: z.array(z.string()).default([]),
    type: z.enum(['blog', 'case', 'project']).default('blog'),
    draft: z.boolean().default(false),
    series: z.string().optional(),
    // Settings for publishing to other platforms (used by later scripts)
    syndicate: z
      .object({
        zenn: z.boolean().default(false),
        zenn_emoji: z.string().optional(),
        devto: z.boolean().default(false),
        devto_id: z.number().nullable().optional(),
      })
      .optional(),
  }),
});

export const collections = { posts };

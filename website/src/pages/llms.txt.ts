import type { APIRoute } from 'astro';
import { LOCALES, LOCALE_INFO } from '../i18n/locales';
import { docsInOrder, markdownResponse } from '../lib/docs-markdown';
import { PACKAGE, REPOSITORY, SITE, projectVersion } from '../lib/project.mjs';

export const GET: APIRoute = async () => {
  const docs = await docsInOrder('en');
  const version = projectVersion();
  const lines = [
    '# Meridian',
    '',
    `> Meridian ${version} (meridian-vpn) is an open-source, self-hosted VPN panel and CLI for Xray. It sets up VLESS Reality, XHTTP and Hysteria2 on a Debian or Ubuntu VPS without Docker or a domain.`,
    '',
    `Server owners can install the documented release with \`uv tool install 'meridian-vpn==${version}'\` and run \`meridian setup\` interactively. Someone who received a private link only needs a client app. Keep connection and subscription links private.`,
    '',
    '## Agents',
    '',
    `- [CLI guide for agents](${SITE}/agents.md): read before running commands, also available as \`meridian help agents\``,
    `- [Troubleshooting reference](${SITE}/ai/reference.md): command reference, architecture and diagnostics in one file`,
    '',
    '## Docs',
    '',
    ...docs.map((doc) => `- [${doc.data.title}](${SITE}/${doc.id}.md): ${doc.data.description ?? ''}`),
    '',
    '## Optional',
    '',
    ...LOCALES.filter((locale) => locale !== 'en').map(
      (locale) => `- [${LOCALE_INFO[locale].label}](${SITE}/${locale}/getting-started.md): localized setup guide`,
    ),
    `- [All English guides](${SITE}/llms-full.txt)`,
    `- [Source code](${REPOSITORY})`,
    `- [meridian-vpn ${version} on PyPI](${PACKAGE}${version}/)`,
    '',
  ];
  return markdownResponse(lines.join('\n'));
};

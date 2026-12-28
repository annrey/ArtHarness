export interface ReferenceEntry {
  id: string;
  columns: string[];
}

export interface ReferenceSection {
  id: string;
  title: string;
  entries: ReferenceEntry[];
}

export interface ReferenceLink {
  label: string;
  url: string;
}

export function extractReferenceLinks(text: string): ReferenceLink[] {
  return Array.from(text.matchAll(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g), (match) => ({
    label: match[1],
    url: match[2],
  }));
}

/** Parse the curated Markdown index (headings, table rows and bullet entries).
 * Markdown is the only source of truth; no remote content is fetched.
 */
export function parseReferenceCatalog(markdown: string): ReferenceSection[] {
  const sections: ReferenceSection[] = [];
  let current: ReferenceSection | undefined;
  for (const raw of markdown.split(/\r?\n/)) {
    const line = raw.trim();
    if (!line) continue;
    const heading = /^#{2,3}\s+(.+)$/.exec(line);
    if (heading) {
      current = { id: `section-${sections.length}`, title: heading[1], entries: [] };
      sections.push(current);
      continue;
    }
    if (!current) continue;
    if (line.startsWith('|')) {
      const columns = line.split('|').slice(1, -1).map((part) => part.trim());
      if (columns.length < 2) continue;
      if (columns.every((part) => /^:?-+:?$/.test(part))) continue;
      if (/^(参考链接|链接|资产|项目|对应路线)\s*$/.test(columns[0])) continue;
      current.entries.push({ id: `${current.id}-${current.entries.length}`, columns });
    } else {
      current.entries.push({
        id: `${current.id}-${current.entries.length}`,
        columns: [line.replace(/^[-*>]\s+/, '')],
      });
    }
  }
  return sections.filter((section) => section.entries.length > 0);
}

export function filterReferenceCatalog(
  sections: ReferenceSection[],
  category: string,
  query: string
): ReferenceSection[] {
  const tokens = query.trim().toLowerCase().split(/\s+/).filter(Boolean);
  return sections
    .filter((section) => category === 'all' || section.id === category)
    .map((section) => ({
      ...section,
      entries: section.entries.filter((entry) => {
        const haystack = [section.title, ...entry.columns].join(' ').toLowerCase();
        return tokens.every((token) => haystack.includes(token));
      }),
    }))
    .filter((section) => section.entries.length > 0);
}

export function countReferenceLinks(sections: ReferenceSection[]): number {
  return new Set(
    sections.flatMap((section) =>
      section.entries.flatMap((entry) =>
        entry.columns.flatMap((column) => extractReferenceLinks(column).map((link) => link.url))
      )
    )
  ).size;
}

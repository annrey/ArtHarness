import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  countReferenceLinks,
  filterReferenceCatalog,
  parseReferenceCatalog,
} from './referenceCatalog';

const index = readFileSync(new URL('../../docs/art-reference-index.md', import.meta.url), 'utf-8');

test('reference catalog is readable and curated from the single Markdown source', () => {
  const sections = parseReferenceCatalog(index);
  assert.ok(sections.length >= 11);
  assert.ok(countReferenceLinks(sections) >= 180);
  assert.ok(sections.some((s) => s.title.includes('Fab')));
  assert.ok(sections.some((s) => s.title.includes('人物')));
  assert.ok(!index.match(/https?:\/\/(?:chatgpt\.com|app\.notion\.com)\/|Sentinel_|libfile_/));
});

test('reference filters narrow results by title, content, URL and category', () => {
  const sections = parseReferenceCatalog(index);
  const matches = filterReferenceCatalog(sections, 'all', 'ZZZ Studio');
  assert.ok(matches.length > 0);
  assert.ok(matches.some((s) => s.entries.some((e) => e.columns.join(' ').includes('zzz-studio.app'))));
  const material = sections.find((s) => s.title.includes('材质'));
  assert.ok(material);
  assert.equal(filterReferenceCatalog(sections, material.id, '').length, 1);
  assert.equal(filterReferenceCatalog(sections, 'all', 'not-a-real-reference-001').length, 0);
});

test('table header and separators are not entries; one row can have several links', () => {
  const sections = parseReferenceCatalog('# Title\n## 1｜示例\n| 参考链接 | 用法 |\n|---|---|\n| [A](https://example.com/a) · [B](https://example.com/b) | 研究 |\n- [A](https://example.com/a)');
  assert.equal(sections[0].entries.length, 2);
  assert.equal(countReferenceLinks(sections), 2);
});

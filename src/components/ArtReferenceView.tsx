import { useMemo, useState } from 'react';
import { ExternalLink, Search, Download } from 'lucide-react';
import referenceIndex from '../../docs/art-reference-index.md?raw';
import {
  countReferenceLinks,
  filterReferenceCatalog,
  parseReferenceCatalog,
} from '../utils/referenceCatalog';

const SECTIONS = parseReferenceCatalog(referenceIndex);
const TOTAL_LINKS = countReferenceLinks(SECTIONS);

/** Render links and text only, without executing source Markdown or loading
 * remote media. The curated source includes labels, usage and license caveats.
 */
function ReferenceText({ text }: { text: string }) {
  const pattern = /\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g;
  const pieces = [];
  let cursor = 0;
  for (const match of text.matchAll(pattern)) {
    const index = match.index ?? 0;
    if (index > cursor) pieces.push(
      <span key={`text-${index}`}>{text.slice(cursor, index).replace(/\*\*/g, '')}</span>
    );
    pieces.push(
      <a key={`link-${index}`} href={match[2]} target="_blank" rel="noopener noreferrer"
        className="inline text-[#E1C4A7] underline decoration-[#685A4E] underline-offset-4 hover:text-white focus-visible:outline-2 focus-visible:outline-[#F4F1EA] break-all">
        {match[1]} <ExternalLink className="inline w-3 h-3 align-baseline" aria-hidden="true" />
      </a>
    );
    cursor = index + match[0].length;
  }
  if (cursor < text.length) pieces.push(
    <span key="tail">{text.slice(cursor).replace(/\*\*/g, '')}</span>
  );
  return <>{pieces}</>;
}

export function ArtReferenceView() {
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState('all');
  const visible = useMemo(() => filterReferenceCatalog(SECTIONS, category, query), [category, query]);
  const entryCount = visible.reduce((sum, section) => sum + section.entries.length, 0);
  const exportIndex = () => {
    const url = URL.createObjectURL(new Blob([referenceIndex], { type: 'text/markdown;charset=utf-8' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = '美术资产与技术参考总索引.md';
    link.click();
    URL.revokeObjectURL(url);
  };

  return (
    <section className="space-y-8">
      <header className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 pb-6 border-b border-[#222126]">
        <div className="space-y-2">
          <p className="text-xs tracking-widest text-[#9E9992]">参考藏书 · ART LIBRARY</p>
          <h1 className="font-editorial text-2xl sm:text-3xl font-semibold text-[#F4F1EA]">美术资产与技术参考</h1>
          <p className="text-sm text-[#9E9992]">从原画、分件建模、蒙皮动作到引擎材质、VFX 与实机验收。</p>
          <p className="text-xs text-[#9E9992]">收录 {TOTAL_LINKS} 个不同来源链接。历史资料与候选工具不是实时授权审计，也不等于已安装或已验收。</p>
        </div>
        <button type="button" onClick={exportIndex}
          className="self-start sm:self-auto inline-flex items-center gap-2 px-4 py-2 text-sm text-[#D8D4CC] border border-[#343138] rounded-md hover:bg-[#19181C]">
          <Download className="w-4 h-4" aria-hidden="true" /> 下载 Markdown
        </button>
      </header>
      <div className="flex flex-col lg:flex-row gap-4 lg:items-center">
        <label className="relative flex-1 block">
          <span className="sr-only">搜索美术参考</span>
          <Search className="absolute top-3 left-3 w-4 h-4 text-[#9E9992]" aria-hidden="true" />
          <input value={query} onChange={(event) => setQuery(event.target.value)}
            placeholder="搜索 Blender、角色、材质、VFX、链接…"
            className="w-full bg-[#131216] border border-[#343138] rounded-md py-2.5 pl-10 pr-3 text-sm text-[#F4F1EA] placeholder:text-[#8E8A84] focus-visible:outline-2 focus-visible:outline-[#E1C4A7]" />
        </label>
        <label className="flex items-center gap-2 text-sm text-[#9E9992]"><span>分类</span>
          <select value={category} onChange={(event) => setCategory(event.target.value)}
            className="max-w-full bg-[#131216] border border-[#343138] rounded-md py-2.5 px-3 text-[#F4F1EA] text-sm">
            <option value="all">全部资料</option>
            {SECTIONS.map((section) => <option key={section.id} value={section.id}>{section.title}</option>)}
          </select>
        </label>
      </div>
      <div className="text-xs text-[#9E9992] flex items-center justify-between">
        <span role="status">显示 {visible.length} 个分类 · {entryCount} 条记录</span>
        {(query || category !== 'all') && <button type="button" onClick={() => { setQuery(''); setCategory('all'); }}
          className="underline underline-offset-4 hover:text-white">清除筛选</button>}
      </div>
      {entryCount === 0 && <p className="border border-[#27262B] rounded-md py-12 text-center text-sm text-[#9E9992]" role="status">无匹配参考，请调整搜索词或分类。</p>}
      {visible.map((section) => (
        <section key={section.id} className="space-y-3" aria-labelledby={section.id}>
          <h2 id={section.id} className="font-editorial text-xl font-semibold text-[#F4F1EA] border-b border-[#29282D] pb-2">{section.title}</h2>
          <ul className="border border-[#29282D] rounded-md divide-y divide-[#29282D] overflow-hidden">
            {section.entries.map((entry) => (
              <li key={entry.id} className="px-4 py-3 sm:px-5 sm:py-4 bg-[#111015]">
                {entry.columns.map((column, index) => (
                  <p key={index} className={index === 0 ? 'text-sm font-medium leading-7 text-[#F4F1EA]' : 'text-xs leading-6 mt-1 text-[#B3AFA6]'}>
                    <ReferenceText text={column} />
                  </p>
                ))}
              </li>
            ))}
          </ul>
        </section>
      ))}
    </section>
  );
}

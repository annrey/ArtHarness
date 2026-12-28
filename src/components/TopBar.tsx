import { Menu, Plus, X } from 'lucide-react';
import { useState } from 'react';

export type WorkspaceTab = 'board' | 'harness' | 'palettes' | 'assets' | 'references';

interface TopBarProps {
  activeTab: WorkspaceTab;
  accentHex: string;
  onSelectTab: (tab: WorkspaceTab) => void;
  onOpenCreateModal: () => void;
}

const NAV_ITEMS: { id: WorkspaceTab; label: string }[] = [
  { id: 'board', label: '灵感展墙' },
  { id: 'harness', label: '约束工坊' },
  { id: 'palettes', label: '颜料画室' },
  { id: 'assets', label: '资产台账' },
  { id: 'references', label: '美术参考' },
];

export function TopBar({
  activeTab,
  accentHex,
  onSelectTab,
  onOpenCreateModal,
}: TopBarProps) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <header className="sticky top-0 z-40 bg-[#0A0A0B]/90 backdrop-blur-md border-b border-[#222126]">
      <div className="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-10 h-15 flex items-center justify-between gap-8">
        {/* Zone 1: Editorial Serif Brand Wordmark */}
        <button
          type="button"
          onClick={() => {
            onSelectTab('board');
            setMobileMenuOpen(false);
          }}
          className="font-editorial text-lg sm:text-xl font-semibold tracking-wide text-[#F4F1EA] hover:text-white transition-colors whitespace-nowrap shrink-0 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#F4F1EA]"
        >
          画枢 StyleHarness
        </button>

        {/* Zone 2: Clean Single-Line Editorial Navigation */}
        <nav
          aria-label="主工作区导航"
          className="hidden lg:flex items-center gap-6"
        >
          {NAV_ITEMS.map((item) => {
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                aria-current={active ? 'page' : undefined}
                onClick={() => onSelectTab(item.id)}
                className={`relative py-4 text-sm font-medium transition-colors whitespace-nowrap shrink-0 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#F4F1EA] ${
                  active
                    ? 'text-[#F4F1EA]'
                    : 'text-[#8E8A84] hover:text-[#EAE6DD]'
                }`}
              >
                {item.label}
                {active && (
                  <span
                    aria-hidden="true"
                    style={{ backgroundColor: accentHex }}
                    className="absolute inset-x-0 bottom-0 h-[2px] transition-colors duration-300"
                  />
                )}
              </button>
            );
          })}
        </nav>

        {/* Zone 3: Gallery Ivory Primary Action */}
        <div className="flex items-center gap-3 shrink-0">
          <button
            type="button"
            onClick={onOpenCreateModal}
            className="inline-flex items-center gap-1.5 px-4 py-2 text-xs sm:text-sm font-medium text-[#0A0A0B] bg-[#F4F1EA] hover:bg-white rounded-md transition-colors whitespace-nowrap shrink-0 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#F4F1EA]"
          >
            <Plus className="w-4 h-4 shrink-0" aria-hidden="true" />
            <span>新建规范</span>
          </button>

          <button
            type="button"
            aria-label={mobileMenuOpen ? '关闭导航菜单' : '打开导航菜单'}
            aria-expanded={mobileMenuOpen}
            onClick={() => setMobileMenuOpen((prev) => !prev)}
            className="lg:hidden inline-flex items-center justify-center w-10 h-10 rounded-md border border-[#26252B] text-[#D8D4CC] hover:bg-[#141417] transition-colors"
          >
            {mobileMenuOpen ? (
              <X className="w-5 h-5" aria-hidden="true" />
            ) : (
              <Menu className="w-5 h-5" aria-hidden="true" />
            )}
          </button>
        </div>
      </div>

      {/* Mobile Navigation Drawer */}
      {mobileMenuOpen && (
        <nav
          aria-label="移动端主导航"
          className="lg:hidden border-t border-[#222126] bg-[#0F0F12] px-4 py-2 flex flex-col gap-1"
        >
          {NAV_ITEMS.map((item) => {
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                aria-current={active ? 'page' : undefined}
                onClick={() => {
                  onSelectTab(item.id);
                  setMobileMenuOpen(false);
                }}
                className={`w-full text-left px-3 py-2.5 rounded-md text-sm font-medium transition-colors ${
                  active
                    ? 'bg-[#1A191E] text-[#F4F1EA]'
                    : 'text-[#8E8A84] hover:text-[#F4F1EA] hover:bg-[#141417]'
                }`}
              >
                {item.label}
              </button>
            );
          })}
        </nav>
      )}
    </header>
  );
}

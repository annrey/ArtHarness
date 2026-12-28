import { MessageSquarePlus } from 'lucide-react';
import { useState } from 'react';
import type { ProjectAsset, ReviewComment } from '../../types/harness';

interface AssetReviewNotesProps {
  asset: ProjectAsset;
  onAddComment: (assetId: string, comment: ReviewComment) => void;
}

export function AssetReviewNotes({
  asset,
  onAddComment,
}: AssetReviewNotesProps) {
  const [commentAuthor, setCommentAuthor] = useState('');
  const [commentText, setCommentText] = useState('');
  const [commentError, setCommentError] = useState('');

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!commentText.trim()) {
      setCommentError('请输入评审意见内容。');
      return;
    }
    onAddComment(asset.id, {
      id: `cmt-${Date.now()}`,
      author: commentAuthor.trim() || '项目负责人',
      role: '风格评审',
      content: commentText.trim(),
      timestamp: '刚刚',
    });
    setCommentText('');
    setCommentError('');
  };

  return (
    <div className="space-y-3 pt-4 border-t border-[#222126]">
      <div className="text-xs font-medium text-[#EAE6DD]">
        评审记录（只追加，{asset.notes.length}）
      </div>
      {asset.notes.length > 0 && (
        <ul className="space-y-2.5 max-h-40 overflow-y-auto">
          {asset.notes.map((n) => (
            <li
              key={n.id}
              className="p-3 bg-[#0D0D10] border border-[#222126] rounded-sm space-y-1 text-xs"
            >
              <div className="flex items-center justify-between text-[11px] text-[#8E8A84]">
                <span className="text-[#EAE6DD] font-medium">
                  {n.author} · {n.role}
                </span>
                <span className="font-mono">{n.timestamp}</span>
              </div>
              <p className="text-[#D8D4CC] leading-relaxed">{n.content}</p>
            </li>
          ))}
        </ul>
      )}

      <form onSubmit={handleSubmit} className="space-y-2">
        <div className="flex gap-2">
          <input
            type="text"
            aria-label="评审人姓名"
            value={commentAuthor}
            onChange={(e) => setCommentAuthor(e.target.value)}
            placeholder="你的名字"
            className="w-28 h-8 px-2.5 text-xs bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
          />
          <input
            type="text"
            aria-label="添加评审意见"
            value={commentText}
            onChange={(e) => setCommentText(e.target.value)}
            placeholder="输入返修说明或评审备注..."
            className="flex-1 h-8 px-2.5 text-xs bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
          />
          <button
            type="submit"
            aria-label="提交评审意见"
            className="inline-flex items-center justify-center px-3 h-8 text-xs font-medium text-[#0A0A0B] bg-[#F4F1EA] hover:bg-white rounded-sm shrink-0"
          >
            <MessageSquarePlus className="w-3.5 h-3.5" />
          </button>
        </div>
        {commentError && (
          <p className="text-xs text-[#E57373]">{commentError}</p>
        )}
      </form>
    </div>
  );
}

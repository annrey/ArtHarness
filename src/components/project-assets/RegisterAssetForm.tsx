import { X } from 'lucide-react';
import { useState } from 'react';
import type {
  DisciplineType,
  ProjectAsset,
  StyleHarness,
} from '../../types/harness';
import {
  formatHarnessRef,
  isValidHex,
  normalizeHex,
} from '../../utils/harnessEngine';

interface RegisterAssetFormProps {
  harnesses: StyleHarness[];
  onClose: () => void;
  onCreate: (asset: ProjectAsset) => void;
}

export function RegisterAssetForm({
  harnesses,
  onClose,
  onCreate,
}: RegisterAssetFormProps) {
  const [newCode, setNewCode] = useState('');
  const [newName, setNewName] = useState('');
  const [newProject, setNewProject] = useState('');
  const [newDiscipline, setNewDiscipline] = useState<DisciplineType>('2D');
  const [newAssignee, setNewAssignee] = useState('');
  const [newHarnessId, setNewHarnessId] = useState(harnesses[0]?.id ?? '');
  const [newFilePath, setNewFilePath] = useState('');
  const [newDominantHex, setNewDominantHex] = useState('');
  const [createError, setCreateError] = useState('');

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim() || !newCode.trim() || !newAssignee.trim()) {
      setCreateError('请填写资产编号、名称与负责人。');
      return;
    }
    const trimmedHex = newDominantHex.trim();
    if (trimmedHex && !isValidHex(trimmedHex)) {
      setCreateError('若填写主色 HEX，请确认格式有效（如 #4A6B67）；也可留空标记待测。');
      return;
    }
    const targetHarness =
      harnesses.find((h) => h.id === newHarnessId) ?? harnesses[0];
    const targetHarnessId = targetHarness?.id ?? '';
    const targetHarnessRef = targetHarness
      ? formatHarnessRef(targetHarness.id, targetHarness.version)
      : '';

    const created: ProjectAsset = {
      id: `ast-${Date.now()}`,
      assetCode: newCode.trim().toUpperCase(),
      name: newName.trim(),
      projectName: newProject.trim() || '当前游戏项目',
      discipline: newDiscipline,
      assignee: newAssignee.trim(),
      harnessId: targetHarnessId,
      harnessRef: targetHarnessRef,
      filePath:
        newFilePath.trim() ||
        `/assets/${newDiscipline.toLowerCase()}/${newCode.trim().toLowerCase()}`,
      updatedAt: '刚刚',
      metrics: {
        // Leave unmeasured fields undefined so newly registered assets start honestly as "untested"
        dominantHex: trimmedHex ? normalizeHex(trimmedHex) : undefined,
      },
      notes: [],
    };
    onCreate(created);
    onClose();
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="p-5 bg-[#121215] border border-[#34323B] rounded-md space-y-4"
    >
      <div className="flex items-center justify-between">
        <div>
          <h2 className="font-editorial text-lg font-semibold text-[#F4F1EA]">
            登记并绑定新的游戏资产
          </h2>
          <p className="text-[11px] text-[#8E8A84] mt-0.5">
            仅开放 2D / 3D 通道（SpatialAudio 与 FilmGrading 已在 P0 冻结）。未录入实测值的资产将按 Fail-Closed 初始标记为「待测」。
          </p>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="关闭新增资产表单"
          className="text-[#8E8A84] hover:text-white"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
        <div>
          <label
            htmlFor="new-asset-code"
            className="block text-xs text-[#8E8A84] mb-1"
          >
            资产编号 *
          </label>
          <input
            id="new-asset-code"
            type="text"
            value={newCode}
            onChange={(e) => setNewCode(e.target.value)}
            placeholder="例如：PRP-LANTERN-01"
            className="w-full h-9 px-3 text-xs font-mono bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm focus:outline-none focus:border-[#F4F1EA]"
          />
        </div>

        <div>
          <label
            htmlFor="new-asset-name"
            className="block text-xs text-[#8E8A84] mb-1"
          >
            资产名称 *
          </label>
          <input
            id="new-asset-name"
            type="text"
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            placeholder="例如：观察塔警戒灯柱"
            className="w-full h-9 px-3 text-xs bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm focus:outline-none focus:border-[#F4F1EA]"
          />
        </div>

        <div>
          <label
            htmlFor="new-asset-discipline"
            className="block text-xs text-[#8E8A84] mb-1"
          >
            制作管线
          </label>
          <select
            id="new-asset-discipline"
            value={newDiscipline}
            onChange={(e) =>
              setNewDiscipline(e.target.value as DisciplineType)
            }
            className="w-full h-9 px-3 text-xs bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
          >
            <option value="2D">2D 视觉</option>
            <option value="3D">3D 渲染</option>
            <option value="SpatialAudio" disabled>
              空间音频（已冻结）
            </option>
            <option value="FilmGrading" disabled>
              影视调色（已冻结）
            </option>
          </select>
        </div>

        <div>
          <label
            htmlFor="new-asset-harness"
            className="block text-xs text-[#8E8A84] mb-1"
          >
            绑定风格规范（固定版本）
          </label>
          <select
            id="new-asset-harness"
            value={newHarnessId}
            onChange={(e) => setNewHarnessId(e.target.value)}
            className="w-full h-9 px-3 text-xs bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
          >
            {harnesses.map((h) => (
              <option key={h.id} value={h.id}>
                {h.code} · {h.name} ({h.version})
              </option>
            ))}
          </select>
        </div>

        <div>
          <label
            htmlFor="new-asset-assignee"
            className="block text-xs text-[#8E8A84] mb-1"
          >
            负责人 *
          </label>
          <input
            id="new-asset-assignee"
            type="text"
            value={newAssignee}
            onChange={(e) => setNewAssignee(e.target.value)}
            placeholder="例如：林美术"
            className="w-full h-9 px-3 text-xs bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
          />
        </div>

        <div>
          <label
            htmlFor="new-asset-project"
            className="block text-xs text-[#8E8A84] mb-1"
          >
            所属项目
          </label>
          <input
            id="new-asset-project"
            type="text"
            value={newProject}
            onChange={(e) => setNewProject(e.target.value)}
            placeholder="例如：冰脊观测站"
            className="w-full h-9 px-3 text-xs bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
          />
        </div>

        <div>
          <label
            htmlFor="new-asset-path"
            className="block text-xs text-[#8E8A84] mb-1"
          >
            工程文件路径
          </label>
          <input
            id="new-asset-path"
            type="text"
            value={newFilePath}
            onChange={(e) => setNewFilePath(e.target.value)}
            placeholder="/assets/prop/beacon.glb"
            className="w-full h-9 px-3 text-xs font-mono bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
          />
        </div>

        <div>
          <label
            htmlFor="new-asset-hex"
            className="block text-xs text-[#8E8A84] mb-1"
          >
            初始采样主色 HEX（可选）
          </label>
          <div className="flex gap-2">
            <input
              type="color"
              aria-label="选择资产主色"
              value={
                isValidHex(newDominantHex)
                  ? normalizeHex(newDominantHex)
                  : '#4A6B67'
              }
              onChange={(e) => setNewDominantHex(e.target.value.toUpperCase())}
              className="w-9 h-9 rounded-sm border border-[#26252B] bg-transparent cursor-pointer shrink-0"
            />
            <input
              id="new-asset-hex"
              type="text"
              value={newDominantHex}
              onChange={(e) => setNewDominantHex(e.target.value.toUpperCase())}
              placeholder="留空即待测"
              className="w-full h-9 px-2.5 text-xs font-mono bg-[#0D0D10] border border-[#26252B] text-[#F4F1EA] rounded-sm"
            />
          </div>
        </div>
      </div>

      <div className="flex items-center justify-between pt-2">
        {createError ? (
          <p className="text-xs text-[#E57373]">{createError}</p>
        ) : (
          <span className="text-xs text-[#7C7872]">
            创建后将自动固定 harnessRef 版本引用，并按 Fail-Closed 规则评估。
          </span>
        )}
        <button
          type="submit"
          className="px-4 py-2 text-xs font-medium text-[#0A0A0B] bg-[#F4F1EA] hover:bg-white rounded-md transition-colors"
        >
          登记并绑定规范
        </button>
      </div>
    </form>
  );
}

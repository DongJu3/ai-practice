import React from 'react';
import { X } from 'lucide-react';
import { SHORTCUT_LIST } from '../../utils/shortcuts';

interface ShortcutHelpProps {
  isOpen: boolean;
  onClose: () => void;
}

const ShortcutHelp: React.FC<ShortcutHelpProps> = ({ isOpen, onClose }) => {
  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50"
      role="dialog"
      aria-modal="true"
      aria-label="단축키 안내"
      onClick={onClose}
    >
      <div
        className="bg-white dark:bg-gray-800 rounded-lg shadow-xl max-w-md w-full mx-4"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between p-6 border-b border-gray-200 dark:border-gray-700">
          <h2 className="text-xl font-bold text-gray-900 dark:text-white">단축키 안내</h2>
          <button
            onClick={onClose}
            className="p-1 hover:bg-gray-200 dark:hover:bg-gray-700 rounded transition-colors"
            aria-label="닫기"
          >
            <X size={20} />
          </button>
        </div>
        <ul className="p-6 space-y-3">
          {SHORTCUT_LIST.map((item) => (
            <li key={item.keys} className="flex items-center gap-4">
              <kbd className="min-w-16 text-center px-2 py-1 rounded bg-gray-100 dark:bg-gray-700 text-sm font-mono text-gray-900 dark:text-white">
                {item.keys}
              </kbd>
              <span className="text-gray-700 dark:text-gray-300">{item.description}</span>
            </li>
          ))}
        </ul>
        <p className="px-6 pb-6 text-xs text-gray-500 dark:text-gray-400">
          글을 입력하는 중에는 단축키가 동작하지 않아요.
        </p>
      </div>
    </div>
  );
};

export default ShortcutHelp;

import React, { useState } from 'react';
import { Send } from 'lucide-react';
import { useTheme } from '../../theme';


interface CommandComposerProps {
  onSend?: (text: string) => void;
}

export const CommandComposer: React.FC<CommandComposerProps> = ({ onSend }) => {
  const { theme } = useTheme();
  const [input, setInput] = useState('');

  const handleSend = () => {
    const text = input.trim();
    if (!text) return;
    onSend?.(text);
    setInput('');
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="flex gap-2">
      <input
        type="text"
        value={input}
        onChange={(e) => setInput(e.target.value)}
        onKeyDown={handleKeyDown}
        placeholder="Enter a command or ask JARVIS…"
        className="flex-1 px-3 py-2 rounded border outline-none transition-all text-sm"
        style={{
          backgroundColor: theme.panel_alt,
          borderColor: theme.border,
          borderWidth: `${theme.border_width}px`,
          color: theme.text,
          fontFamily: theme.font_sans,
        }}
        onFocus={(e) => {
          e.target.style.borderColor = theme.border_b;
          e.target.style.boxShadow = `0 0 0 1px ${theme.pri_gho}`;
        }}
        onBlur={(e) => {
          e.target.style.borderColor = theme.border;
          e.target.style.boxShadow = 'none';
        }}
      />
      <button
        onClick={handleSend}
        disabled={!input.trim()}
        className="px-4 py-2 rounded border flex items-center gap-2 text-sm font-medium transition-all disabled:opacity-40"
        style={{
          backgroundColor: theme.pri_gho,
          borderColor: theme.pri,
          color: theme.pri,
          fontFamily: theme.font_mono,
          borderWidth: `${theme.border_width}px`,
        }}
        onMouseEnter={(e) => {
          if (!input.trim()) return;
          e.currentTarget.style.backgroundColor = theme.pri;
          e.currentTarget.style.color = theme.bg;
        }}
        onMouseLeave={(e) => {
          if (!input.trim()) return;
          e.currentTarget.style.backgroundColor = theme.pri_gho;
          e.currentTarget.style.color = theme.pri;
        }}
      >
        <span>TRANSMIT</span>
        <Send size={14} />
      </button>
    </div>
  );
};

import React from 'react';
import { useTheme } from '../../theme';

interface TopControlBarProps {
  themeName: string;
  onThemeChange: (name: string) => void;
  themes: Record<string, any>;
  layout: 'hud' | 'console' | 'minimal';
  onLayoutChange: (layout: 'hud' | 'console' | 'minimal') => void;
  assistantState: string;
}

export const TopControlBar: React.FC<TopControlBarProps> = ({
  themeName,
  onThemeChange,
  themes,
  layout,
  onLayoutChange,
  assistantState,
}) => {
  const { theme } = useTheme();

  return (
    <div
      className="flex items-center gap-3 px-3 py-2 border rounded"
      style={{
        backgroundColor: theme.panel,
        borderColor: theme.border,
        borderWidth: `${theme.border_width}px`,
        borderRadius: `${theme.border_radius}px`,
      }}
    >
      <div className="flex flex-col">
        <div
          className="text-sm font-bold tracking-wider uppercase"
          style={{
            color: theme.pri,
            fontFamily: theme.font_mono,
            letterSpacing: '0.1em',
          }}
        >
          JARVIS
        </div>
        <div
          className="text-[9px] uppercase tracking-widest"
          style={{
            color: theme.text_dim,
            fontFamily: theme.font_mono,
          }}
        >
          PERSONAL AI COMMAND INTERFACE
        </div>
      </div>

      <div className="h-8 w-px mx-2" style={{ backgroundColor: theme.border }} />

      <div className="flex items-center gap-2">
        <label
          className="text-[10px] uppercase tracking-wider"
          style={{ color: theme.text_dim, fontFamily: theme.font_mono }}
        >
          THEME:
        </label>
        <select
          value={themeName}
          onChange={(e) => onThemeChange(e.target.value)}
          className="px-2 py-1 text-[11px] rounded border outline-none"
          style={{
            backgroundColor: theme.panel_alt,
            borderColor: theme.border,
            color: theme.text,
            fontFamily: theme.font_sans,
          }}
        >
          {Object.keys(themes).map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
      </div>

      <div className="flex items-center gap-2">
        <label
          className="text-[10px] uppercase tracking-wider"
          style={{ color: theme.text_dim, fontFamily: theme.font_mono }}
        >
          LAYOUT:
        </label>
        <select
          value={layout}
          onChange={(e) => onLayoutChange(e.target.value as any)}
          className="px-2 py-1 text-[11px] rounded border outline-none"
          style={{
            backgroundColor: theme.panel_alt,
            borderColor: theme.border,
            color: theme.text,
            fontFamily: theme.font_sans,
          }}
        >
          <option value="hud">1. Classic Iron Man HUD</option>
          <option value="console">2. Dual-Column Tactical Console</option>
          <option value="minimal">3. Minimal Floating Glass Deck</option>
        </select>
      </div>

      <div className="flex-1" />

      <div
        className="px-2 py-1 rounded border text-[10px] uppercase tracking-widest font-bold"
        style={{
          backgroundColor: theme.pri_gho,
          borderColor: theme.pri,
          color: theme.pri,
          fontFamily: theme.font_mono,
        }}
      >
        STATUS: {assistantState}
      </div>
    </div>
  );
};

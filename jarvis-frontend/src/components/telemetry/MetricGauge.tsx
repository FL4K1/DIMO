import React from 'react';
import { useTheme } from '../../theme';

interface MetricGaugeProps {
  label: string;
  value: number;
  className?: string;
}

export const MetricGauge: React.FC<MetricGaugeProps> = ({ label, value, className = '' }) => {
  const { theme } = useTheme();
  const clamped = Math.max(0, Math.min(100, value));

  return (
    <div className={`flex items-center gap-2 py-1 ${className}`}>
      <span
        className="text-[10px] font-bold tracking-wider uppercase"
        style={{
          color: theme.text_med,
          fontFamily: theme.font_mono,
          minWidth: '38px',
        }}
      >
        {label}
      </span>
      <div
        className="flex-1 h-1.5 rounded-sm relative overflow-hidden"
        style={{ backgroundColor: theme.panel_alt }}
      >
        <div
          className="h-full transition-all duration-500 ease-out"
          style={{
            width: `${clamped}%`,
            background: `linear-gradient(90deg, ${theme.pri} 0%, ${theme.pri_dim} 100%)`,
            boxShadow: clamped > 0 ? `0 0 8px ${theme.pri_glow}` : 'none',
          }}
        />
      </div>
      <span
        className="text-[10px] text-right"
        style={{
          color: theme.text_dim,
          fontFamily: theme.font_mono,
          minWidth: '38px',
        }}
      >
        {Math.round(clamped)}%
      </span>
    </div>
  );
};

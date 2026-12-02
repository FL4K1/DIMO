import React from 'react';
import { useTheme } from '../../theme';
import { MetricGauge } from '../telemetry/MetricGauge';
import { useJarvis } from '../../context/JarvisContext';

export const CoreTelemetryPanel: React.FC = () => {
  const { theme } = useTheme();
  const { telemetry } = useJarvis();

  return (
    <div
      className="flex flex-col h-full p-2 gap-2 border rounded"
      style={{
        backgroundColor: theme.panel,
        borderColor: theme.border,
        borderWidth: `${theme.border_width}px`,
        borderRadius: `${theme.border_radius}px`,
      }}
    >
      <div
        className="text-[10px] font-bold tracking-widest uppercase"
        style={{
          color: theme.text_med,
          fontFamily: theme.font_mono,
        }}
      >
        CORE TELEMETRY
      </div>
      <div className="flex flex-col gap-1.5">
        <MetricGauge label="CPU" value={telemetry.cpu} />
        <MetricGauge label="GPU" value={telemetry.gpu} />
      </div>
      <div className="flex-1" />
    </div>
  );
};

export const SystemLoadPanel: React.FC = () => {
  const { theme } = useTheme();
  const { telemetry } = useJarvis();

  return (
    <div
      className="flex flex-col h-full p-2 gap-2 border rounded"
      style={{
        backgroundColor: theme.panel,
        borderColor: theme.border,
        borderWidth: `${theme.border_width}px`,
        borderRadius: `${theme.border_radius}px`,
      }}
    >
      <div
        className="text-[10px] font-bold tracking-widest uppercase"
        style={{
          color: theme.text_med,
          fontFamily: theme.font_mono,
        }}
      >
        SYSTEM LOAD
      </div>
      <div className="flex flex-col gap-1.5">
        <MetricGauge label="MEM" value={telemetry.mem} />
        <MetricGauge label="NET" value={telemetry.net} />
      </div>
      <div className="flex-1" />
    </div>
  );
};

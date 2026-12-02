import React from 'react';
import { useJarvis } from '../../context/JarvisContext';
import { CoreTelemetryPanel, SystemLoadPanel } from '../telemetry/TelemetryPanels';
import { HudVisualizer } from '../visualizer/HudVisualizer';
import { ConversationFeed } from '../chat/ConversationFeed';
import { CommandComposer } from '../chat/CommandComposer';
import { DemoControls } from '../controls/DemoControls';
import { useTheme } from '../../theme';

export const TacticalConsoleLayout: React.FC = () => {
  const { theme } = useTheme();
  const { assistantState, messages, addMessage, setAssistantState, setIsProcessing } = useJarvis();

  const handleSend = (text: string) => {
    addMessage({ type: 'user', content: text, speaker: 'You' });
    setIsProcessing(true);
    setAssistantState('THINKING');
    setTimeout(() => {
      setIsProcessing(false);
      addMessage({
        type: 'assistant',
        content: `Tactical processing complete: ${text}`,
        speaker: 'JARVIS',
      });
      setAssistantState('IDLE');
    }, 800);
  };

  return (
    <div className="flex gap-3 h-full">
      <div className="w-[340px] flex flex-col gap-3">
        <div
          className="flex flex-col p-3 gap-3 border rounded"
          style={{
            backgroundColor: theme.panel,
            borderColor: theme.border,
            borderWidth: `${theme.border_width}px`,
          }}
        >
          <div
            className="text-xs font-bold tracking-widest uppercase"
            style={{ color: theme.text_med, fontFamily: theme.font_mono }}
          >
            JARVIS TACTICAL HUD
          </div>
          <div className="h-[220px]">
            <HudVisualizer state={assistantState} />
          </div>
        </div>
        <CoreTelemetryPanel />
        <SystemLoadPanel />
        <div
          className="p-2 border rounded text-[10px] uppercase tracking-wider"
          style={{
            backgroundColor: theme.pri_gho,
            borderColor: theme.pri,
            color: theme.pri,
            fontFamily: theme.font_mono,
          }}
        >
          ACTIVE ENGINE: LOCAL (SIMULATED)
        </div>
      </div>
      <div className="flex-1 flex flex-col gap-2 min-h-0">
        <div className="flex-1 min-h-0">
          <ConversationFeed messages={messages} />
        </div>
        <CommandComposer onSend={handleSend} />
        <DemoControls />
      </div>
    </div>
  );
};

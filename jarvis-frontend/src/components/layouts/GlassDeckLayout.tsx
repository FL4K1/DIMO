import React from 'react';
import { useJarvis } from '../../context/JarvisContext';
import { HudVisualizer } from '../visualizer/HudVisualizer';
import { ConversationFeed } from '../chat/ConversationFeed';
import { CommandComposer } from '../chat/CommandComposer';
import { DemoControls } from '../controls/DemoControls';
import { useTheme } from '../../theme';

export const GlassDeckLayout: React.FC = () => {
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
        content: `Minimal response: ${text}`,
        speaker: 'JARVIS',
      });
      setAssistantState('IDLE');
    }, 800);
  };

  return (
    <div className="flex items-center justify-center h-full">
      <div
        className="w-[85%] h-[85%] flex flex-col gap-3 p-4 border rounded backdrop-blur-sm"
        style={{
          backgroundColor: theme.bg_translucent,
          borderColor: theme.border,
          borderWidth: `${theme.border_width}px`,
          boxShadow: `0 0 60px ${theme.pri_gho}`,
        }}
      >
        <div className="flex items-center gap-3">
          <div className="flex flex-col">
            <div
              className="text-lg font-bold tracking-wider uppercase"
              style={{ color: theme.pri, fontFamily: theme.font_mono }}
            >
              JARVIS
            </div>
            <div
              className="text-[9px] uppercase tracking-widest"
              style={{ color: theme.text_dim, fontFamily: theme.font_mono }}
            >
              PERSONAL AI COMMAND INTERFACE
            </div>
          </div>
          <div className="flex-1" />
          <div
            className="px-2 py-1 border rounded text-[10px] uppercase tracking-widest"
            style={{
              borderColor: theme.pri,
              color: theme.pri,
              fontFamily: theme.font_mono,
            }}
          >
            {assistantState}
          </div>
        </div>

        <div className="flex gap-3 h-[120px]">
          <div className="flex-1 flex items-center justify-center">
            <HudVisualizer state={assistantState} />
          </div>
        </div>

        <div className="flex-1 flex flex-col gap-2 min-h-0">
          <div className="flex-1 min-h-0">
            <ConversationFeed messages={messages} />
          </div>
          <CommandComposer onSend={handleSend} />
        </div>

        <DemoControls />
      </div>
    </div>
  );
};

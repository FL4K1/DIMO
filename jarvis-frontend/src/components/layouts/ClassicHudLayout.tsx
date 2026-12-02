import React from 'react';
import { useJarvis } from '../../context/JarvisContext';
import { HudVisualizer } from '../visualizer/HudVisualizer';
import { ConversationFeed } from '../chat/ConversationFeed';
import { CommandComposer } from '../chat/CommandComposer';
import { DemoControls } from '../controls/DemoControls';

export const ClassicHudLayout: React.FC = () => {
  const { assistantState, messages, addMessage, setAssistantState, setIsProcessing } = useJarvis();

  const handleSend = (text: string) => {
    addMessage({ type: 'user', content: text, speaker: 'You' });
    setIsProcessing(true);
    setAssistantState('THINKING');
    setTimeout(() => {
      setIsProcessing(false);
      addMessage({
        type: 'assistant',
        content: `Understood. Processing your request: "${text.slice(0, 60)}${text.length > 60 ? '...' : ''}". All systems operational.`,
        speaker: 'JARVIS',
      });
      setAssistantState('IDLE');
    }, 800);
  };

  return (
    <div className="flex flex-col gap-3 h-full">
      <div className="flex gap-3 h-[45%] min-h-[280px]">
        <div className="w-[20%] min-w-[180px]">
        </div>
        <div className="flex-1">
          <div
            className="h-full border rounded flex items-center justify-center"
            style={{
              backgroundColor: 'rgba(0, 11, 20, 0.4)',
              borderColor: 'rgba(0, 212, 255, 40)',
              borderWidth: '1px',
            }}
          >
            <HudVisualizer state={assistantState} className="w-full h-full" />
          </div>
        </div>
        <div className="w-[20%] min-w-[180px]">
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
  );
};

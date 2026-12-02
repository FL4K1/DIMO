import React, { useEffect } from 'react';
import { TopControlBar } from './components/controls/TopControlBar';
import { ClassicHudLayout } from './components/layouts/ClassicHudLayout';
import { TacticalConsoleLayout } from './components/layouts/TacticalConsoleLayout';
import { GlassDeckLayout } from './components/layouts/GlassDeckLayout';
import { SecurityConfirmationModal } from './components/modals/SecurityConfirmationModal';
import { useTheme } from './theme';
import { useJarvis } from './context/JarvisContext';
import { JarvisProvider } from './context/JarvisContext';

const AppContent: React.FC = () => {
  const { themeName, setTheme, themes } = useTheme();
  const { layout, setLayout, assistantState, messages, addMessage } = useJarvis();

  useEffect(() => {
    if (messages.length === 0) {
      addMessage({ type: 'sys', content: 'DIMO v3 Neural Interface initialized.' });
      setTimeout(() => {
        addMessage({ type: 'user', content: 'Jarvis, run diagnostics on current system state.', speaker: 'You' });
      }, 100);
      setTimeout(() => {
        addMessage({ type: 'tool', content: 'system_monitor: query telemetry -> status OK' });
      }, 200);
      setTimeout(() => {
        addMessage({
          type: 'assistant',
          content: 'All core services online. Local LLM coordinator ready. How may I assist you today, sir?',
          speaker: 'JARVIS',
        });
      }, 400);
    }
  }, []);

  return (
    <div
      className="h-screen w-screen flex flex-col p-3 gap-3 overflow-hidden"
      style={{
        backgroundColor: 'var(--bg)',
        color: 'var(--text)',
        fontFamily: 'var(--font-sans)',
      }}
    >
      <TopControlBar
        themeName={themeName}
        onThemeChange={setTheme}
        themes={themes}
        layout={layout}
        onLayoutChange={setLayout}
        assistantState={assistantState}
      />
      <div className="flex-1 min-h-0">
        {layout === 'hud' && <ClassicHudLayout />}
        {layout === 'console' && <TacticalConsoleLayout />}
        {layout === 'minimal' && <GlassDeckLayout />}
      </div>
      <SecurityConfirmationModal />
    </div>
  );
};

const App: React.FC = () => {
  return (
    <JarvisProvider>
      <AppContent />
    </JarvisProvider>
  );
};

export default App;

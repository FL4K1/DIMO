import React from 'react';
import { Plus, Zap, Wrench, RefreshCw, Shield, Trash2 } from 'lucide-react';
import { useTheme } from '../../theme';
import { useJarvis } from '../../context/JarvisContext';

export const DemoControls: React.FC = () => {
  const { theme } = useTheme();
  const { addMessage, cycleState, clearMessages, setModalOpen } = useJarvis();

  const addUserQuery = () => {
    const queries = [
      'Check system performance and list running background tasks.',
      'Open browser and find the latest releases on GitHub.',
      'Switch LLM mode to local Qwen 2.5 7B model.',
      'What is the current CPU temperature and memory consumption?',
    ];
    addMessage({
      type: 'user',
      content: queries[Math.floor(Math.random() * queries.length)],
      speaker: 'You',
    });
  };

  const addJarvisReply = () => {
    const replies = [
      'All systems nominal. CPU utilization is at 18%, GPU operating at 42°C.',
      'Executing action: retrieved 8 open browser tabs. Ready for instructions.',
      'Switched to local Ollama inference. Network offline fallback active.',
      'Telemetry reports zero security anomalies in current runtime session.',
    ];
    addMessage({
      type: 'assistant',
      content: replies[Math.floor(Math.random() * replies.length)],
      speaker: 'JARVIS',
    });
  };

  const addToolAction = () => {
    const actions = [
      'browser_control: tabs_listed -> 5 tabs active',
      'computer_settings: resolution set to 2560x1440@144Hz',
      'file_processor: analyzed 14 code artifacts in workspace',
      'system_monitor: snapshot saved to memory log',
    ];
    addMessage({
      type: 'tool',
      content: actions[Math.floor(Math.random() * actions.length)],
    });
  };

  const showOverlay = () => {
    setModalOpen(true);
  };

  return (
    <div
      className="flex flex-wrap items-center gap-2 px-3 py-2 border rounded"
      style={{
        backgroundColor: theme.panel,
        borderColor: theme.border,
        borderWidth: `${theme.border_width}px`,
        borderRadius: `${theme.border_radius}px`,
      }}
    >
      <div
        className="text-[9px] uppercase tracking-widest mr-2"
        style={{ color: theme.text_dim, fontFamily: theme.font_mono }}
      >
        DEMO CONTROLS
      </div>
      <button
        onClick={addUserQuery}
        className="flex items-center gap-1.5 px-2 py-1 text-[10px] rounded border transition-all"
        style={{
          backgroundColor: 'transparent',
          borderColor: theme.border,
          color: theme.text_med,
          fontFamily: theme.font_mono,
        }}
        onMouseEnter={(e) => {
          e.currentTarget.style.borderColor = theme.pri;
          e.currentTarget.style.color = theme.pri;
        }}
        onMouseLeave={(e) => {
          e.currentTarget.style.borderColor = theme.border;
          e.currentTarget.style.color = theme.text_med;
        }}
      >
        <Plus size={10} /> + User Query
      </button>
      <button
        onClick={addJarvisReply}
        className="flex items-center gap-1.5 px-2 py-1 text-[10px] rounded border transition-all"
        style={{
          backgroundColor: 'transparent',
          borderColor: theme.border,
          color: theme.text_med,
          fontFamily: theme.font_mono,
        }}
        onMouseEnter={(e) => {
          e.currentTarget.style.borderColor = theme.pri;
          e.currentTarget.style.color = theme.pri;
        }}
        onMouseLeave={(e) => {
          e.currentTarget.style.borderColor = theme.border;
          e.currentTarget.style.color = theme.text_med;
        }}
      >
        <Zap size={10} /> + Jarvis Reply
      </button>
      <button
        onClick={addToolAction}
        className="flex items-center gap-1.5 px-2 py-1 text-[10px] rounded border transition-all"
        style={{
          backgroundColor: 'transparent',
          borderColor: theme.border,
          color: theme.text_med,
          fontFamily: theme.font_mono,
        }}
        onMouseEnter={(e) => {
          e.currentTarget.style.borderColor = theme.pri;
          e.currentTarget.style.color = theme.pri;
        }}
        onMouseLeave={(e) => {
          e.currentTarget.style.borderColor = theme.border;
          e.currentTarget.style.color = theme.text_med;
        }}
      >
        <Wrench size={10} /> + Tool Action
      </button>
      <button
        onClick={cycleState}
        className="flex items-center gap-1.5 px-2 py-1 text-[10px] rounded border transition-all"
        style={{
          backgroundColor: 'transparent',
          borderColor: theme.border,
          color: theme.text_med,
          fontFamily: theme.font_mono,
        }}
        onMouseEnter={(e) => {
          e.currentTarget.style.borderColor = theme.pri;
          e.currentTarget.style.color = theme.pri;
        }}
        onMouseLeave={(e) => {
          e.currentTarget.style.borderColor = theme.border;
          e.currentTarget.style.color = theme.text_med;
        }}
      >
        <RefreshCw size={10} /> Cycle State
      </button>
      <button
        onClick={showOverlay}
        className="flex items-center gap-1.5 px-2 py-1 text-[10px] rounded border transition-all"
        style={{
          backgroundColor: 'transparent',
          borderColor: theme.border,
          color: theme.text_med,
          fontFamily: theme.font_mono,
        }}
        onMouseEnter={(e) => {
          e.currentTarget.style.borderColor = theme.acc;
          e.currentTarget.style.color = theme.acc;
        }}
        onMouseLeave={(e) => {
          e.currentTarget.style.borderColor = theme.border;
          e.currentTarget.style.color = theme.text_med;
        }}
      >
        <Shield size={10} /> Show Overlay Modal
      </button>
      <button
        onClick={clearMessages}
        className="flex items-center gap-1.5 px-2 py-1 text-[10px] rounded border transition-all"
        style={{
          backgroundColor: 'transparent',
          borderColor: theme.border,
          color: theme.text_med,
          fontFamily: theme.font_mono,
        }}
        onMouseEnter={(e) => {
          e.currentTarget.style.borderColor = theme.err;
          e.currentTarget.style.color = theme.err;
        }}
        onMouseLeave={(e) => {
          e.currentTarget.style.borderColor = theme.border;
          e.currentTarget.style.color = theme.text_med;
        }}
      >
        <Trash2 size={10} /> Clear Feed
      </button>
    </div>
  );
};

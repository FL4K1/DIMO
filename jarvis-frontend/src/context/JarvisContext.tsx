import { createContext, useContext, useState, useCallback, useMemo, ReactNode } from 'react';
import { AssistantState, LayoutType, Message } from '../types/app';

export interface Telemetry {
  cpu: number;
  gpu: number;
  mem: number;
  net: number;
}

interface JarvisContextValue {
  layout: LayoutType;
  setLayout: (layout: LayoutType) => void;
  assistantState: AssistantState;
  setAssistantState: (state: AssistantState) => void;
  messages: Message[];
  addMessage: (message: Omit<Message, 'id' | 'timestamp'>) => void;
  clearMessages: () => void;
  telemetry: Telemetry;
  setTelemetry: (telemetry: Partial<Telemetry>) => void;
  isProcessing: boolean;
  setIsProcessing: (processing: boolean) => void;
  modalOpen: boolean;
  setModalOpen: (open: boolean) => void;
  cycleState: () => void;
}

const JarvisContext = createContext<JarvisContextValue | undefined>(undefined);

export const JarvisProvider = ({ children }: { children: ReactNode }) => {
  const [layout, setLayout] = useState<LayoutType>('hud');
  const [assistantState, setAssistantState] = useState<AssistantState>('IDLE');
  const [isProcessing, setIsProcessing] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [messages, setMessages] = useState<Message[]>([]);
  const [telemetry, setTelemetry] = useState<Telemetry>({
    cpu: 18,
    gpu: 24,
    mem: 52,
    net: 12,
  });

  const addMessage = useCallback((message: Omit<Message, 'id' | 'timestamp'>) => {
    const newMessage: Message = {
      ...message,
      id: Date.now().toString() + Math.random().toString(36).slice(2),
      timestamp: new Date().toLocaleTimeString('en-GB', { hour12: false }),
    };
    setMessages((prev) => [...prev, newMessage]);
  }, []);

  const clearMessages = useCallback(() => {
    setMessages([]);
  }, []);

  const updateTelemetry = useCallback((partial: Partial<Telemetry>) => {
    setTelemetry((prev) => ({ ...prev, ...partial }));
  }, []);

  const cycleState = useCallback(() => {
    const states: AssistantState[] = ['IDLE', 'LISTENING', 'THINKING', 'SPEAKING'];
    setAssistantState((prev) => {
      const idx = states.indexOf(prev);
      return states[(idx + 1) % states.length];
    });
  }, []);

  const value = useMemo(
    () => ({
      layout,
      setLayout,
      assistantState,
      setAssistantState,
      messages,
      addMessage,
      clearMessages,
      telemetry,
      setTelemetry: updateTelemetry,
      isProcessing,
      setIsProcessing,
      modalOpen,
      setModalOpen,
      cycleState,
    }),
    [
      layout,
      setLayout,
      assistantState,
      setAssistantState,
      messages,
      addMessage,
      clearMessages,
      telemetry,
      updateTelemetry,
      isProcessing,
      setIsProcessing,
      modalOpen,
      setModalOpen,
      cycleState,
    ]
  );

  return <JarvisContext.Provider value={value}>{children}</JarvisContext.Provider>;
};

export const useJarvis = (): JarvisContextValue => {
  const context = useContext(JarvisContext);
  if (!context) {
    throw new Error('useJarvis must be used within a JarvisProvider');
  }
  return context;
};

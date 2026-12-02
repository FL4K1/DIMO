export type LayoutType = 'hud' | 'console' | 'minimal';

export type AssistantState = 'IDLE' | 'LISTENING' | 'THINKING' | 'SPEAKING';

export type MessageType = 'user' | 'assistant' | 'sys' | 'tool' | 'error';

export interface Message {
  id: string;
  type: MessageType;
  content: string;
  speaker?: string;
  timestamp: string;
}

import React, { useEffect, useRef } from 'react';
import { useTheme } from '../../theme';
import { Message } from '../../types/app';

interface ConversationFeedProps {
  messages: Message[];
}

export const ConversationFeed: React.FC<ConversationFeedProps> = ({ messages }) => {
  const { theme } = useTheme();
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  return (
    <div
      ref={scrollRef}
      className="flex flex-col gap-2 overflow-y-auto p-3 h-full border rounded"
      style={{
        backgroundColor: theme.panel,
        borderColor: theme.border,
        borderWidth: `${theme.border_width}px`,
        borderRadius: `${theme.border_radius}px`,
        fontFamily: theme.font_mono,
      }}
    >
      {messages.map((msg) => (
        <div key={msg.id} className="flex flex-col gap-1">
          {msg.type === 'sys' ? (
            <div className="text-[10px]" style={{ color: theme.text_dim }}>
              <span style={{ color: theme.pri_dim, fontWeight: 'bold' }}>SYS ▸</span> {msg.content}
            </div>
          ) : msg.type === 'tool' ? (
            <div
              className="text-[10px] px-2 py-1 rounded-sm"
              style={{
                color: theme.ok,
                backgroundColor: theme.panel_alt,
              }}
            >
              <span style={{ fontWeight: 'bold' }}>✦ ACTION:</span> {msg.content}
            </div>
          ) : msg.type === 'error' ? (
            <div className="text-[10px]" style={{ color: theme.err }}>
              <span style={{ fontWeight: 'bold' }}>✕ ERROR:</span> {msg.content}
            </div>
          ) : msg.type === 'assistant' ? (
            <div className="mb-2">
              <span className="text-[9px] mr-1" style={{ color: theme.text_dim }}>
                [{msg.timestamp}]
              </span>
              <span style={{ color: theme.pri, fontWeight: 'bold' }}> JARVIS:</span>
              <div
                className="mt-1 px-2 py-1 rounded-sm border-l-2"
                style={{
                  color: theme.text,
                  backgroundColor: theme.panel_alt,
                  borderLeftColor: theme.pri,
                }}
              >
                {msg.content}
              </div>
            </div>
          ) : (
            <div className="mb-2">
              <span className="text-[9px] mr-1" style={{ color: theme.text_dim }}>
                [{msg.timestamp}]
              </span>
              <span style={{ color: theme.acc, fontWeight: 'bold' }}> YOU:</span>
              <div
                className="mt-1 px-2 py-1 rounded-sm border-l-2"
                style={{
                  color: theme.text,
                  backgroundColor: theme.pri_gho,
                  borderLeftColor: theme.acc,
                }}
              >
                {msg.content}
              </div>
            </div>
          )}
        </div>
      ))}
      {messages.length === 0 && (
        <div className="flex-1 flex items-center justify-center text-[11px]" style={{ color: theme.text_dim }}>
          No messages yet
        </div>
      )}
    </div>
  );
};

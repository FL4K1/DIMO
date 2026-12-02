import React, { useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useTheme } from '../../theme';
import { useJarvis } from '../../context/JarvisContext';

export const SecurityConfirmationModal: React.FC = () => {
  const { theme } = useTheme();
  const { modalOpen, setModalOpen, addMessage } = useJarvis();

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && modalOpen) {
        handleCancel();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [modalOpen]);

  const handleConfirm = () => {
    addMessage({
      type: 'sys',
      content: 'Confirmation gate resolved: true',
    });
    setModalOpen(false);
  };

  const handleCancel = () => {
    addMessage({
      type: 'sys',
      content: 'Confirmation gate resolved: false',
    });
    setModalOpen(false);
  };

  return (
    <AnimatePresence>
      {modalOpen && (
        <motion.div
          className="fixed inset-0 z-50 flex items-center justify-center"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.2 }}
        >
          <div
            className="absolute inset-0"
            style={{ backgroundColor: 'rgba(0, 4, 7, 0.75)' }}
            onClick={handleCancel}
          />
          <motion.div
            className="relative z-10 border rounded p-6 max-w-md w-full mx-4"
            style={{
              backgroundColor: theme.bg_translucent,
              borderColor: theme.pri,
              borderWidth: `${theme.border_width}px`,
              borderRadius: `${theme.border_radius + 2}px`,
            }}
            initial={{ scale: 0.95, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            exit={{ scale: 0.95, opacity: 0 }}
            transition={{ duration: 0.2 }}
          >
            <div
              className="text-[10px] uppercase tracking-widest mb-3 font-bold"
              style={{ color: theme.acc, fontFamily: theme.font_mono }}
            >
              SECURITY CONFIRMATION GATE
            </div>
            <h2
              className="text-lg font-bold mb-2"
              style={{ color: theme.text, fontFamily: theme.font_mono }}
            >
              Authorize System Reboot?
            </h2>
            <p
              className="text-sm mb-6 leading-relaxed"
              style={{ color: theme.text_med, fontFamily: theme.font_mono }}
            >
              This action will terminate active desktop processes and restart the machine.
            </p>
            <div className="flex gap-3">
              <button
                onClick={handleConfirm}
                className="flex-1 py-2 rounded border text-sm font-bold transition-all"
                style={{
                  backgroundColor: theme.pri_gho,
                  borderColor: theme.pri,
                  color: theme.pri,
                  fontFamily: theme.font_mono,
                }}
                onMouseEnter={(e) => {
                  e.currentTarget.style.backgroundColor = theme.pri;
                  e.currentTarget.style.color = theme.bg;
                }}
                onMouseLeave={(e) => {
                  e.currentTarget.style.backgroundColor = theme.pri_gho;
                  e.currentTarget.style.color = theme.pri;
                }}
              >
                ▸ CONFIRM ACTION
              </button>
              <button
                onClick={handleCancel}
                className="flex-1 py-2 rounded border text-sm transition-all"
                style={{
                  backgroundColor: 'transparent',
                  borderColor: theme.border,
                  color: theme.text_med,
                  fontFamily: theme.font_mono,
                }}
                onMouseEnter={(e) => {
                  e.currentTarget.style.borderColor = theme.border_b;
                  e.currentTarget.style.color = theme.text;
                }}
                onMouseLeave={(e) => {
                  e.currentTarget.style.borderColor = theme.border;
                  e.currentTarget.style.color = theme.text_med;
                }}
              >
                CANCEL
              </button>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
};

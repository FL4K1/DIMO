import React, { useEffect, useRef } from 'react';
import { motion } from 'framer-motion';
import { useTheme } from '../../theme';

interface HudVisualizerProps {
  state: 'IDLE' | 'LISTENING' | 'THINKING' | 'SPEAKING';
  audioLevel?: number;
  className?: string;
}

export const HudVisualizer: React.FC<HudVisualizerProps> = ({
  state,
  audioLevel = 0.15,
  className = '',
}) => {
  const { theme } = useTheme();
  const angleRef = useRef(0);
  const pulseRef = useRef(0);
  const pulseDirRef = useRef(1);
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    let animationId: number;
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const getSpeed = (s: string) => {
      if (s === 'THINKING') return 4.0;
      if (s === 'SPEAKING') return 2.5;
      if (s === 'LISTENING') return 1.8;
      return 1.0;
    };

    const render = () => {
      const rect = canvas.getBoundingClientRect();
      const dpr = window.devicePixelRatio || 1;
      canvas.width = rect.width * dpr;
      canvas.height = rect.height * dpr;
      ctx.scale(dpr, dpr);

      const w = rect.width;
      const h = rect.height;
      const cx = w / 2;
      const cy = h / 2;
      const radius = Math.max(10, Math.min(cx, cy) - 16);

      ctx.clearRect(0, 0, w, h);

      const pri = theme.pri;
      const border = theme.border;
      const borderB = theme.border_b;
      const text = theme.text;

      // Glow
      const grad = ctx.createRadialGradient(cx, cy, 0, cx, cy, radius * 0.8);
      const glowAlpha = 40 + 30 * pulseRef.current;
      grad.addColorStop(0, `rgba(0, 212, 255, ${glowAlpha / 255})`);
      grad.addColorStop(0.6, `rgba(0, 212, 255, 10 / 255)`);
      grad.addColorStop(1, `rgba(0, 212, 255, 0)`);
      ctx.fillStyle = grad;
      ctx.fillRect(0, 0, w, h);

      // Outer ring
      ctx.setLineDash([4, 6]);
      ctx.strokeStyle = border;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.arc(cx, cy, radius, 0, Math.PI * 2);
      ctx.stroke();
      ctx.setLineDash([]);

      // Rotating arcs
      ctx.save();
      ctx.translate(cx, cy);
      ctx.rotate((angleRef.current * Math.PI) / 180);

      ctx.strokeStyle = pri;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(0, 0, radius * 0.85, 0, (70 * Math.PI) / 180);
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(0, 0, radius * 0.85, Math.PI, Math.PI + (70 * Math.PI) / 180);
      ctx.stroke();

      ctx.rotate((-angleRef.current * 2.2 * Math.PI) / 180);
      ctx.strokeStyle = borderB;
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.arc(0, 0, radius * 0.65, (45 * Math.PI) / 180, (95 * Math.PI) / 180);
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(0, 0, radius * 0.65, (225 * Math.PI) / 180, (275 * Math.PI) / 180);
      ctx.stroke();
      ctx.restore();

      // Core
      const pulseR = radius * (0.35 + 0.15 * pulseRef.current + 0.25 * Math.min(1, audioLevel));
      ctx.strokeStyle = pri;
      ctx.lineWidth = 2;
      ctx.fillStyle = `rgba(0, 212, 255, ${30 + 50 * Math.min(1, audioLevel)})`;
      ctx.beginPath();
      ctx.arc(cx, cy, pulseR, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();

      // Label
      ctx.fillStyle = text;
      ctx.font = `bold 8px ${theme.font_mono}`;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(state, cx, cy);

      animationId = requestAnimationFrame(render);
    };

    const tick = () => {
      const speed = getSpeed(state);
      angleRef.current = (angleRef.current + speed) % 360;

      pulseRef.current += 0.03 * pulseDirRef.current;
      if (pulseRef.current > 1) {
        pulseRef.current = 1;
        pulseDirRef.current = -1;
      } else if (pulseRef.current < 0) {
        pulseRef.current = 0;
        pulseDirRef.current = 1;
      }
    };

    const interval = setInterval(tick, 33);
    animationId = requestAnimationFrame(render);

    return () => {
      clearInterval(interval);
      cancelAnimationFrame(animationId);
    };
  }, [state, audioLevel, theme]);

  return (
    <motion.div
      className={`w-full h-full flex items-center justify-center ${className}`}
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.4 }}
    >
      <canvas ref={canvasRef} className="w-full h-full" style={{ maxWidth: '100%', maxHeight: '100%' }} />
    </motion.div>
  );
};

import { ThemeTokens } from '../types/theme'; import { themes } from '../constants/themes';
import React from 'react';

export interface ThemeProviderProps {
  children: React.ReactNode;
  defaultTheme?: string;
}

interface ThemeContextValue {
  theme: ThemeTokens;
  themeName: string;
  setTheme: (name: string) => void;
  themes: Record<string, ThemeTokens>;
}

const ThemeContext = React.createContext<ThemeContextValue | undefined>(undefined);

export const ThemeProvider: React.FC<ThemeProviderProps> = ({
  children,
  defaultTheme = 'Jarvis Cyan (Classic)',
}) => {
  const [themeName, setThemeName] = React.useState<string>(defaultTheme);
  const theme = themes[themeName];

  React.useEffect(() => {
    const root = document.documentElement;
    const tokens: Record<string, string | number> = {
      '--pri': theme.pri,
      '--pri-dim': theme.pri_dim,
      '--pri-gho': theme.pri_gho,
      '--pri-glow': theme.pri_glow,
      '--bg': theme.bg,
      '--bg-translucent': theme.bg_translucent,
      '--panel': theme.panel,
      '--panel-alt': theme.panel_alt,
      '--border': theme.border,
      '--border-b': theme.border_b,
      '--border-radius': `${theme.border_radius}px`,
      '--border-width': `${theme.border_width}px`,
      '--text': theme.text,
      '--text-med': theme.text_med,
      '--text-dim': theme.text_dim,
      '--acc': theme.acc,
      '--err': theme.err,
      '--ok': theme.ok,
      '--font-sans': theme.font_sans,
      '--font-mono': theme.font_mono,
    };
    Object.entries(tokens).forEach(([key, value]) => {
      root.style.setProperty(key, String(value));
    });
  }, [theme]);

  const setTheme = React.useCallback((name: string) => {
    if (themes[name]) {
      setThemeName(name);
    }
  }, []);

  const value = React.useMemo(
    () => ({ theme, themeName, setTheme, themes }),
    [theme, themeName, setTheme]
  );

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
};

export const useTheme = (): ThemeContextValue => {
  const context = React.useContext(ThemeContext);
  if (!context) {
    throw new Error('useTheme must be used within a ThemeProvider');
  }
  return context;
};

/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        neon: {
          green: '#00E65A',
          greenBright: '#1AFF75',
          purple: '#B026FF',
          purpleBright: '#D580FF',
        },
        obsidian: {
          950: '#07070D',
          900: '#0D0D16',
          800: '#141422',
          700: '#1E1E32',
        },
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', 'Inter', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'monospace'],
      },
    },
  },
  plugins: [],
}

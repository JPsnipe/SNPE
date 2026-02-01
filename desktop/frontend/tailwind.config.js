/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // Engineering dark theme
        'eng-bg': '#0a0a0a',
        'eng-surface': '#141414',
        'eng-border': '#2a2a2a',
        'eng-accent': '#3b82f6',
      },
      fontFamily: {
        mono: ['JetBrains Mono', 'Consolas', 'Monaco', 'monospace'],
      },
    },
  },
  plugins: [],
};

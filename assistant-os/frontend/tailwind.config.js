/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx,ts,tsx}'],
  theme: {
    extend: {
      colors: {
        // Futuristic cyan accent
        cyan: {
          400: '#22e5ff',
          500: '#00d4ff',
          600: '#00b8e0',
        },
        // Dark background layers
        surface: {
          950: '#020408',
          900: '#030810',
          800: '#060c16',
          700: '#0a1220',
          600: '#0f1a2e',
          500: '#162238',
          400: '#1e2f48',
          300: '#2a3f5e',
        },
        // Accent (cyan alias for compatibility)
        accent: '#00d4ff',
        'accent-hover': '#22e5ff',
        // Status colors
        success: '#00ff88',
        warning: '#ffaa00',
        danger: '#ff4466',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'monospace'],
        display: ['Orbitron', 'sans-serif'],
      },
      animation: {
        'fade-in': 'fadeIn 0.3s ease-out',
        'slide-in': 'slideIn 0.25s ease-out',
        'pulse-slow': 'pulse 3s ease-in-out infinite',
        'spin-slow': 'spin 3s linear infinite',
      },
      boxShadow: {
        'cyan': '0 0 20px rgba(0, 212, 255, 0.4)',
        'cyan-sm': '0 0 10px rgba(0, 212, 255, 0.25)',
        'cyan-lg': '0 0 40px rgba(0, 212, 255, 0.3)',
        'panel': '0 0 60px rgba(0, 0, 0, 0.8)',
      },
    },
  },
  plugins: [],
}

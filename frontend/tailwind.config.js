/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        'stripe-primary': '#2563eb',
        'stripe-secondary': '#06b6d4',
        'stripe-dark': '#0b1220',
        'stripe-gray': '#667085',
        'stripe-light-gray': '#f2f4f7',
        'stripe-success': '#16a34a',
        'stripe-error': '#dc2626',
      },
      fontFamily: {
        'stripe': ['"Space Grotesk"', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'Roboto', 'Helvetica Neue', 'Arial', 'sans-serif'],
      },
    },
  },
  plugins: [],
}

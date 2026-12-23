/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
      },
      colors: {
        navy: {
          DEFAULT: "#1E2A5A",
          dark: "#162045",
          light: "#2B3B78",
        },
        brand: {
          purple: "#6C5CE7",
          blue: "#3B82F6",
          bg: "#F7F8FA",
        },
      },
      boxShadow: {
        card: "0 1px 3px rgba(30, 42, 90, 0.06), 0 1px 2px rgba(30, 42, 90, 0.04)",
        "card-hover": "0 8px 24px rgba(30, 42, 90, 0.08)",
      },
    },
  },
  plugins: [],
};

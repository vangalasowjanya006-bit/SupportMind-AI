/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
      },
      colors: {
        canvas: "#0b0f12",
        surface: {
          DEFAULT: "#12181d",
          2: "#182026",
          3: "#1f2a32",
        },
        accent: {
          DEFAULT: "#14b8a6",
          hover: "#2dd4bf",
          muted: "rgba(20, 184, 166, 0.14)",
        },
        gold: {
          DEFAULT: "#d4af6a",
          muted: "rgba(212, 175, 106, 0.14)",
        },
      },
    },
  },
  plugins: [],
};

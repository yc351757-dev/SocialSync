import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        background: "#09090b",
        surface: "#111114",
        "surface-elevated": "#18181c",
        sidebar: "#000000",
        border: "#27272a",
        accent: {
          DEFAULT: "#7c3aed",
          hover: "#6d28d9",
          muted: "rgba(124, 58, 237, 0.15)",
        },
        crimson: {
          DEFAULT: "#e11d48",
          muted: "rgba(225, 29, 72, 0.15)",
        },
      },
      fontFamily: {
        sans: ["var(--font-inter)", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "monospace"],
      },
    },
  },
  plugins: [],
};

export default config;


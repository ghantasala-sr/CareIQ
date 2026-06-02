/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#17202A",
        mist: "#F4F7F9",
        line: "#D7E0E7",
        ocean: "#246BFE",
        teal: "#078C83"
      }
    }
  },
  plugins: []
};

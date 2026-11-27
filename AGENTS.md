# SchedWeave

React + Vite + Tailwind CSS frontend project located in `schedweave-frontend/`.

## Development Server

Run `npm run dev` from the repository root (forwarded via root `package.json`) or inside `schedweave-frontend/` to start the Vite development server.

## Project Structure

This is the canonical project structure. Start with task-relevant files below. Only follow imports or inspect other files when required, when a documented path is missing, or when the repository contradicts this guide.

- `schedweave-frontend/src/main.tsx` - React entrypoint; imports `schedweave-frontend/src/index.css` and mounts `schedweave-frontend/src/App.tsx` into the `#root` element
- `schedweave-frontend/src/App.tsx` - Primary application component and the usual starting point for UI work
- `schedweave-frontend/src/index.css` - Global CSS entrypoint and Tailwind CSS v4 import
- `schedweave-frontend/index.html` - Vite HTML shell containing the `#root` element and loading `src/main.tsx`
- `schedweave-frontend/package.json` - Project dependencies and the Vite build, development, preview, and formatting scripts
- `schedweave-frontend/vite.config.ts` - Vite configuration with React and Tailwind CSS v4 plus the `@` alias for `src`
- `schedweave-frontend/.mise.toml` - Toolchain version for Node.js

## Dependencies

- Runtime: React 19 and React DOM 19
- Styling: Tailwind CSS v4 with the `@tailwindcss/vite` plugin
- Build tooling: Vite 8, TypeScript 5.7, and `@vitejs/plugin-react`
- Formatting: oxfmt

## Styling

This project uses **Tailwind CSS v4** through the `@tailwindcss/vite` plugin configured in `schedweave-frontend/vite.config.ts`. `schedweave-frontend/src/index.css` imports Tailwind with `@import 'tailwindcss';`. Use Tailwind utility classes directly in JSX and put global CSS or Tailwind v4 theme customization in `schedweave-frontend/src/index.css`. This scaffold does not need a Tailwind config file or PostCSS config.

`schedweave-frontend/src/main.tsx` imports `schedweave-frontend/src/index.css`, so global font wiring belongs in `schedweave-frontend/src/index.css`. Keep CSS `@import` statements first, then add any `@font-face` rules and font-family defaults there.

Tailwind emits utility classes in `@layer utilities`, and CSS outside any cascade layer overrides every layer regardless of specificity. Put global element styles, such as resets and defaults for `body`, headings, `button`, or `input`, inside `@layer base { ... }` so utility classes on those elements still apply. Tailwind's Preflight already applies `box-sizing: border-box`, removes default margins, and sets `font: inherit` on form controls, so do not repeat those rules.

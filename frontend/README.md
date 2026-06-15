# SmartPick AI — Frontend

React + TypeScript + Vite frontend for the AI-Powered Smartphone Decision Support System.

## Scripts

| Command | Description |
|---------|-------------|
| `npm run dev` | Start Vite dev server with HMR |
| `npm run build` | TypeScript check and production build |
| `npm run lint` | Lint source files |
| `npm run test` | Run Vitest module tests |
| `npm run test:e2e` | Run Playwright E2E journeys |

## Pages

- **Landing** (`/`) — Animated hero with feature cards
- **Smartphones** (`/phones`) — Catalog grid with scores and specs
- **Smartphone Detail** (`/phones/:id`) — Full specs, provenance, linked analyses
- **Identify** (`/identify`) — Upload or camera-based phone detection via ONNX
- **Preferences** (`/preferences`) — Simple sliders or pairwise AHP
- **Results** (`/analyses/:id/results`) — Score ring, sensitivity, TOPSIS evidence
- **Rankings** (`/analyses/:id/rankings`) — Full ranked table
- **Compare** (`/analyses/:id/compare`) — Raw spec comparison with bar charts
- **Explain** (`/analyses/:id/explain`) — AI-generated ranking explanation
- **Chat** (`/chat`) — Ranking-aware or general chatbot
- **Model Performance** (`/model-performance`) — ONNX model metrics and latency

## Tech Stack

React, TypeScript, Vite, Recharts, Framer Motion, Axios, Vitest, Playwright.

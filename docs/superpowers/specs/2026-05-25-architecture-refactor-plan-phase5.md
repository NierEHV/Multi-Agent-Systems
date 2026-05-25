# Plan: Architecture Refactor — Phase 5 (Frontend Modernization)

**Design doc**: `docs/superpowers/specs/2026-05-25-architecture-refactor-design.md`
**Status**: COMPLETED (2026-05-25)

## Goal

Introduce Vue Router + Pinia, eliminate prop drilling from App.vue.

## Result Summary

| Metric | Before | After |
|--------|--------|-------|
| `App.vue` lines | 791 | ~180 |
| State management | All state in App.vue | 7 Pinia stores |
| Navigation | `currentPage` ref + v-if chain | `<RouterView>` with hash history |
| Props passed to children | ~50 | 0 (pages use `useStore()`) |
| Emit chains | Pages → App → handlers | Pages call store actions directly |
| New dependencies | — | vue-router@4, pinia@2 |
| Build output | 273 KB JS | 273 KB JS (unchanged) |

## Architecture

```
frontend/src/
├── router/index.js          # 7 routes with createWebHashHistory
├── stores/
│   ├── ui.js                # sidebarCollapsed, errorMessage, theme
│   ├── agents.js             # agents CRUD + quickChat
│   ├── skills.js             # skills CRUD
│   ├── mcpServers.js         # MCP servers CRUD
│   ├── workflows.js          # workflows CRUD + graph loading + localStorage
│   ├── chat.js               # messages, run/stream, trace replay, localStorage
│   └── settings.js           # appSettings + save
├── App.vue                   # Sidebar + <RouterView> + i18n provide
├── main.js                   # createPinia() + use(router)
└── pages/                    # Same 7 pages, useStore() replaces props
```

## Routes

| Path | Name | Component |
|------|------|-----------|
| `/` | overview | OverviewPage |
| `/skills` | skills | SkillsPage |
| `/mcp-services` | mcpServices | McpServicesPage |
| `/agents` | agents | AgentsPage |
| `/workflows` | workflows | WorkflowsPage |
| `/playground` | playground | PlaygroundPage |
| `/settings` | settings | SettingsPage |

## File Structure

| Action | File |
|--------|------|
| NEW | `frontend/src/router/index.js` |
| NEW | `frontend/src/stores/ui.js` |
| NEW | `frontend/src/stores/agents.js` |
| NEW | `frontend/src/stores/skills.js` |
| NEW | `frontend/src/stores/mcpServers.js` |
| NEW | `frontend/src/stores/workflows.js` |
| NEW | `frontend/src/stores/chat.js` |
| NEW | `frontend/src/stores/settings.js` |
| MODIFY | `frontend/package.json` (+ vue-router, pinia) |
| MODIFY | `frontend/src/main.js` (register router + pinia) |
| MODIFY | `frontend/src/App.vue` (791 → ~180 lines) |
| MODIFY | `frontend/src/pages/OverviewPage.vue` |
| MODIFY | `frontend/src/pages/SkillsPage.vue` |
| MODIFY | `frontend/src/pages/McpServicesPage.vue` |
| MODIFY | `frontend/src/pages/AgentsPage.vue` |
| MODIFY | `frontend/src/pages/WorkflowsPage.vue` |
| MODIFY | `frontend/src/pages/PlaygroundPage.vue` |
| MODIFY | `frontend/src/pages/SettingsPage.vue` |

## Tasks

### Task 1: Install dependencies
```bash
npm install vue-router@4 pinia@2
```

### Task 2: Create router
- `frontend/src/router/index.js` — `createRouter` with `createWebHashHistory`
- 7 lazy-loaded routes (direct imports for simplicity)

### Task 3: Create Pinia stores (7 files)

Each store uses the Composition API style (`defineStore("name", () => { ... })`):

| Store | Key State | Key Actions |
|-------|-----------|-------------|
| `ui` | sidebarCollapsed, errorMessage, theme | toggleSidebar, toggleTheme, setError, clearError |
| `skills` | skills | load, create, remove |
| `mcpServers` | mcpServers | load, create, update, remove |
| `agents` | agents | load, create, update, remove, quickChat |
| `workflows` | workflows, templates, selectedWorkflowId, selectedGraph | loadAll, loadGraph, selectWorkflow, create, update, remove |
| `chat` | chatMessages, currentConversationId, lastRun, displayedTrace, loading | run, clear, stop, restoreConversation, replayTrace |
| `settings` | appSettings, savingSettings | load, save |

### Task 4: Rewrite App.vue
- Remove all state refs, handler functions, and conditional page rendering
- Keep: sidebar, theme toggle, locale switch, i18n provide
- Add: `<RouterView>` with `<Transition>`
- `onMounted` → load initial data via store actions

### Task 5: Update page components
- Each page replaces `defineProps`/`defineEmits` with `useXxxStore()` calls
- Event handlers call store actions directly
- Thin wrapper pages (AgentsPage, WorkflowsPage) retain component passthrough pattern

### Task 6: Verify build
```bash
npx vite build  # 1765 modules, 3.14s
```

## Branch

`master` — 1 commit.

## Design Decisions
- **Hash history** over HTML5 history: no server-side routing changes needed
- **Composition API stores** over Options API: consistent with Vue 3 `<script setup>` style
- **i18n stays in App.vue** via `provide()`: Pinia can't replace Vue's provide/inject for i18n composables used by 30+ components
- **localStorage logic in stores**: each store manages its own persistence (workflows, chat), keeping concerns co-located
- **Cross-store access**: stores import each other directly (e.g., agents store calls workflows store for quickChat) — standard Pinia pattern

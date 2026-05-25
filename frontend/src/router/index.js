import { createRouter, createWebHashHistory } from "vue-router";

import AgentsPage from "../pages/AgentsPage.vue";
import McpServicesPage from "../pages/McpServicesPage.vue";
import OverviewPage from "../pages/OverviewPage.vue";
import PatternsPage from "../pages/PatternsPage.vue";
import PlaygroundPage from "../pages/PlaygroundPage.vue";
import SettingsPage from "../pages/SettingsPage.vue";
import SkillsPage from "../pages/SkillsPage.vue";
import WorkflowsPage from "../pages/WorkflowsPage.vue";

const routes = [
  { path: "/", name: "overview", component: OverviewPage },
  { path: "/skills", name: "skills", component: SkillsPage },
  { path: "/mcp-services", name: "mcpServices", component: McpServicesPage },
  { path: "/agents", name: "agents", component: AgentsPage },
  { path: "/workflows", name: "workflows", component: WorkflowsPage },
  { path: "/patterns", name: "patterns", component: PatternsPage },
  { path: "/playground", name: "playground", component: PlaygroundPage },
  { path: "/settings", name: "settings", component: SettingsPage },
];

export default createRouter({
  history: createWebHashHistory(),
  routes,
});

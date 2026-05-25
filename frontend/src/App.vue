<script setup>
import { computed, onMounted, provide } from "vue";
import { useRouter, useRoute } from "vue-router";
import {
  BrainCircuit,
  ChevronRight,
  GitBranch,
  LayoutDashboard,
  Play,
  Settings2,
  Users,
  Workflow,
} from "lucide-vue-next";

import AppSidebar from "./components/AppSidebar.vue";
import { I18N_KEY, createUiI18n } from "./i18n";
import { useUiStore } from "./stores/ui";
import { useAgentsStore } from "./stores/agents";
import { useSkillsStore } from "./stores/skills";
import { useMcpServersStore } from "./stores/mcpServers";
import { useWorkflowsStore } from "./stores/workflows";
import { useSettingsStore } from "./stores/settings";
import { useChatStore } from "./stores/chat";

const router = useRouter();
const route = useRoute();
const ui = useUiStore();

const i18n = createUiI18n();
provide(I18N_KEY, i18n);
const { t } = i18n;

const navItems = computed(() => [
  { id: "overview", label: t("nav.overview"), icon: LayoutDashboard, path: "/" },
  { id: "skills", label: t("nav.skills"), icon: BrainCircuit, path: "/skills" },
  { id: "mcpServices", label: t("nav.mcpServices"), icon: Settings2, path: "/mcp-services" },
  { id: "agents", label: t("nav.agents"), icon: Users, path: "/agents" },
  { id: "patterns", label: t("nav.patterns"), icon: GitBranch, path: "/patterns" },
  { id: "workflows", label: t("nav.workflows"), icon: Workflow, path: "/workflows" },
  { id: "playground", label: t("nav.playground"), icon: Play, path: "/playground" },
  { id: "settings", label: t("nav.settings"), icon: Settings2, path: "/settings" },
]);

const currentPageId = computed(() => {
  const name = String(route.name || "");
  if (name === "mcpServices") return "mcpServices";
  return name || "overview";
});

function navigateTo(path) {
  router.push(path);
}

onMounted(async () => {
  try {
    const agentsStore = useAgentsStore();
    const skillsStore = useSkillsStore();
    const mcpStore = useMcpServersStore();
    const workflowsStore = useWorkflowsStore();
    const settingsStore = useSettingsStore();
    const chatStore = useChatStore();

    await Promise.all([
      agentsStore.load(),
      skillsStore.load(),
      mcpStore.load(),
      workflowsStore.loadAll(),
      settingsStore.load(),
    ]);

    await workflowsStore.loadGraph(workflowsStore.selectedWorkflowId);
    await chatStore.restoreConversation(workflowsStore.selectedWorkflowId);
  } catch (error) {
    ui.setError(String(error.message || error));
  }
});
</script>

<template>
  <div
    class="app-frame"
    :class="{
      'playground-mode': currentPageId === 'playground',
      'sidebar-collapsed': ui.sidebarCollapsed,
    }"
  >
    <AppSidebar
      :nav-items="navItems"
      :current-page-id="currentPageId"
      @navigate="navigateTo"
    />

    <button
      v-if="ui.sidebarCollapsed"
      class="sidebar-expand-btn"
      @click="ui.toggleSidebar()"
      title="Expand sidebar"
    >
      <ChevronRight :size="18" />
    </button>

    <main class="main-content">
      <div v-if="ui.errorMessage" class="error-banner">
        {{ ui.errorMessage }}
      </div>

      <Transition name="page-fade" mode="out-in">
        <div :key="currentPageId" class="page-stage" :class="{ 'playground-stage': currentPageId === 'playground' }">
          <RouterView />
        </div>
      </Transition>
    </main>
  </div>
</template>

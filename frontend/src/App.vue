<script setup>
import { computed, onMounted, provide } from "vue";
import { useRouter, useRoute } from "vue-router";
import {
  BrainCircuit,
  ChevronLeft,
  ChevronRight,
  GitBranch,
  LayoutDashboard,
  Moon,
  Play,
  Settings2,
  Sun,
  Users,
} from "lucide-vue-next";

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
const { locale, setLocale, t } = i18n;

const navItems = computed(() => [
  { id: "overview", label: t("nav.overview"), icon: LayoutDashboard, path: "/" },
  { id: "skills", label: t("nav.skills"), icon: BrainCircuit, path: "/skills" },
  { id: "mcpServices", label: t("nav.mcpServices"), icon: Settings2, path: "/mcp-services" },
  { id: "agents", label: t("nav.agents"), icon: Users, path: "/agents" },
  { id: "workflows", label: t("nav.workflows"), icon: GitBranch, path: "/workflows" },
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
    <!-- Sidebar -->
    <aside class="sidebar">
      <div class="sidebar-brand">
        <BrainCircuit :size="22" />
        <div>
          <h1>{{ t("brand.name") }}</h1>
          <p>{{ t("brand.subtitle") }}</p>
        </div>
      </div>

      <nav class="sidebar-nav">
        <button
          v-for="item in navItems"
          :key="item.id"
          class="sidebar-nav-item"
          :class="{ active: currentPageId === item.id }"
          @click="navigateTo(item.path)"
        >
          <component :is="item.icon" :size="20" />
          <span>{{ item.label }}</span>
        </button>
      </nav>

      <div class="sidebar-footer">
        <button class="theme-toggle" @click="ui.toggleTheme()">
          <Sun v-if="ui.theme === 'dark'" :size="16" />
          <Moon v-else :size="16" />
          <span>{{ ui.theme === 'light' ? t('theme.dark') : t('theme.light') }}</span>
        </button>
        <div class="sidebar-footer-row">
          <div class="lang-switch">
            <button
              class="lang-button"
              :class="{ active: locale === 'zh-CN' }"
              @click="setLocale('zh-CN')"
            >
              {{ t("lang.zh") }}
            </button>
            <button
              class="lang-button"
              :class="{ active: locale === 'en-US' }"
              @click="setLocale('en-US')"
            >
              {{ t("lang.en") }}
            </button>
          </div>
        </div>
        <button class="sidebar-collapse-btn" @click="ui.toggleSidebar()" title="Collapse sidebar">
          <ChevronLeft :size="16" />
        </button>
      </div>
    </aside>

    <!-- Sidebar expand button -->
    <button
      v-if="ui.sidebarCollapsed"
      class="sidebar-expand-btn"
      @click="ui.toggleSidebar()"
      title="Expand sidebar"
    >
      <ChevronRight :size="18" />
    </button>

    <!-- Main Content -->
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

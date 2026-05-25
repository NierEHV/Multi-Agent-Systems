<script setup>
import { inject } from "vue";
import {
  BrainCircuit,
  ChevronLeft,
  Moon,
  Sun,
} from "lucide-vue-next";

import { I18N_KEY } from "../i18n";
import { useUiStore } from "../stores/ui";

const props = defineProps({
  navItems: { type: Array, required: true },
  currentPageId: { type: String, required: true },
});

const emit = defineEmits(["navigate"]);

const ui = useUiStore();
const i18n = inject(I18N_KEY, null);
const t = i18n ? i18n.t : (key) => key;
const locale = i18n ? i18n.locale : null;
const setLocale = i18n ? i18n.setLocale : () => {};
</script>

<template>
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
        @click="emit('navigate', item.path)"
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
</template>

<script setup>
import { inject, reactive, ref } from "vue";
import { I18N_KEY } from "../i18n";
import {
  Code,
  FileText,
  Globe,
  Plus,
  Trash2,
  Zap,
} from "lucide-vue-next";
import { useSkillsStore } from "../stores/skills";

const skillsStore = useSkillsStore();

const i18n = inject(I18N_KEY, null);
const t = i18n?.t || ((key) => key);

const isAdding = ref(false);
const deleteConfirmId = ref("");

const form = reactive({
  name: "",
  description: "",
  instruction: "",
});

const themeTokens = [
  "agent-theme-blue",
  "agent-theme-violet",
  "agent-theme-green",
  "agent-theme-orange",
  "agent-theme-rose",
  "agent-theme-indigo",
];

function resolveSkillIcon(skill) {
  const text = `${skill.name || ""} ${skill.description || ""}`.toLowerCase();
  if (text.includes("search") || text.includes("web") || text.includes("internet")) return Globe;
  if (text.includes("code") || text.includes("python") || text.includes("program")) return Code;
  if (text.includes("file") || text.includes("document") || text.includes("text")) return FileText;
  return Zap;
}

function canCreate() {
  return Boolean(form.name.trim() && form.description.trim() && form.instruction.trim());
}

function resetForm() {
  form.name = "";
  form.description = "";
  form.instruction = "";
  isAdding.value = false;
}

async function handleCreate() {
  if (!canCreate()) return;
  await skillsStore.create({ ...form });
  resetForm();
}

async function handleDelete(skillId) {
  await skillsStore.remove(skillId);
  deleteConfirmId.value = "";
}
</script>

<template>
  <section class="page-stack skills-page">
    <div class="manager-topbar">
      <div>
        <h2>{{ t("page.skillsTitle") }}</h2>
        <p>{{ t("page.skillsDesc") }}</p>
      </div>
      <button class="primary-button" @click="isAdding = !isAdding; if(!isAdding) resetForm()">
        <Plus :size="16" />
        {{ t("skill.createTitle") }}
      </button>
    </div>

    <Transition name="fade">
      <article v-if="isAdding" class="glass-panel add-card add-card-blue manager-add-card">
        <div class="page-stack compact-gap">
          <h4>{{ t("skill.createTitle") }}</h4>
          <input
            v-model="form.name"
            :placeholder="t('skill.name')"
            maxlength="80"
          />
          <input
            v-model="form.description"
            :placeholder="t('skill.description')"
            maxlength="200"
          />
          <textarea
            v-model="form.instruction"
            rows="5"
            :placeholder="t('skill.instruction')"
          />
          <div class="inline-actions">
            <button class="accent-button accent-button-blue" :disabled="!canCreate()" @click="handleCreate">
              {{ t("skill.save") }}
            </button>
            <button class="ghost-button" @click="resetForm">
              {{ t("skill.cancel") }}
            </button>
          </div>
        </div>
      </article>
    </Transition>

    <div v-if="!skillsStore.skills.length && !isAdding" class="glass-panel empty-state">
      <p>{{ t("skill.noSkills") }}</p>
    </div>

    <div v-if="skillsStore.skills.length" class="card-grid" style="margin-top:4px">
      <article
        v-for="(skill, index) in skillsStore.skills"
        :key="skill.id"
        class="glass-panel agent-card manager-agent-card"
      >
        <div class="agent-card-shell">
          <div class="agent-card-top">
            <div class="agent-avatar agent-avatar-hero" :class="themeTokens[index % themeTokens.length]">
              <component :is="resolveSkillIcon(skill)" :size="26" />
            </div>
            <div class="agent-action-row">
              <button
                class="icon-button"
                type="button"
                :title="t('skill.delete')"
                @click.stop="deleteConfirmId = skill.id"
              >
                <Trash2 :size="18" />
              </button>
            </div>
          </div>

          <div class="agent-card-title-block">
            <h4>{{ skill.name }}</h4>
            <p class="workflow-id">{{ skill.id.slice(0, 16) }}</p>
          </div>

          <div class="agent-card-role-wrap">
            <span class="chip role-chip agent-role-pill">{{ skill.description }}</span>
          </div>

          <details class="card-details" style="margin-top:8px">
            <summary class="text-button" style="font-size:12px;padding:2px 0">{{ t("skill.instruction") }}</summary>
            <pre class="agent-summary" style="white-space:pre-wrap;margin-top:6px;font-size:12px;line-height:1.5">{{ skill.instruction }}</pre>
          </details>

          <div v-if="deleteConfirmId === skill.id" class="inline-actions" style="margin-top:8px">
            <span style="font-size:12px;color:var(--text-muted)">{{ t("skill.deleteConfirm") }}</span>
            <button class="accent-button accent-button-rose" style="font-size:12px;padding:4px 10px" @click.stop="handleDelete(skill.id)">
              <Trash2 :size="14" />
              {{ t("skill.delete") }}
            </button>
            <button class="ghost-button" style="font-size:12px;padding:4px 10px" @click.stop="deleteConfirmId = ''">
              {{ t("skill.cancel") }}
            </button>
          </div>
        </div>
      </article>
    </div>
  </section>
</template>

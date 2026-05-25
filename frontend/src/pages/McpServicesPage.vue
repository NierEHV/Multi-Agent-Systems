<script setup>
import { inject, reactive, ref } from "vue";
import { I18N_KEY } from "../i18n";
import {
  KeyRound,
  Pencil,
  Plus,
  Server,
  Trash2,
} from "lucide-vue-next";
import { useMcpServersStore } from "../stores/mcpServers";

const mcpStore = useMcpServersStore();

const i18n = inject(I18N_KEY, null);
const t = i18n?.t || ((key) => key);

const isAdding = ref(false);
const editingId = ref("");
const deleteConfirmId = ref("");
const isSavingMcp = ref(false);

const form = reactive({
  name: "",
  description: "",
  command: "",
  args: "",
  envVars: [],
});

const themeTokens = [
  "agent-theme-blue",
  "agent-theme-violet",
  "agent-theme-green",
  "agent-theme-orange",
  "agent-theme-rose",
  "agent-theme-indigo",
];

function resetForm() {
  form.name = "";
  form.description = "";
  form.command = "";
  form.args = "";
  form.envVars = [];
  isAdding.value = false;
  editingId.value = "";
  isSavingMcp.value = false;
}

function canSave() {
  return Boolean(form.name.trim() && form.command.trim());
}

function beginCreate() {
  resetForm();
  isAdding.value = true;
}

function openEdit(server) {
  editingId.value = server.id;
  isAdding.value = true;
  const envArray = server.config?.env
    ? Object.entries(server.config.env).map(([key, value]) => ({ key, value: String(value) }))
    : [];
  form.name = server.name;
  form.description = server.description || "";
  form.command = server.config?.command || "";
  form.args = (server.config?.args || []).join(", ");
  form.envVars = envArray;
}

function cancelForm() {
  resetForm();
}

function addEnvVar() {
  form.envVars.push({ key: "", value: "" });
}

function removeEnvVar(idx) {
  form.envVars.splice(idx, 1);
}

async function handleSave() {
  if (!canSave() || isSavingMcp.value) return;
  isSavingMcp.value = true;
  const args = form.args
    ? form.args.split(",").map((s) => s.trim()).filter(Boolean)
    : [];
  const env = {};
  for (const item of form.envVars) {
    if (item.key.trim()) env[item.key.trim()] = item.value;
  }
  const payload = {
    name: form.name.trim(),
    description: form.description.trim(),
    config: { command: form.command.trim(), args, env },
  };
  if (editingId.value) {
    await mcpStore.update({ id: editingId.value, data: payload });
  } else {
    await mcpStore.create(payload);
  }
  cancelForm();
}

async function handleDelete(serverId) {
  await mcpStore.remove(serverId);
  deleteConfirmId.value = "";
}
</script>

<template>
  <section class="page-stack mcp-page">
    <div class="manager-topbar">
      <div>
        <h2>{{ t("page.mcpTitle") }}</h2>
        <p>{{ t("page.mcpDesc") }}</p>
      </div>
      <button class="primary-button" @click="beginCreate">
        <Plus :size="16" />
        {{ t("mcp.createTitle") }}
      </button>
    </div>

    <Transition name="fade">
      <article v-if="isAdding" class="glass-panel add-card add-card-violet manager-add-card">
        <div class="workflow-form-grid">
          <div class="page-stack compact-gap">
            <h4>{{ editingId ? t("mcp.editTitle") : t("mcp.createTitle") }}</h4>
            <input v-model="form.name" :placeholder="t('mcp.name')" maxlength="80" />
            <input v-model="form.description" :placeholder="t('mcp.description')" maxlength="200" />
            <input v-model="form.command" :placeholder="t('mcp.command')" />
            <input v-model="form.args" :placeholder="t('mcp.argsPlaceholder')" />
          </div>

          <div class="page-stack compact-gap">
            <h4>{{ t("mcp.env") }}</h4>
            <div
              v-for="(envVar, idx) in form.envVars"
              :key="idx"
              class="settings-env-row"
              style="display:flex;gap:6px;align-items:center"
            >
              <input v-model="envVar.key" :placeholder="t('mcp.envKey')" style="flex:1" />
              <input v-model="envVar.value" :placeholder="t('mcp.envValue')" style="flex:1" />
              <button class="icon-button" type="button" @click="removeEnvVar(idx)">
                <Trash2 :size="14" />
              </button>
            </div>
            <button class="text-button" style="align-self:flex-start" @click="addEnvVar">
              <Plus :size="14" />
              {{ t("mcp.addEnvVar") }}
            </button>
            <div class="inline-actions" style="margin-top:8px">
              <button class="accent-button accent-button-violet" :disabled="!canSave() || isSavingMcp" @click="handleSave">
                <span v-if="isSavingMcp" class="loading-spinner" style="width:14px;height:14px;border-width:2px" />
                {{ isSavingMcp ? t("mcp.saving") : t("mcp.save") }}
              </button>
              <button class="ghost-button" @click="cancelForm">
                {{ t("mcp.cancel") }}
              </button>
            </div>
          </div>
        </div>
      </article>
    </Transition>

    <div v-if="!mcpStore.mcpServers.length && !isAdding" class="glass-panel empty-state">
      <p>{{ t("mcp.noServers") }}</p>
    </div>

    <div v-if="mcpStore.mcpServers.length" class="card-grid" style="margin-top:4px">
      <article
        v-for="(server, index) in mcpStore.mcpServers"
        :key="server.id"
        class="glass-panel agent-card manager-agent-card"
      >
        <div class="agent-card-shell">
          <div class="agent-card-top">
            <div class="agent-avatar agent-avatar-hero" :class="themeTokens[index % themeTokens.length]">
              <Server :size="26" />
            </div>
            <div class="agent-action-row">
              <button
                class="icon-button"
                type="button"
                :title="t('mcp.edit')"
                @click.stop="openEdit(server)"
              >
                <Pencil :size="18" />
              </button>
              <button
                class="icon-button"
                type="button"
                :title="t('mcp.delete')"
                @click.stop="deleteConfirmId = server.id"
              >
                <Trash2 :size="18" />
              </button>
            </div>
          </div>

          <div class="agent-card-title-block">
            <h4>{{ server.name }}</h4>
            <p class="workflow-id">{{ server.id.slice(0, 16) }}</p>
          </div>

          <div class="agent-card-role-wrap">
            <span class="chip role-chip agent-role-pill">{{ server.description || "-" }}</span>
          </div>

          <div class="agent-summary" style="margin-top:6px;font-size:12px;font-family:var(--font-mono,monospace)">
            <span>{{ server.config?.command }}</span>
            <span v-for="arg in (server.config?.args || [])" :key="arg"> {{ arg }}</span>
          </div>

          <div v-if="server.config?.env && Object.keys(server.config.env).length" class="card-section" style="margin-top:6px">
            <div class="agent-installed-skill-list" style="flex-direction:column;gap:2px">
              <div v-for="(val, key) in server.config.env" :key="key" class="chip chip-dark" style="font-size:11px">
                <KeyRound :size="10" />
                {{ key }}=****
              </div>
            </div>
          </div>

          <div v-if="deleteConfirmId === server.id" class="inline-actions" style="margin-top:8px">
            <span style="font-size:12px;color:var(--text-muted)">{{ t("mcp.deleteConfirm") }}</span>
            <button class="accent-button accent-button-rose" style="font-size:12px;padding:4px 10px" @click.stop="handleDelete(server.id)">
              <Trash2 :size="14" />
              {{ t("mcp.delete") }}
            </button>
            <button class="ghost-button" style="font-size:12px;padding:4px 10px" @click.stop="deleteConfirmId = ''">
              {{ t("mcp.cancel") }}
            </button>
          </div>
        </div>
      </article>
    </div>
  </section>
</template>

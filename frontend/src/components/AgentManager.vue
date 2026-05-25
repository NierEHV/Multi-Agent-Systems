<script setup>
import {
  Bot,
  CheckCircle2,
  Code,
  Database,
  FileText,
  FolderOpen,
  Globe,
  Image as ImageIcon,
  Library,
  Mail,
  MessageCircle,
  PencilLine,
  Plus,
  Server,
  Settings2,
  ShoppingBag,
  Trash2,
  X,
  Zap,
  ChevronDown,
} from "lucide-vue-next";
import { computed, inject, reactive, ref } from "vue";
import { createAgent as apiCreateAgent, installSkill as installSkillPackage } from "../api";
import { I18N_KEY } from "../i18n";

const props = defineProps({
  agents: {
    type: Array,
    required: true,
  },
  skills: {
    type: Array,
    required: true,
  },
  mcpServers: {
    type: Array,
    default: () => [],
  },
  skillSyncStatus: {
    type: String,
    default: "",
  },
  modelProfiles: {
    type: Array,
    default: () => [],
  },
});

const emit = defineEmits(["create", "update", "delete", "quick-chat", "refresh-agents"]);
const i18n = inject(I18N_KEY, null);
const t = i18n?.t || ((key) => key);

const isAdding = ref(false);
const isCreating = ref(false);
const agentCreateError = ref("");
const isSavingEdit = ref(false);
const isSavingStore = ref(false);
const skillDropdownOpen = ref(false);
const mcpDropdownOpen = ref(false);
const addSkillDropdownOpen = ref(false);
const addMcpDropdownOpen = ref(false);

const addForm = reactive({
  name: "",
  role: "",
  details: "",
  skill_ids: [],
  builtin_capabilities: [],
  mcp_server_ids: [],
});

const editingAgent = ref(null);
const isStoreOpen = ref(false);
const storeAgentId = ref("");

const themeTokens = [
  "agent-theme-blue",
  "agent-theme-violet",
  "agent-theme-green",
  "agent-theme-orange",
  "agent-theme-rose",
  "agent-theme-indigo",
];
const maxVisibleMetaItems = 3;

const skillLibrary = computed(() =>
  props.skills.map((skill) => ({
    ...skill,
    icon: resolveSkillIcon(skill),
  })),
);

const skillMap = computed(() => {
  const map = new Map();
  skillLibrary.value.forEach((skill) => map.set(skill.id, skill));
  return map;
});

const mcpServerMap = computed(() => {
  const map = new Map();
  props.mcpServers.forEach((server) => map.set(server.id, server));
  return map;
});

const skillDropdownLabel = computed(() => {
  if (!editingAgent.value) return t("agent.none");
  const ids = editingAgent.value.skill_ids || [];
  if (!ids.length) return t("agent.noneSelected");
  const names = ids.map((id) => skillMap.value.get(id)?.name || id).filter(Boolean);
  if (names.length <= 2) return names.join(", ");
  return `${names.length} skills selected`;
});

const mcpDropdownLabel = computed(() => {
  if (!editingAgent.value) return t("agent.none");
  const ids = editingAgent.value.mcp_server_ids || [];
  if (!ids.length) return t("agent.noneSelected");
  const names = ids.map((id) => mcpServerMap.value.get(id)?.name || id).filter(Boolean);
  if (names.length <= 2) return names.join(", ");
  return `${names.length} MCP servers selected`;
});

const addSkillDropdownLabel = computed(() => {
  const ids = addForm.skill_ids || [];
  if (!ids.length) return t("agent.noneSelected");
  const names = ids.map((id) => skillMap.value.get(id)?.name || id).filter(Boolean);
  if (names.length <= 2) return names.join(", ");
  return `${names.length} skills selected`;
});

const addMcpDropdownLabel = computed(() => {
  const ids = addForm.mcp_server_ids || [];
  if (!ids.length) return t("agent.noneSelected");
  const names = ids.map((id) => mcpServerMap.value.get(id)?.name || id).filter(Boolean);
  if (names.length <= 2) return names.join(", ");
  return `${names.length} MCP servers selected`;
});

function closeDropdowns() {
  skillDropdownOpen.value = false;
  mcpDropdownOpen.value = false;
}

const decoratedAgents = computed(() =>
  props.agents.map((agent, index) => {
    const roleLabel = resolveRoleLabel(agent.name, agent.description);
    const boundSkills = (agent.skill_ids || [])
      .map((skillId) => {
        const skill = skillMap.value.get(skillId);
        return {
          id: skillId,
          name: skill?.name || t("agent.unknownSkill"),
          icon: skill?.icon || Zap,
        };
      })
      .filter((item) => item.name);
    const builtinCapabilities = builtinCapabilityOptions.value.filter((option) =>
      (agent.builtin_capabilities || []).includes(option.id),
    );
    const boundMcpServers = (agent.mcp_server_ids || [])
      .map((serverId) => {
        const server = mcpServerMap.value.get(serverId);
        return {
          id: serverId,
          name: server?.name || t("agent.unknownMcp"),
          icon: Server,
        };
      })
      .filter((item) => item.name);
    const visibleSkills =
      boundSkills.length > maxVisibleMetaItems
        ? boundSkills.slice(0, maxVisibleMetaItems - 1)
        : boundSkills.slice(0, maxVisibleMetaItems);
    const visibleCapabilities =
      builtinCapabilities.length > maxVisibleMetaItems
        ? builtinCapabilities.slice(0, maxVisibleMetaItems - 1)
        : builtinCapabilities.slice(0, maxVisibleMetaItems);
    return {
      ...agent,
      roleLabel,
      allBoundSkills: boundSkills,
      boundSkills: visibleSkills,
      hiddenSkillCount: Math.max(0, boundSkills.length - visibleSkills.length),
      allBuiltinCapabilities: builtinCapabilities,
      builtinCapabilities: visibleCapabilities,
      hiddenCapabilityCount: Math.max(0, builtinCapabilities.length - visibleCapabilities.length),
      boundMcpServers,
      theme: themeTokens[index % themeTokens.length],
    };
  }),
);

const storeAgent = computed(
  () => props.agents.find((agent) => agent.id === storeAgentId.value) || null,
);

const builtinCapabilityOptions = computed(() => [
  {
    id: "filesystem",
    label: t("agent.fileOperations"),
    description: t("agent.fileOperationsDesc"),
    icon: PencilLine,
  },
]);

function resolveRoleLabel(name, description) {
  const normalized = String(name || "").trim().toLowerCase();
  const nameMap = {
    "architecture coach": t("agent.systemArchitect"),
    "documentation writer": t("agent.technicalWriter"),
    "learning coach": t("agent.educationSpecialist"),
  };
  if (nameMap[normalized]) return nameMap[normalized];

  const shorten = (text) => {
    const rawText = String(text || "").trim();
    if (!rawText) return "";
    const maxLength = 18;
    if (rawText.length <= maxLength) return rawText;
    return `${rawText.slice(0, maxLength - 3).trim()}...`;
  };

  const raw = String(description || "").trim();
  if (!raw) return t("agent.specialist");
  if (raw.length <= 18) return raw;
  const head = raw.split(/[,.，。；;]/)[0].trim();
  if (head) return shorten(head);
  return shorten(raw);
}

function previewPrompt(text) {
  const raw = String(text || "").trim();
  if (!raw) return "";
  return raw.replace(/\s+/g, " ");
}

function resolveSkillIcon(skill) {
  const text = `${skill.name || ""} ${skill.description || ""} ${skill.instruction || ""}`.toLowerCase();
  if (text.includes("search") || text.includes("web") || text.includes("internet")) return Globe;
  if (text.includes("code") || text.includes("python")) return Code;
  if (text.includes("image") || text.includes("vision")) return ImageIcon;
  if (text.includes("file") || text.includes("document")) return FileText;
  if (text.includes("database") || text.includes("sql")) return Database;
  if (text.includes("mail") || text.includes("email")) return Mail;
  return Zap;
}

function getSkillPreflight(skill) {
  const runtime = skill?.runtime_preflight;
  if (!runtime || typeof runtime !== "object") return null;
  return runtime;
}

function getSkillRuntimeLabel(skill) {
  const runtime = getSkillPreflight(skill);
  if (!runtime) return t("agent.runtimeUnknown");
  const status = String(runtime.status || "");
  if (status === "ready") return t("agent.runtimeReady");
  if (status === "prompt_only") return t("agent.promptOnly");
  if (status === "missing_environment") return t("agent.missingEnv");
  if (status === "missing_shell_dependencies") return t("agent.missingDeps");
  if (status === "missing_launcher") return t("agent.missingLauncher");
  if (status === "missing_command_target") return t("agent.missingScript");
  if (status === "invalid_local_path") return t("agent.invalidPath");
  if (status === "invalid_tool") return t("agent.invalidTool");
  return t("agent.runtimeBlocked");
}

function getSkillRuntimeClass(skill) {
  const runtime = getSkillPreflight(skill);
  if (!runtime) return "unknown";
  if (runtime.ready) return "ready";
  return "blocked";
}

function getSkillRuntimeDetail(skill) {
  const runtime = getSkillPreflight(skill);
  if (!runtime) return "";
  const missingLaunchers = Array.isArray(runtime.missing_launchers) ? runtime.missing_launchers : [];
  if (missingLaunchers.length) {
    return `Launchers: ${missingLaunchers.join(", ")}`;
  }
  const missingDeps = Array.isArray(runtime.missing_shell_dependencies)
    ? runtime.missing_shell_dependencies
    : [];
  if (missingDeps.length) {
    return `Deps: ${missingDeps.join(", ")}`;
  }
  const missingEnv = Array.isArray(runtime.missing_env_vars) ? runtime.missing_env_vars : [];
  if (missingEnv.length) {
    return `Env: ${missingEnv.join(", ")}`;
  }
  if (runtime.node_prepare_required) {
    return "First run may install node dependencies";
  }
  if (runtime.python_prepare_required) {
    return "First run may install python dependencies";
  }
  return String(runtime.message || "");
}

function canCreate() {
  return Boolean(addForm.name.trim() && addForm.role.trim() && addForm.details.trim());
}

function resetCreateForm() {
  isAdding.value = false;
  addForm.name = "";
  addForm.role = "";
  addForm.details = "";
  addForm.skill_ids = [];
  addForm.builtin_capabilities = [];
  addForm.mcp_server_ids = [];
  closeAddDropdowns();
}

function beginCreate() {
  resetCreateForm();
  isAdding.value = true;
}

function beginEdit(agent) {
  isAdding.value = false;
  editingAgent.value = {
    id: agent.id,
    name: agent.name || "",
    role: agent.description || "",
    details: agent.system_prompt || "",
    model: agent.model ?? null,
    model_profile_id: agent.model_profile_id ?? null,
    skill_ids: [...(agent.skill_ids || [])],
    builtin_capabilities: [...(agent.builtin_capabilities || [])],
    mcp_server_ids: [...(agent.mcp_server_ids || [])],
  };
}

function closeEdit() {
  editingAgent.value = null;
  closeDropdowns();
}

function removeAgent(agentId) {
  emit("delete", agentId);
  if (editingAgent.value?.id === agentId) {
    closeEdit();
  }
}

function toggleEditingSkill(skillId) {
  if (!editingAgent.value) return;
  const current = new Set(editingAgent.value.skill_ids || []);
  if (current.has(skillId)) {
    current.delete(skillId);
  } else {
    current.add(skillId);
  }
  editingAgent.value.skill_ids = [...current];
}

function toggleBuiltinCapability(capabilityId) {
  if (!editingAgent.value) return;
  const current = new Set(editingAgent.value.builtin_capabilities || []);
  if (current.has(capabilityId)) {
    current.delete(capabilityId);
  } else {
    current.add(capabilityId);
  }
  editingAgent.value.builtin_capabilities = [...current];
}

function toggleEditingMcpServer(serverId) {
  if (!editingAgent.value) return;
  const current = new Set(editingAgent.value.mcp_server_ids || []);
  if (current.has(serverId)) {
    current.delete(serverId);
  } else {
    current.add(serverId);
  }
  editingAgent.value.mcp_server_ids = [...current];
}

function toggleAddSkill(skillId) {
  const current = new Set(addForm.skill_ids || []);
  if (current.has(skillId)) {
    current.delete(skillId);
  } else {
    current.add(skillId);
  }
  addForm.skill_ids = [...current];
}

function toggleAddBuiltinCapability(capabilityId) {
  const current = new Set(addForm.builtin_capabilities || []);
  if (current.has(capabilityId)) {
    current.delete(capabilityId);
  } else {
    current.add(capabilityId);
  }
  addForm.builtin_capabilities = [...current];
}

function toggleAddMcpServer(serverId) {
  const current = new Set(addForm.mcp_server_ids || []);
  if (current.has(serverId)) {
    current.delete(serverId);
  } else {
    current.add(serverId);
  }
  addForm.mcp_server_ids = [...current];
}

function closeAddDropdowns() {
  addSkillDropdownOpen.value = false;
  addMcpDropdownOpen.value = false;
}

function openSkillStore(agentId) {
  storeAgentId.value = agentId;
  isStoreOpen.value = true;
}

function startQuickChat(agent) {
  emit("quick-chat", agent);
}

function closeSkillStore() {
  isStoreOpen.value = false;
  storeAgentId.value = "";
}

async function submitCreate() {
  if (!canCreate() || isCreating.value) return;
  agentCreateError.value = "";
  isCreating.value = true;
  try {
    await apiCreateAgent({
      name: addForm.name,
      description: addForm.role,
      system_prompt: addForm.details,
      skill_ids: [...addForm.skill_ids],
      builtin_capabilities: [...addForm.builtin_capabilities],
      mcp_server_ids: [...addForm.mcp_server_ids],
    });
    emit("refresh-agents");
    resetCreateForm();
  } catch (error) {
    agentCreateError.value = String(error?.message || error || "Failed to create agent");
  } finally {
    isCreating.value = false;
  }
}

async function submitEdit() {
  if (!editingAgent.value) return;
  if (!editingAgent.value.name.trim() || !editingAgent.value.role.trim() || !editingAgent.value.details.trim()) return;
  if (isSavingEdit.value) return;
  isSavingEdit.value = true;
  try {
    await emit("update", {
      id: editingAgent.value.id,
      data: {
        name: editingAgent.value.name,
        description: editingAgent.value.role,
        system_prompt: editingAgent.value.details,
        model: editingAgent.value.model,
        model_profile_id: editingAgent.value.model_profile_id || null,
        skill_ids: [...editingAgent.value.skill_ids],
        builtin_capabilities: [...editingAgent.value.builtin_capabilities],
        mcp_server_ids: [...(editingAgent.value.mcp_server_ids || [])],
      },
    });
    closeEdit();
  } finally {
    isSavingEdit.value = false;
  }
}

async function toggleStoreSkill(skillId) {
  if (!storeAgent.value || isSavingStore.value) return;
  const currentSkills = [...(storeAgent.value.skill_ids || [])];
  const installing = !currentSkills.includes(skillId);
  const nextSkills = currentSkills.includes(skillId)
    ? currentSkills.filter((id) => id !== skillId)
    : [...currentSkills, skillId];

  isSavingStore.value = true;
  try {
    if (installing) {
      await installSkillPackage(skillId);
    }
    await emit("update", {
      id: storeAgent.value.id,
      data: {
        name: storeAgent.value.name,
        description: storeAgent.value.description,
        system_prompt: storeAgent.value.system_prompt,
        model: storeAgent.value.model ?? null,
        model_profile_id: storeAgent.value.model_profile_id || null,
        skill_ids: nextSkills,
        builtin_capabilities: [...(storeAgent.value.builtin_capabilities || [])],
        mcp_server_ids: [...(storeAgent.value.mcp_server_ids || [])],
      },
    });
    if (editingAgent.value?.id === storeAgent.value.id) {
      editingAgent.value.skill_ids = [...nextSkills];
    }
  } finally {
    isSavingStore.value = false;
  }
}

function isSkillInstalled(skillId) {
  return Boolean(storeAgent.value?.skill_ids?.includes(skillId));
}

function resolveModelProfileName(profileId) {
  if (!profileId) return "";
  const profile = props.modelProfiles.find((p) => p.id === profileId);
  return profile?.name || "";
}

</script>

<template>
  <section class="page-stack agents-page">
    <div class="manager-topbar">
      <div>
        <h2>{{ t("nav.agents") }}</h2>
        <p>{{ t("page.agentsDesc") }}</p>
      </div>
      <button class="primary-button" @click="beginCreate">
        <Plus :size="16" />
        {{ t("agent.new") }}
      </button>
    </div>

    <div class="agent-grid">
      <article v-if="isAdding" class="glass-panel add-card add-card-blue manager-add-card">
        <div class="page-stack compact-gap" @click="closeAddDropdowns">
          <h4>{{ t("agent.createTitle") }}</h4>
          <input
            v-model="addForm.name"
            :placeholder="t('agent.name')"
          />
          <input
            v-model="addForm.role"
            :placeholder="t('agent.role')"
          />
          <textarea
            v-model="addForm.details"
            rows="5"
            :placeholder="t('agent.prompt')"
          />
          <div class="agent-modal-field">
            <label>{{ t("agent.skills") }}</label>
            <div class="multi-select-wrapper">
              <button type="button" class="multi-select-trigger" @click.stop="addSkillDropdownOpen = !addSkillDropdownOpen; addMcpDropdownOpen = false">
                <span class="multi-select-label">{{ addSkillDropdownLabel }}</span>
                <ChevronDown :size="14" class="multi-select-chevron" :class="{ open: addSkillDropdownOpen }" />
              </button>
              <div v-if="addSkillDropdownOpen" class="multi-select-panel" @click.stop>
                <div v-if="props.skills.length === 0" class="multi-select-empty">{{ t("agent.noSkillsAvailable") }}</div>
                <label
                  v-for="skill in props.skills"
                  :key="skill.id"
                  class="multi-select-option"
                >
                  <input
                    type="checkbox"
                    :checked="(addForm.skill_ids || []).includes(skill.id)"
                    @change="toggleAddSkill(skill.id)"
                  />
                  <component :is="resolveSkillIcon(skill)" :size="14" />
                  <span>{{ skill.name }}</span>
                </label>
              </div>
            </div>
          </div>
          <div class="agent-modal-field">
            <label>{{ t("agent.builtinCapabilities") }}</label>
            <div class="agent-modal-capability-list">
              <button
                v-for="capability in builtinCapabilityOptions"
                :key="capability.id"
                type="button"
                class="agent-modal-capability-item"
                :class="{ active: addForm.builtin_capabilities.includes(capability.id) }"
                @click="toggleAddBuiltinCapability(capability.id)"
              >
                <div class="agent-modal-capability-main">
                  <component :is="capability.icon" :size="16" />
                  <div>
                    <strong>{{ capability.label }}</strong>
                    <p>{{ capability.description }}</p>
                  </div>
                </div>
              </button>
            </div>
          </div>
          <div class="agent-modal-field">
            <label>{{ t("agent.mcpServers") }}</label>
            <div class="multi-select-wrapper">
              <button type="button" class="multi-select-trigger" @click.stop="addMcpDropdownOpen = !addMcpDropdownOpen; addSkillDropdownOpen = false">
                <span class="multi-select-label">{{ addMcpDropdownLabel }}</span>
                <ChevronDown :size="14" class="multi-select-chevron" :class="{ open: addMcpDropdownOpen }" />
              </button>
              <div v-if="addMcpDropdownOpen" class="multi-select-panel" @click.stop>
                <div v-if="props.mcpServers.length === 0" class="multi-select-empty">{{ t("agent.noMcpServersAvailable") }}</div>
                <label
                  v-for="server in props.mcpServers"
                  :key="server.id"
                  class="multi-select-option"
                >
                  <input
                    type="checkbox"
                    :checked="(addForm.mcp_server_ids || []).includes(server.id)"
                    @change="toggleAddMcpServer(server.id)"
                  />
                  <Server :size="14" />
                  <span>{{ server.name }}</span>
                </label>
              </div>
            </div>
          </div>
          <div v-if="agentCreateError" class="error-banner" style="margin:0">
            {{ agentCreateError }}
          </div>
          <div class="inline-actions">
            <button class="accent-button accent-button-blue" :disabled="!canCreate() || isCreating" @click="submitCreate">
              <span v-if="isCreating" class="loading-spinner" style="width:14px;height:14px;border-width:2px" />
              {{ isCreating ? t("agent.creating") : t("agent.save") }}
            </button>
            <button class="ghost-button" :disabled="isCreating" @click="resetCreateForm">
              {{ t("agent.cancel") }}
            </button>
          </div>
        </div>
      </article>

      <article
        v-for="agent in decoratedAgents"
        :key="agent.id"
        class="glass-panel agent-card manager-agent-card"
      >
        <div class="agent-card-shell">
          <div class="agent-card-top">
            <div class="agent-avatar agent-avatar-hero" :class="agent.theme">
              <Bot :size="26" />
            </div>
            <div class="agent-action-row">
              <button
                class="icon-button icon-button-store"
                type="button"
                :title="t('agent.installSkills')"
                @click.stop="openSkillStore(agent.id)"
              >
                <ShoppingBag :size="18" />
              </button>
              <button
                class="icon-button icon-button-chat"
                type="button"
                :title="t('agent.chatWithAgent')"
                @click.stop="startQuickChat(agent)"
              >
                <MessageCircle :size="18" />
              </button>
            <button
              class="icon-button"
              type="button"
              :title="t('agent.editTitle')"
              @click.stop="beginEdit(agent)"
            >
              <Settings2 :size="18" />
            </button>
            <button
              class="icon-button"
              type="button"
              :title="t('agent.delete')"
              @click.stop="removeAgent(agent.id)"
            >
              <Trash2 :size="18" />
            </button>
          </div>
        </div>

          <div class="agent-card-title-block">
            <h4>{{ agent.name }}</h4>
            <p class="workflow-id">agent_{{ agent.id }}</p>
          </div>

          <div class="agent-card-role-wrap">
            <span class="chip role-chip agent-role-pill" :title="agent.description">{{ agent.roleLabel }}</span>
            <span v-if="agent.model_profile_id && resolveModelProfileName(agent.model_profile_id)" class="chip chip-amber" style="margin-left:6px">
              {{ resolveModelProfileName(agent.model_profile_id) }}
            </span>
          </div>

          <p class="agent-summary agent-prompt-preview" :title="agent.system_prompt || ''">
            {{ previewPrompt(agent.system_prompt) || "-" }}
          </p>

          <div class="agent-card-sections">
            <div class="agent-installed-skills agent-meta-group">
              <p class="agent-installed-skills-title agent-section-title-skills">
                <Zap :size="10" />
                <span>{{ t("agent.installSkills") }}</span>
              </p>
              <div v-if="agent.boundSkills.length" class="agent-installed-skill-list">
                <div
                  v-for="skill in agent.boundSkills"
                  :key="`${agent.id}_${skill.id}`"
                  class="agent-installed-skill"
                >
                  <span class="agent-installed-skill-icon">
                    <component :is="skill.icon" :size="12" />
                  </span>
                  <span>{{ skill.name }}</span>
                </div>
                <div
                  v-if="agent.hiddenSkillCount > 0"
                  class="agent-installed-skill agent-installed-skill-more agent-more-skill"
                >
                  {{ t("agent.more", { count: agent.hiddenSkillCount }) }}
                </div>
                <div
                  v-if="agent.hiddenSkillCount > 0"
                  class="agent-meta-popover"
                >
                  <p class="agent-meta-popover-title">{{ t("agent.allSkills") }}</p>
                  <div class="agent-meta-popover-list">
                    <div
                      v-for="skill in agent.allBoundSkills"
                      :key="`${agent.id}_all_${skill.id}`"
                      class="agent-installed-skill agent-meta-popover-pill"
                    >
                      <span class="agent-installed-skill-icon">
                        <component :is="skill.icon" :size="12" />
                      </span>
                      <span>{{ skill.name }}</span>
                    </div>
                  </div>
                </div>
              </div>
              <div v-else class="agent-empty-meta">{{ t("agent.noSkillsInstalled") }}</div>
            </div>

            <div class="agent-installed-skills agent-meta-group">
              <p class="agent-installed-skills-title agent-section-title-capabilities">
                <FolderOpen :size="10" />
                <span>{{ t("agent.builtinCapabilities") }}</span>
              </p>
              <div v-if="agent.builtinCapabilities.length" class="agent-installed-skill-list">
                <div
                  v-for="capability in agent.builtinCapabilities"
                  :key="`${agent.id}_${capability.id}`"
                  class="agent-installed-skill capability-pill"
                >
                  <span class="agent-installed-skill-icon">
                    <component :is="capability.icon || FolderOpen" :size="12" />
                  </span>
                  <span>{{ capability.label }}</span>
                </div>
                <div
                  v-if="agent.hiddenCapabilityCount > 0"
                  class="agent-installed-skill agent-installed-skill-more capability-pill agent-more-capability"
                >
                  {{ t("agent.more", { count: agent.hiddenCapabilityCount }) }}
                </div>
                <div
                  v-if="agent.hiddenCapabilityCount > 0"
                  class="agent-meta-popover"
                >
                  <p class="agent-meta-popover-title">{{ t("agent.allCapabilities") }}</p>
                  <div class="agent-meta-popover-list">
                    <div
                      v-for="capability in agent.allBuiltinCapabilities"
                      :key="`${agent.id}_allcap_${capability.id}`"
                      class="agent-installed-skill capability-pill agent-meta-popover-pill"
                    >
                      <span class="agent-installed-skill-icon">
                        <component :is="capability.icon || FolderOpen" :size="12" />
                      </span>
                      <span>{{ capability.label }}</span>
                    </div>
                  </div>
                </div>
              </div>
              <div v-else class="agent-empty-meta">{{ t("agent.noCapabilitiesEnabled") }}</div>
            </div>

            <div class="agent-installed-skills agent-meta-group">
              <p class="agent-installed-skills-title agent-section-title-capabilities">
                <Server :size="10" />
                <span>{{ t("agent.mcpServers") }}</span>
              </p>
              <div v-if="agent.boundMcpServers.length" class="agent-installed-skill-list">
                <div
                  v-for="server in agent.boundMcpServers"
                  :key="`${agent.id}_mcp_${server.id}`"
                  class="agent-installed-skill capability-pill"
                >
                  <span class="agent-installed-skill-icon">
                    <Server :size="12" />
                  </span>
                  <span>{{ server.name }}</span>
                </div>
              </div>
              <div v-else class="agent-empty-meta">{{ t("agent.noMcpServersBound") }}</div>
            </div>
          </div>
        </div>
      </article>
    </div>

    <div v-if="editingAgent" class="agent-modal-overlay" @click="closeEdit">
      <section class="agent-modal-panel" @click.stop>
        <header class="agent-modal-header">
          <h3>{{ t("agent.editTitle") }}</h3>
          <button type="button" class="agent-modal-close" @click="closeEdit">
            <X :size="20" />
          </button>
        </header>
        <div class="agent-modal-body" @click="closeDropdowns">
          <div class="agent-modal-field">
            <label>{{ t("agent.name") }}</label>
            <input v-model="editingAgent.name" class="app-input" />
          </div>
          <div class="agent-modal-field">
            <label>{{ t("agent.role") }}</label>
            <input v-model="editingAgent.role" class="app-input" />
          </div>
          <div class="agent-modal-field">
            <label>{{ t("agent.systemPrompt") }}</label>
            <textarea v-model="editingAgent.details" rows="4" class="app-textarea"></textarea>
          </div>
          <div class="agent-modal-field">
            <label>{{ t("agent.skills") }}</label>
            <div class="multi-select-wrapper">
              <button type="button" class="multi-select-trigger" @click.stop="skillDropdownOpen = !skillDropdownOpen; mcpDropdownOpen = false">
                <span class="multi-select-label">{{ skillDropdownLabel }}</span>
                <ChevronDown :size="14" class="multi-select-chevron" :class="{ open: skillDropdownOpen }" />
              </button>
              <div v-if="skillDropdownOpen" class="multi-select-panel" @click.stop>
                <div v-if="props.skills.length === 0" class="multi-select-empty">{{ t("agent.noSkillsAvailable") }}</div>
                <label
                  v-for="skill in props.skills"
                  :key="skill.id"
                  class="multi-select-option"
                >
                  <input
                    type="checkbox"
                    :checked="(editingAgent.skill_ids || []).includes(skill.id)"
                    @change="toggleEditingSkill(skill.id)"
                  />
                  <component :is="resolveSkillIcon(skill)" :size="14" />
                  <span>{{ skill.name }}</span>
                </label>
              </div>
            </div>
          </div>
          <div class="agent-modal-field">
            <label>{{ t("agent.builtinCapabilities") }}</label>
            <div class="agent-modal-capability-list">
              <button
                v-for="capability in builtinCapabilityOptions"
                :key="capability.id"
                type="button"
                class="agent-modal-capability-item"
                :class="{ active: editingAgent.builtin_capabilities.includes(capability.id) }"
                @click="toggleBuiltinCapability(capability.id)"
              >
                <div class="agent-modal-capability-main">
                  <component :is="capability.icon" :size="16" />
                  <div>
                    <strong>{{ capability.label }}</strong>
                    <p>{{ capability.description }}</p>
                  </div>
                </div>
              </button>
            </div>
          </div>
          <div class="agent-modal-field">
            <label>{{ t("agent.mcpServers") }}</label>
            <div class="multi-select-wrapper">
              <button type="button" class="multi-select-trigger" @click.stop="mcpDropdownOpen = !mcpDropdownOpen; skillDropdownOpen = false">
                <span class="multi-select-label">{{ mcpDropdownLabel }}</span>
                <ChevronDown :size="14" class="multi-select-chevron" :class="{ open: mcpDropdownOpen }" />
              </button>
              <div v-if="mcpDropdownOpen" class="multi-select-panel" @click.stop>
                <div v-if="props.mcpServers.length === 0" class="multi-select-empty">{{ t("agent.noMcpServersAvailable") }}</div>
                <label
                  v-for="server in props.mcpServers"
                  :key="server.id"
                  class="multi-select-option"
                >
                  <input
                    type="checkbox"
                    :checked="(editingAgent.mcp_server_ids || []).includes(server.id)"
                    @change="toggleEditingMcpServer(server.id)"
                  />
                  <Server :size="14" />
                  <span>{{ server.name }}</span>
                </label>
              </div>
            </div>
          </div>
          <div class="agent-modal-field">
            <label>{{ t("agent.modelProfile") }}</label>
            <select v-model="editingAgent.model_profile_id" class="app-select">
              <option :value="null">{{ t("agent.modelProfileDefault") }}</option>
              <option
                v-for="profile in modelProfiles"
                :key="profile.id"
                :value="profile.id"
              >
                {{ profile.name }} ({{ profile.model }})
              </option>
            </select>
          </div>
        </div>
        <footer class="agent-modal-footer">
          <button type="button" class="agent-modal-cancel" @click="closeEdit">
            {{ t("agent.cancel") }}
          </button>
          <button type="button" class="agent-modal-save" :disabled="isSavingEdit" @click="submitEdit">
            {{ isSavingEdit ? t("agent.saving") : t("agent.save") }}
          </button>
        </footer>
      </section>
    </div>

    <div v-if="isStoreOpen" class="skill-store-overlay" @click="closeSkillStore">
      <section class="skill-store-panel" @click.stop>
        <header class="skill-store-header">
          <div class="skill-store-brand">
            <div class="skill-store-brand-icon">
              <Library :size="20" />
            </div>
            <div>
              <h3>{{ t("agent.localSkills") }}</h3>
              <p>{{ t("agent.workspaceSkillRepo") }}</p>
            </div>
          </div>
          <div class="skill-store-header-actions">
            <button type="button" class="skill-store-close" @click="closeSkillStore">
              <X :size="22" />
            </button>
          </div>
        </header>
        <div v-if="skillSyncStatus" class="skill-store-sync-note">
          {{ skillSyncStatus }}
        </div>

        <div class="skill-store-grid">
          <article
            v-for="skill in skillLibrary"
            :key="`store_${skill.id}`"
            class="skill-store-card"
            :class="{ installed: isSkillInstalled(skill.id) }"
          >
            <div class="skill-store-card-top">
              <div class="skill-store-icon" :class="{ installed: isSkillInstalled(skill.id) }">
                <component :is="skill.icon" :size="18" />
              </div>
              <span v-if="isSkillInstalled(skill.id)" class="skill-store-installed-badge">
                <CheckCircle2 :size="12" />
                {{ t("agent.installed") }}
              </span>
            </div>
            <h4>{{ skill.name }}</h4>
            <p>{{ skill.description }}</p>
            <div
              class="skill-runtime-chip"
              :class="getSkillRuntimeClass(skill)"
            >
              <strong>{{ getSkillRuntimeLabel(skill) }}</strong>
              <span>{{ getSkillRuntimeDetail(skill) }}</span>
            </div>
            <button
              type="button"
              class="skill-store-action"
              :class="{ uninstall: isSkillInstalled(skill.id) }"
              :disabled="isSavingStore"
              @click="toggleStoreSkill(skill.id)"
            >
              {{ isSkillInstalled(skill.id) ? t("agent.uninstall") : t("agent.installSkill") }}
            </button>
          </article>
        </div>

        <footer class="skill-store-footer">
          <button type="button" class="skill-store-done" @click="closeSkillStore">
            {{ t("agent.done") }}
          </button>
        </footer>
      </section>
    </div>
  </section>
</template>

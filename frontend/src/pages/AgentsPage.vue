<script setup>
import AgentManager from "../components/AgentManager.vue";

defineProps({
  agents: { type: Array, required: true },
  skills: { type: Array, required: true },
  mcpServers: { type: Array, default: () => [] },
  skillSyncStatus: { type: String, default: "" },
  modelProfiles: { type: Array, default: () => [] },
});

defineEmits(["create", "update", "delete", "quick-chat", "refresh-agents"]);
</script>

<template>
  <AgentManager
    :agents="agents"
    :skills="skills"
    :mcp-servers="mcpServers"
    :skill-sync-status="skillSyncStatus"
    :model-profiles="modelProfiles"
    @create="$emit('create', $event)"
    @update="$emit('update', $event)"
    @delete="$emit('delete', $event)"
    @quick-chat="$emit('quick-chat', $event)"
    @refresh-agents="$emit('refresh-agents')"
  />
</template>

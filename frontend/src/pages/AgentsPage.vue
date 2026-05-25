<script setup>
import { useRouter } from "vue-router";
import AgentManager from "../components/AgentManager.vue";
import { useAgentsStore } from "../stores/agents";
import { useSkillsStore } from "../stores/skills";
import { useMcpServersStore } from "../stores/mcpServers";
import { useSettingsStore } from "../stores/settings";

const router = useRouter();
const agentsStore = useAgentsStore();
const skillsStore = useSkillsStore();
const mcpStore = useMcpServersStore();
const settingsStore = useSettingsStore();

function onQuickChat(agent) {
  agentsStore.quickChat(agent, router);
}
</script>

<template>
  <AgentManager
    :agents="agentsStore.agents"
    :skills="skillsStore.skills"
    :mcp-servers="mcpStore.mcpServers"
    :model-profiles="settingsStore.appSettings?.model_profiles || []"
    @create="agentsStore.create($event)"
    @update="agentsStore.update($event)"
    @delete="agentsStore.remove($event)"
    @quick-chat="onQuickChat"
    @refresh-agents="agentsStore.load()"
  />
</template>

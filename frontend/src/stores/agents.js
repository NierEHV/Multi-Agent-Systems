import { defineStore } from "pinia";
import { ref } from "vue";
import {
  createAgent,
  createWorkflow,
  deleteAgent,
  fetchAgents,
  fetchWorkflows,
  updateAgent,
} from "../api";
import { useUiStore } from "./ui";
import { useWorkflowsStore } from "./workflows";

export const useAgentsStore = defineStore("agents", () => {
  const agents = ref([]);

  async function load() {
    agents.value = await fetchAgents();
  }

  async function create(payload) {
    const ui = useUiStore();
    ui.clearError();
    try {
      const createdAgent = await createAgent(payload);
      const latestAgents = await fetchAgents();
      agents.value = [
        createdAgent,
        ...latestAgents.filter((a) => a.id !== createdAgent.id),
      ];
    } catch (error) {
      ui.setError(String(error.message || error));
    }
  }

  async function update(payload) {
    const ui = useUiStore();
    ui.clearError();
    try {
      await updateAgent(payload.id, payload.data);
      agents.value = await fetchAgents();
    } catch (error) {
      ui.setError(String(error.message || error));
    }
  }

  async function remove(agentId) {
    const ui = useUiStore();
    ui.clearError();
    try {
      await deleteAgent(agentId);
      agents.value = await fetchAgents();
      const workflowsStore = useWorkflowsStore();
      workflowsStore.workflows.value = await fetchWorkflows();
    } catch (error) {
      ui.setError(String(error.message || error));
    }
  }

  async function quickChat(agent, router) {
    if (!agent?.id) return;
    const ui = useUiStore();
    ui.clearError();
    try {
      const workflowsStore = useWorkflowsStore();
      let targetWorkflow = workflowsStore.workflows.value.find(
        (w) =>
          w.type === "single_agent_chat" &&
          Array.isArray(w.specialist_agent_ids) &&
          w.specialist_agent_ids.length === 1 &&
          w.specialist_agent_ids[0] === agent.id,
      );

      if (!targetWorkflow) {
        targetWorkflow = await createWorkflow({
          name: `${agent.name || "Agent"} Chat`,
          type: "single_agent_chat",
          specialist_agent_ids: [agent.id],
          finalizer_enabled: false,
          router_prompt: "Direct single-agent chat workflow.",
        });
        workflowsStore.workflows.value = await fetchWorkflows();
        targetWorkflow =
          workflowsStore.workflows.value.find((w) => w.id === targetWorkflow.id) ||
          targetWorkflow;
      }

      workflowsStore.selectWorkflow(targetWorkflow.id);
      await workflowsStore.loadGraph(targetWorkflow.id);
      router.push("/playground");
    } catch (error) {
      ui.setError(String(error.message || error));
    }
  }

  return { agents, load, create, update, remove, quickChat };
});

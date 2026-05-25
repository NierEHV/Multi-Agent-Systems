import { computed, ref } from "vue";
import { defineStore } from "pinia";
import {
  createWorkflow,
  deleteWorkflow,
  fetchTemplates,
  fetchWorkflowGraph,
  fetchWorkflows,
  updateWorkflow,
} from "../api";
import { useUiStore } from "./ui";
import router from "../router";

const SELECTED_WORKFLOW_KEY = "agent-playground:selected-workflow";

function getStoredSelectedWorkflowId() {
  try {
    return String(
      window.localStorage.getItem(SELECTED_WORKFLOW_KEY) || "",
    ).trim();
  } catch {
    return "";
  }
}

function setStoredSelectedWorkflowId(workflowId) {
  try {
    if (workflowId) {
      window.localStorage.setItem(SELECTED_WORKFLOW_KEY, workflowId);
    } else {
      window.localStorage.removeItem(SELECTED_WORKFLOW_KEY);
    }
  } catch {
    // ignore storage failures
  }
}

export const useWorkflowsStore = defineStore("workflows", () => {
  const workflows = ref([]);
  const templates = ref([]);
  const selectedWorkflowId = ref("");
  const selectedGraph = ref(null);

  const selectedWorkflow = computed(() =>
    workflows.value.find((w) => w.id === selectedWorkflowId.value) || null,
  );

  async function loadAll() {
    const [fetchedTemplates, fetchedWorkflows] = await Promise.all([
      fetchTemplates(),
      fetchWorkflows(),
    ]);
    templates.value = fetchedTemplates;
    workflows.value = fetchedWorkflows;

    if (!selectedWorkflowId.value && workflows.value.length) {
      const storedId = getStoredSelectedWorkflowId();
      const restored = workflows.value.find((w) => w.id === storedId);
      selectedWorkflowId.value = restored?.id || workflows.value[0].id;
    }
  }

  async function loadGraph(workflowId) {
    if (!workflowId) {
      selectedGraph.value = null;
      return;
    }
    selectedGraph.value = await fetchWorkflowGraph(workflowId);
  }

  async function selectWorkflow(workflowId) {
    selectedWorkflowId.value = workflowId;
    setStoredSelectedWorkflowId(workflowId);
    await loadGraph(workflowId);
  }

  async function create(payload) {
    const ui = useUiStore();
    ui.clearError();
    try {
      const workflow = await createWorkflow(payload);
      workflows.value = await fetchWorkflows();
      selectedWorkflowId.value = workflow.id;
      router.push("/playground");
    } catch (error) {
      ui.setError(String(error.message || error));
    }
  }

  async function update(payload) {
    const ui = useUiStore();
    ui.clearError();
    try {
      const updated = await updateWorkflow(payload.id, payload.data);
      workflows.value = await fetchWorkflows();
      if (selectedWorkflowId.value === updated.id) {
        await loadGraph(updated.id);
      }
    } catch (error) {
      ui.setError(String(error.message || error));
    }
  }

  async function remove(workflowId) {
    const ui = useUiStore();
    ui.clearError();
    try {
      await deleteWorkflow(workflowId);
      workflows.value = await fetchWorkflows();
      if (selectedWorkflowId.value === workflowId) {
        selectedWorkflowId.value = workflows.value[0]?.id || "";
        if (selectedWorkflowId.value) {
          await loadGraph(selectedWorkflowId.value);
        } else {
          selectedGraph.value = null;
        }
      }
    } catch (error) {
      ui.setError(String(error.message || error));
    }
  }

  return {
    workflows,
    templates,
    selectedWorkflowId,
    selectedWorkflow,
    selectedGraph,
    loadAll,
    loadGraph,
    selectWorkflow,
    create,
    update,
    remove,
  };
});

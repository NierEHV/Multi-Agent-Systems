<script setup>
import WorkflowManager from "../components/WorkflowManager.vue";
import { useWorkflowsStore } from "../stores/workflows";
import { useAgentsStore } from "../stores/agents";

const workflowsStore = useWorkflowsStore();
const agentsStore = useAgentsStore();
</script>

<template>
  <WorkflowManager
    :templates="workflowsStore.templates"
    :agents="agentsStore.agents"
    :workflows="workflowsStore.workflows"
    :selected-workflow-id="workflowsStore.selectedWorkflowId"
    @create="workflowsStore.create($event)"
    @update="workflowsStore.update($event)"
    @delete="workflowsStore.remove($event)"
    @select="workflowsStore.selectWorkflow($event)"
  />
</template>

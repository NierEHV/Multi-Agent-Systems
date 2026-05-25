<script setup>
import { computed, inject, ref } from "vue";
import ChatRunner from "../components/ChatRunner.vue";
import GraphViewer from "../components/GraphViewer.vue";
import TraceViewer from "../components/TraceViewer.vue";
import { I18N_KEY } from "../i18n";
import { useChatStore } from "../stores/chat";
import { useWorkflowsStore } from "../stores/workflows";
import { useAgentsStore } from "../stores/agents";

const chat = useChatStore();
const workflowsStore = useWorkflowsStore();
const agentsStore = useAgentsStore();

const i18n = inject(I18N_KEY, null);
const t = i18n?.t || ((key) => key);
const workflowTypeLabel = i18n?.workflowTypeLabel || ((type) => type);
const leftVisible = ref(true);
const rightVisible = ref(true);

const activeNodeId = computed(() => {
  if (chat.replayingTrace) return chat.replayNodeId;
  const trace = chat.lastRun?.trace || [];
  for (let index = trace.length - 1; index >= 0; index -= 1) {
    if (trace[index].payload?.node_id) return trace[index].payload.node_id;
  }
  return "";
});

function onRun(payload) {
  chat.run(payload);
}

function onSelectWorkflow(workflowId) {
  workflowsStore.selectWorkflow(workflowId);
}
</script>

<template>
  <div class="playground-shell">
    <div
      class="playground-grid"
      :style="{
        gridTemplateColumns: [
          leftVisible ? '280px' : '0px',
          '1fr',
          rightVisible ? '280px' : '0px',
        ].join(' ')
      }"
    >
    <aside class="playground-col-left">
      <section class="glass-panel workflow-select-card">
        <label class="field-label">{{ t("workflow.selectWorkflow") }}</label>
        <select
          class="workflow-native-select"
          :value="workflowsStore.selectedWorkflowId"
          @change="onSelectWorkflow($event.target.value)"
        >
          <option v-for="workflow in workflowsStore.workflows" :key="workflow.id" :value="workflow.id">
            {{ workflow.name }} - {{ workflowTypeLabel(workflow.type) }}
          </option>
        </select>
      </section>

      <GraphViewer
        :graph="workflowsStore.selectedGraph"
        :active-node-id="activeNodeId"
        :trace="chat.displayedTrace"
      />
    </aside>

    <section class="playground-col-center">
      <ChatRunner
        :selected-workflow-id="workflowsStore.selectedWorkflowId"
        :selected-workflow="workflowsStore.selectedWorkflow"
        :loading="chat.loading"
        :left-visible="leftVisible"
        :right-visible="rightVisible"
        :messages="chat.chatMessages"
        @run="onRun"
        @clear="chat.clear()"
        @stop="chat.stop()"
        @toggle-left="leftVisible = !leftVisible"
        @toggle-right="rightVisible = !rightVisible"
      />
    </section>

    <aside class="playground-col-right">
      <TraceViewer :trace="chat.displayedTrace" :playing="chat.replayingTrace" />
    </aside>
    </div>
  </div>
</template>

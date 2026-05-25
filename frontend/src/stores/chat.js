import { defineStore } from "pinia";
import { ref } from "vue";
import {
  fetchConversation,
  runWorkflow,
  runWorkflowStream,
} from "../api";
import { useUiStore } from "./ui";
import { useWorkflowsStore } from "./workflows";

const CONVERSATION_KEY = "agent-playground:workflow-conversations";

function readConversationStorage() {
  try {
    const raw = window.localStorage.getItem(CONVERSATION_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function writeConversationStorage(payload) {
  try {
    window.localStorage.setItem(CONVERSATION_KEY, JSON.stringify(payload));
  } catch {
    // ignore storage failures
  }
}

function getStoredConversationId(workflowId) {
  if (!workflowId) return "";
  const store = readConversationStorage();
  const found = store.find((item) => String(item?.workflow_id || "") === workflowId);
  return String(found?.conversation_id || "").trim();
}

function setStoredConversationId(workflowId, conversationId) {
  if (!workflowId) return;
  const store = readConversationStorage().filter(
    (item) => String(item?.workflow_id || "") !== workflowId,
  );
  if (conversationId) {
    store.push({ workflow_id: workflowId, conversation_id: conversationId });
  }
  writeConversationStorage(store);
}

export const useChatStore = defineStore("chat", () => {
  const chatMessages = ref([]);
  const currentConversationId = ref("");
  const lastRun = ref(null);
  const displayedTrace = ref([]);
  const replayNodeId = ref("");
  const replayingTrace = ref(false);
  const replayToken = ref(0);
  const loading = ref(false);
  const activeRunController = ref(null);

  function sleep(ms) {
    return new Promise((resolve) => setTimeout(resolve, ms));
  }

  async function restoreConversation(workflowId) {
    const conversationId = getStoredConversationId(workflowId);
    if (!conversationId) return;
    try {
      const conversation = await fetchConversation(conversationId);
      currentConversationId.value = conversation.id;
      chatMessages.value = (conversation.messages || []).map((msg) => ({
        id: msg.id,
        role: msg.role,
        content: msg.content,
        agentName: msg.agent_name || "",
      }));
    } catch {
      currentConversationId.value = "";
      chatMessages.value = [];
      setStoredConversationId(workflowId, "");
    }
  }

  async function replayTrace(traceEvents) {
    const token = replayToken.value + 1;
    replayToken.value = token;
    displayedTrace.value = [];
    replayNodeId.value = "start";
    replayingTrace.value = true;

    if (!traceEvents?.length) {
      replayingTrace.value = false;
      return true;
    }

    const stepDelay =
      traceEvents.length > 24 ? 85 : traceEvents.length > 14 ? 120 : 160;
    for (const event of traceEvents) {
      if (token !== replayToken.value) return false;
      displayedTrace.value = [...displayedTrace.value, event];
      const nextNode =
        event?.payload?.node_id || event?.payload?.next_node_id || "";
      if (nextNode) replayNodeId.value = nextNode;
      await sleep(stepDelay);
    }

    if (token === replayToken.value) {
      replayingTrace.value = false;
      return true;
    }
    return false;
  }

  async function run(payload) {
    const ui = useUiStore();
    const workflowsStore = useWorkflowsStore();
    ui.clearError();
    loading.value = true;

    if (activeRunController.value) {
      activeRunController.value.abort();
      activeRunController.value = null;
    }

    const token = replayToken.value + 1;
    replayToken.value = token;
    displayedTrace.value = [];
    replayNodeId.value = "start";
    replayingTrace.value = true;

    const controller = new AbortController();
    activeRunController.value = controller;

    const userMessage = {
      id: `user_${Date.now()}`,
      role: "user",
      content: payload.user_input,
    };
    chatMessages.value = [...chatMessages.value, userMessage];

    const runPayload = {
      ...payload,
      conversation_id: currentConversationId.value || undefined,
    };

    let succeeded = false;

    try {
      let streamResult = null;
      let streamError = "";
      let streamTransportFailed = false;

      try {
        await runWorkflowStream(runPayload, {
          signal: controller.signal,
          onTrace: (event) => {
            if (token !== replayToken.value) return;
            displayedTrace.value = [...displayedTrace.value, event];
            const nextNode =
              event?.payload?.node_id || event?.payload?.next_node_id || "";
            if (nextNode) replayNodeId.value = nextNode;
          },
          onFinal: (result) => {
            if (token !== replayToken.value) return;
            streamResult = result;
          },
          onError: (error) => {
            if (token !== replayToken.value) return;
            streamError = error?.message || String(error || "");
          },
        });
      } catch (error) {
        if (error?.name === "AbortError") return;
        streamResult = null;
        streamTransportFailed = true;
      }

      if (token !== replayToken.value) return;

      if (!streamResult) {
        if (streamError && !streamTransportFailed) {
          ui.setError(streamError);
          return;
        }
        const runResult = await runWorkflow(runPayload);
        if (token !== replayToken.value) return;
        lastRun.value = runResult;
        workflowsStore.selectedGraph.value = runResult.graph;
        if (runResult.conversation_id) {
          currentConversationId.value = runResult.conversation_id;
          setStoredConversationId(payload.workflow_id, runResult.conversation_id);
        }
        const finished = await replayTrace(runResult.trace || []);
        if (finished && token === replayToken.value) {
          chatMessages.value = [
            ...chatMessages.value,
            {
              id: `assistant_${Date.now()}`,
              role: "assistant",
              agentName: runResult.artifacts?.route_agent_name || "Assistant",
              content: runResult.assistant_message,
            },
          ];
          succeeded = true;
        }
        return;
      }

      if (streamError) {
        ui.setError(streamError);
      }

      lastRun.value = streamResult;
      workflowsStore.selectedGraph.value = streamResult.graph;
      displayedTrace.value = streamResult.trace || displayedTrace.value;
      if (streamResult.conversation_id) {
        currentConversationId.value = streamResult.conversation_id;
        setStoredConversationId(payload.workflow_id, streamResult.conversation_id);
      }
      chatMessages.value = [
        ...chatMessages.value,
        {
          id: `assistant_${Date.now()}`,
          role: "assistant",
          agentName: streamResult.artifacts?.route_agent_name || "Assistant",
          content: streamResult.assistant_message,
        },
      ];
      succeeded = true;
    } catch (error) {
      if (token === replayToken.value) {
        ui.setError(String(error.message || error));
      }
    } finally {
      if (!succeeded && token === replayToken.value) {
        chatMessages.value = chatMessages.value.filter(
          (m) => m.id !== userMessage.id,
        );
      }
      if (activeRunController.value === controller) {
        activeRunController.value = null;
      }
      if (token === replayToken.value) {
        replayingTrace.value = false;
      }
      loading.value = false;
    }
  }

  function clear() {
    if (activeRunController.value) {
      activeRunController.value.abort();
      activeRunController.value = null;
    }
    lastRun.value = null;
    chatMessages.value = [];
    const workflowsStore = useWorkflowsStore();
    if (workflowsStore.selectedWorkflowId.value) {
      setStoredConversationId(workflowsStore.selectedWorkflowId.value, "");
    }
    currentConversationId.value = "";
    displayedTrace.value = [];
    replayNodeId.value = "";
    replayingTrace.value = false;
    replayToken.value += 1;
  }

  function stop() {
    if (activeRunController.value) {
      activeRunController.value.abort();
      activeRunController.value = null;
    }
    replayingTrace.value = false;
    loading.value = false;
  }

  return {
    chatMessages,
    currentConversationId,
    lastRun,
    displayedTrace,
    replayNodeId,
    replayingTrace,
    loading,
    activeRunController,
    restoreConversation,
    replayTrace,
    run,
    clear,
    stop,
  };
});

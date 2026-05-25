import { defineStore } from "pinia";
import { ref } from "vue";
import {
  createMcpServer,
  deleteMcpServer,
  fetchMcpServers,
  updateMcpServer,
} from "../api";
import { useUiStore } from "./ui";

export const useMcpServersStore = defineStore("mcpServers", () => {
  const mcpServers = ref([]);

  async function load() {
    mcpServers.value = await fetchMcpServers();
  }

  async function create(payload) {
    const ui = useUiStore();
    ui.clearError();
    try {
      const created = await createMcpServer(payload);
      try {
        mcpServers.value = await fetchMcpServers();
      } catch {
        const current = mcpServers.value.filter((s) => s.id !== created.id);
        mcpServers.value = [created, ...current];
      }
    } catch (error) {
      ui.setError(String(error.message || error));
    }
  }

  async function update(payload) {
    const ui = useUiStore();
    ui.clearError();
    try {
      const updated = await updateMcpServer(payload.id, payload.data);
      try {
        mcpServers.value = await fetchMcpServers();
      } catch {
        const current = mcpServers.value.filter((s) => s.id !== payload.id);
        mcpServers.value = [updated, ...current];
      }
    } catch (error) {
      ui.setError(String(error.message || error));
    }
  }

  async function remove(serverId) {
    const ui = useUiStore();
    ui.clearError();
    try {
      await deleteMcpServer(serverId);
      mcpServers.value = await fetchMcpServers();
    } catch (error) {
      ui.setError(String(error.message || error));
    }
  }

  return { mcpServers, load, create, update, remove };
});

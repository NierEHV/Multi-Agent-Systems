import { defineStore } from "pinia";
import { ref } from "vue";

export const useUiStore = defineStore("ui", () => {
  const sidebarCollapsed = ref(false);
  const errorMessage = ref("");
  const theme = ref(
    document.documentElement.getAttribute("data-theme") || "light",
  );

  function toggleSidebar() {
    sidebarCollapsed.value = !sidebarCollapsed.value;
  }

  function toggleTheme() {
    theme.value = theme.value === "light" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", theme.value);
    localStorage.setItem("mas-theme", theme.value);
  }

  function setError(message) {
    errorMessage.value = message;
  }

  function clearError() {
    errorMessage.value = "";
  }

  return {
    sidebarCollapsed,
    errorMessage,
    theme,
    toggleSidebar,
    toggleTheme,
    setError,
    clearError,
  };
});

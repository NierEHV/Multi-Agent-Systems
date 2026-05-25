import { defineStore } from "pinia";
import { ref } from "vue";
import { fetchAppSettings, fetchSkills, updateAppSettings } from "../api";
import { useUiStore } from "./ui";
import { useSkillsStore } from "./skills";

export const useSettingsStore = defineStore("settings", () => {
  const appSettings = ref(null);
  const savingSettings = ref(false);

  async function load() {
    appSettings.value = await fetchAppSettings();
  }

  async function save(payload) {
    const ui = useUiStore();
    ui.clearError();
    if (savingSettings.value) return;
    savingSettings.value = true;
    try {
      appSettings.value = await updateAppSettings(payload);
      const skillsStore = useSkillsStore();
      skillsStore.skills.value = await fetchSkills();
    } catch (error) {
      ui.setError(String(error.message || error));
    } finally {
      savingSettings.value = false;
    }
  }

  return { appSettings, savingSettings, load, save };
});

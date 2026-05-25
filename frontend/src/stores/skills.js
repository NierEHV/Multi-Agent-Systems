import { defineStore } from "pinia";
import { ref } from "vue";
import { createSkill, deleteSkill, fetchSkills } from "../api";
import { useUiStore } from "./ui";

export const useSkillsStore = defineStore("skills", () => {
  const skills = ref([]);

  async function load() {
    skills.value = await fetchSkills();
  }

  async function create(payload) {
    const ui = useUiStore();
    ui.clearError();
    try {
      await createSkill(payload);
      skills.value = await fetchSkills();
    } catch (error) {
      ui.setError(String(error.message || error));
    }
  }

  async function remove(skillId) {
    const ui = useUiStore();
    ui.clearError();
    try {
      await deleteSkill(skillId);
      skills.value = await fetchSkills();
    } catch (error) {
      ui.setError(String(error.message || error));
    }
  }

  return { skills, load, create, remove };
});

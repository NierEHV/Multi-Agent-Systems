import { createApp } from "vue";
import App from "./App.vue";
import "./style.css";

// Initialize theme from localStorage
(function () {
  const saved = localStorage.getItem("mas-theme") || "light";
  document.documentElement.setAttribute("data-theme", saved);
})();

createApp(App).mount("#app");

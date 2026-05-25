import { createApp } from "vue";
import { createPinia } from "pinia";
import App from "./App.vue";
import router from "./router";
import "./style.css";

// Initialize theme from localStorage
(function () {
  const saved = localStorage.getItem("mas-theme") || "light";
  document.documentElement.setAttribute("data-theme", saved);
})();

const app = createApp(App);
app.use(createPinia());
app.use(router);
app.mount("#app");

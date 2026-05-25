<script setup>
import { computed, inject } from "vue";
import {
  ArrowLeftRight,
  GitBranch,
  GitMerge,
  MessageCircle,
  Network,
  Users,
  Workflow,
} from "lucide-vue-next";
import { I18N_KEY } from "../i18n";
import { useWorkflowsStore } from "../stores/workflows";

const workflowsStore = useWorkflowsStore();
const i18n = inject(I18N_KEY, null);
const t = i18n?.t || ((key) => key);
const workflowTypeLabel = i18n?.workflowTypeLabel || ((type) => type);
const workflowTypeDesc = i18n?.workflowTypeDesc || ((_type, fallback) => fallback || _type);

const patterns = computed(() =>
  workflowsStore.templates.map((template) => ({
    ...template,
    i18nLabel: workflowTypeLabel(template.type),
    i18nDesc: workflowTypeDesc(template.type, template.description),
  })),
);

function patternIcon(type) {
  const map = {
    router_specialists: GitBranch,
    planner_executor: GitMerge,
    supervisor_dynamic: Network,
    single_agent_chat: MessageCircle,
    peer_handoff: ArrowLeftRight,
  };
  return map[type] || Workflow;
}

function patternUseCase(type) {
  const key = `overview.pattern_${type}_usecase`;
  const translated = t(key);
  return translated !== key ? translated : "";
}

function patternTopology(type) {
  const nodes = {
    router_specialists: [
      { x: 50, y: 300, label: "START", kind: "system" },
      { x: 170, y: 300, label: "R", kind: "router" },
      { x: 290, y: 200, label: "A1", kind: "agent" },
      { x: 290, y: 300, label: "A2", kind: "agent" },
      { x: 290, y: 400, label: "A3", kind: "agent" },
      { x: 440, y: 300, label: "F", kind: "finalize" },
      { x: 560, y: 300, label: "END", kind: "system" },
    ],
    planner_executor: [
      { x: 50, y: 180, label: "START", kind: "system" },
      { x: 160, y: 180, label: "Plan", kind: "logic" },
      { x: 270, y: 120, label: "Val", kind: "logic" },
      { x: 270, y: 240, label: "Disp", kind: "logic" },
      { x: 380, y: 80, label: "W1", kind: "agent" },
      { x: 380, y: 180, label: "W2", kind: "agent" },
      { x: 380, y: 280, label: "W3", kind: "agent" },
      { x: 490, y: 180, label: "Synth", kind: "finalize" },
      { x: 600, y: 180, label: "END", kind: "system" },
    ],
    supervisor_dynamic: [
      { x: 50, y: 220, label: "START", kind: "system" },
      { x: 160, y: 220, label: "Sup", kind: "router" },
      { x: 280, y: 120, label: "A1", kind: "agent" },
      { x: 280, y: 220, label: "A2", kind: "agent" },
      { x: 280, y: 320, label: "A3", kind: "agent" },
      { x: 400, y: 220, label: "Rev", kind: "logic" },
      { x: 520, y: 220, label: "F", kind: "finalize" },
      { x: 630, y: 220, label: "END", kind: "system" },
    ],
    single_agent_chat: [
      { x: 80, y: 220, label: "START", kind: "system" },
      { x: 250, y: 220, label: "AGENT", kind: "agent" },
      { x: 420, y: 220, label: "F", kind: "finalize" },
      { x: 590, y: 220, label: "END", kind: "system" },
    ],
    peer_handoff: [
      { x: 50, y: 220, label: "START", kind: "system" },
      { x: 180, y: 220, label: "R", kind: "router" },
      { x: 330, y: 160, label: "", kind: "group_start" },
      { x: 330, y: 280, label: "", kind: "group_end" },
      { x: 480, y: 220, label: "F", kind: "finalize" },
      { x: 610, y: 220, label: "END", kind: "system" },
    ],
  };
  return nodes[type] || [];
}

function nodeClass(kind) {
  return `tp-${kind}`;
}

const topologyEdges = {
  router_specialists: [
    [0, 1], [1, 2], [1, 3], [1, 4], [2, 5], [3, 5], [4, 5], [5, 6],
  ],
  planner_executor: [
    [0, 1], [1, 2], [2, 3], [3, 4], [3, 5], [3, 6], [4, 7], [5, 7], [6, 7], [7, 8],
  ],
  supervisor_dynamic: [
    [0, 1], [1, 2], [1, 3], [1, 4], [2, 5], [3, 5], [4, 5], [5, 1], [5, 6], [6, 7],
  ],
  single_agent_chat: [
    [0, 1], [1, 2], [2, 3],
  ],
  peer_handoff: [
    [0, 1], [1, 2], [3, 4], [4, 5],
  ],
};
</script>

<template>
  <section class="page-stack patterns-page">
    <div class="manager-topbar">
      <div>
        <h2>{{ t("nav.patterns") }}</h2>
        <p>{{ t("overview.patternsDesc") }}</p>
      </div>
    </div>

    <div class="patterns-grid">
      <article
        v-for="pattern in patterns"
        :key="pattern.type"
        class="glass-panel pattern-showcase-card"
      >
        <div class="pattern-card-header">
          <div class="pattern-icon-wrap">
            <component :is="patternIcon(pattern.type)" :size="24" />
          </div>
          <div>
            <h3>{{ pattern.i18nLabel }}</h3>
            <p class="pattern-type-tag">{{ pattern.type }}</p>
          </div>
          <span class="chip chip-blue pattern-agent-count">
            <Users :size="12" />
            {{ pattern.required_agent_count }}+ agents
          </span>
        </div>

        <p class="pattern-desc">{{ pattern.i18nDesc }}</p>

        <div v-if="patternUseCase(pattern.type)" class="pattern-usecase">
          <strong>{{ t("overview.patternUseCase") }}:</strong>
          {{ patternUseCase(pattern.type) }}
        </div>

        <div class="pattern-topology">
          <svg
            class="pattern-topology-svg"
            viewBox="0 0 660 450"
            preserveAspectRatio="xMidYMid meet"
          >
            <template v-if="pattern.type === 'peer_handoff'">
              <rect
                x="280" y="130" width="240" height="180" rx="12"
                fill="none" stroke="var(--color-border, #64748b)" stroke-width="2" stroke-dasharray="6 3"
              />
              <text x="400" y="155" text-anchor="middle" fill="var(--color-muted, #94a3b8)" font-size="11">
                {{ t("graph.peerMesh") }}
              </text>
              <text x="400" y="290" text-anchor="middle" fill="var(--color-muted, #94a3b8)" font-size="10">
                {{ t("graph.peerMeshDesc") }}
              </text>
            </template>

            <line
              v-for="(edge, ei) in (topologyEdges[pattern.type] || [])"
              :key="`e_${ei}`"
              :x1="patternTopology(pattern.type)[edge[0]].x"
              :y1="patternTopology(pattern.type)[edge[0]].y"
              :x2="patternTopology(pattern.type)[edge[1]].x"
              :y2="patternTopology(pattern.type)[edge[1]].y"
              stroke="var(--color-border, #64748b)"
              stroke-width="2"
              :marker-end="'url(#arrowhead_' + pattern.type + ')'"
            />

            <defs>
              <marker
                :id="'arrowhead_' + pattern.type"
                viewBox="0 0 10 10"
                refX="8" refY="5"
                markerWidth="6" markerHeight="6"
                orient="auto"
              >
                <path d="M 0 0 L 10 5 L 0 10 z" fill="var(--color-muted, #94a3b8)" />
              </marker>
            </defs>

            <g
              v-for="(node, ni) in patternTopology(pattern.type)"
              :key="`n_${ni}`"
              :transform="`translate(${node.x}, ${node.y})`"
            >
              <circle
                v-if="node.kind !== 'group_start' && node.kind !== 'group_end'"
                r="22"
                :class="nodeClass(node.kind)"
                fill="var(--color-surface, #1e293b)"
                stroke-width="2.5"
              />
              <text
                v-if="node.label"
                text-anchor="middle"
                dy="4"
                fill="var(--color-text, #e2e8f0)"
                font-size="11"
                font-weight="600"
              >
                {{ node.label }}
              </text>
            </g>
          </svg>
        </div>
      </article>
    </div>
  </section>
</template>

<style scoped>
.patterns-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(380px, 1fr));
  gap: 1.25rem;
  margin-top: 0.5rem;
}

.pattern-showcase-card {
  padding: 1.5rem;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.pattern-card-header {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.pattern-icon-wrap {
  width: 44px;
  height: 44px;
  border-radius: 10px;
  background: var(--color-accent-muted, rgba(99, 102, 241, 0.12));
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--color-accent, #818cf8);
  flex-shrink: 0;
}

.pattern-card-header h3 {
  font-size: 1.05rem;
  margin: 0;
}

.pattern-type-tag {
  font-size: 0.72rem;
  color: var(--color-muted, #94a3b8);
  margin: 2px 0 0;
  font-family: monospace;
}

.pattern-agent-count {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 0.75rem;
}

.pattern-desc {
  font-size: 0.875rem;
  color: var(--color-text-secondary, #cbd5e1);
  line-height: 1.55;
  margin: 0;
}

.pattern-usecase {
  font-size: 0.8rem;
  padding: 0.5rem 0.75rem;
  border-radius: 6px;
  background: var(--color-surface-raised, rgba(255,255,255,0.04));
  color: var(--color-text-secondary, #94a3b8);
  line-height: 1.45;
}

.pattern-usecase strong {
  color: var(--color-accent, #818cf8);
}

.pattern-topology {
  margin-top: 0.25rem;
}

.pattern-topology-svg {
  width: 100%;
  height: 240px;
  border-radius: 10px;
  background: var(--color-surface-raised, rgba(255,255,255,0.03));
}

.tp-system { stroke: var(--color-muted, #64748b); }
.tp-router { stroke: var(--color-accent, #818cf8); }
.tp-logic { stroke: #f59e0b; }
.tp-agent { stroke: #10b981; }
.tp-finalize { stroke: #ec4899; }
</style>

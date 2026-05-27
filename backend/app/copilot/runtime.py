"""Omics Copilot runtime — connects planning, tools, and LLM reasoning."""
import json
from typing import Optional, AsyncGenerator
from .planner import OmicsPlanner, AnalysisPlan, AnalysisStep
from .registry import CopilotToolRegistry


class CopilotRuntime:
    """Main copilot runtime: NL question -> plan -> execute -> explain."""

    MAX_STEPS = 20

    def __init__(self, tool_registry: CopilotToolRegistry,
                 openai_client=None, model: str = "deepseek-chat"):
        self.registry = tool_registry
        self.planner = OmicsPlanner()
        self.client = openai_client
        self.model = model
        self._session_context: dict = {}

    async def run(self, question: str) -> AsyncGenerator[str, None]:
        """Execute a natural language omics question. Yields SSE events."""
        plan = self.planner.plan(question, self._session_context)
        yield self._sse("plan", {
            "steps": [s.tool for s in plan.steps],
            "explanation": plan.explanation or f"Executing {len(plan.steps)} steps",
        })

        results = []
        for i, step in enumerate(plan.steps):
            yield self._sse("step_start", {
                "step": i + 1, "total": len(plan.steps),
                "tool": step.tool, "desc": step.description,
            })
            try:
                resolved_args = self._resolve_args(step.args)
                result = self.registry.execute(step.tool, **resolved_args)
                results.append({"step": step.tool, "result": result})
                self._session_context[f"step_{i}_result"] = result
                yield self._sse("step_result", {
                    "step": i + 1, "result": self._serialize(result),
                })
            except Exception as exc:
                yield self._sse("step_error", {
                    "step": i + 1, "error": str(exc),
                })

        if self.client and results:
            try:
                summary = await self._summarize(question, results)
                yield self._sse("summary", {"text": summary})
            except Exception:
                pass

        yield self._sse("complete", {
            "total_steps": len(plan.steps), "completed": len(results),
        })

    async def _summarize(self, question: str, results: list) -> str:
        prompt = (
            f"You are an omics bioinformatics assistant. Synthesize the "
            f"following analysis results into a concise biological "
            f"interpretation (3-5 sentences).\n\n"
            f"Question: {question}\n\n"
            f"Results: {json.dumps(results, default=str)[:4000]}\n\n"
            f"Provide a clear biological interpretation in the same "
            f"language as the question."
        )
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=500,
        )
        return resp.choices[0].message.content

    def _sse(self, event: str, data: dict) -> str:
        return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"

    def _serialize(self, obj) -> dict:
        if hasattr(obj, 'to_dict'):
            return obj.to_dict()
        if isinstance(obj, dict):
            return {k: self._serialize(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)):
            return [self._serialize(v) for v in obj]
        return str(obj)[:500]

    def _resolve_args(self, args: dict) -> dict:
        resolved = {}
        for k, v in args.items():
            if isinstance(v, str) and v.startswith("{{") and v.endswith("}}"):
                key = v[2:-2]
                resolved[k] = self._session_context.get(key, v)
            else:
                resolved[k] = v
        return resolved

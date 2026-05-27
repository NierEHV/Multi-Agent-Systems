"""Omics Copilot Planner — NL intent to multi-step analysis workflow."""
from dataclasses import dataclass, field


@dataclass
class AnalysisStep:
    tool: str
    args: dict
    description: str


@dataclass
class AnalysisPlan:
    question: str
    steps: list = field(default_factory=list)
    explanation: str = ""


class OmicsPlanner:
    """Rule-based + LLM hybrid planning for omics analysis workflows."""

    INTENT_PATTERNS = {
        "bulk_de": ["差异表达", "differential expression", "差异基因", "DEG",
                     "upregulated", "downregulated"],
        "scrna_cluster": ["单细胞", "single cell", "scRNA", "聚类", "cluster",
                          "cell type", "细胞类型"],
        "tcr_diversity": ["TCR", "BCR", "免疫组库", "克隆", "克隆型",
                          "repertoire", "clonotype"],
        "spatial_niche": ["空间", "spatial", "visium", "空间转录组", "微环境",
                          "niche"],
        "immune_score": ["免疫浸润", "immune infiltration", "免疫评分",
                         "immune score"],
        "integrated": ["多组学", "multi-omics", "整合", "integrate", "综合"],
    }

    def plan(self, question: str, available_data: dict = None) -> AnalysisPlan:
        """Generate analysis plan from natural language question."""
        plan = AnalysisPlan(question=question)
        intents = self._detect_intents(question)

        for intent in intents:
            if intent == "bulk_de":
                plan.steps.extend([
                    AnalysisStep("omics_bulk_import", {"path": "{{data_path}}"},
                                 "Load count matrix"),
                    AnalysisStep("omics_bulk_de",
                                 {"input": "{{data_path}}", "design": "{{design}}",
                                  "contrast": "{{contrast}}"},
                                 "Run differential expression"),
                    AnalysisStep("omics_bulk_enrich",
                                 {"de_results_path": "{{de_output}}",
                                  "gene_sets": "GO"},
                                 "Gene set enrichment"),
                ])
            elif intent == "scrna_cluster":
                plan.steps.append(
                    AnalysisStep("omics_pipeline_run", {"input": "{{data_path}}"},
                                 "Run scRNA-seq pipeline: QC to markers")
                )
            elif intent == "tcr_diversity":
                plan.steps.extend([
                    AnalysisStep("omics_tcr_load", {"path": "{{tcr_path}}"},
                                 "Load TCR data"),
                    AnalysisStep("omics_tcr_clonotypes",
                                 {"input": "{{tcr_path}}"},
                                 "Define clonotypes"),
                    AnalysisStep("omics_tcr_diversity",
                                 {"input": "{{tcr_path}}"},
                                 "Compute diversity metrics"),
                ])
            elif intent == "spatial_niche":
                plan.steps.extend([
                    AnalysisStep("omics_spatial_import",
                                 {"path": "{{spatial_path}}"},
                                 "Load spatial data"),
                    AnalysisStep("omics_spatial_cluster",
                                 {"input": "{{spatial_path}}"},
                                 "Spatial clustering"),
                    AnalysisStep("omics_spatial_niche",
                                 {"input": "{{spatial_path}}"},
                                 "Niche analysis"),
                ])
            elif intent == "immune_score":
                plan.steps.append(
                    AnalysisStep("omics_score_immune",
                                 {"input": "{{scrna_path}}"},
                                 "Compute immune infiltration score")
                )
            elif intent == "integrated":
                plan.steps.append(
                    AnalysisStep("omics_score_integrated",
                                 {"data": "{{all_scores}}"},
                                 "Compute integrated multi-omics health score")
                )

        if not plan.steps:
            plan.steps.append(
                AnalysisStep("omics_ask_question", {"question": question},
                             "Clarify analysis intent")
            )
            plan.explanation = (
                "Could not determine specific analysis from question. "
                "Suggesting intent clarification."
            )

        return plan

    def _detect_intents(self, question: str) -> list:
        question_lower = question.lower()
        intents = []
        for intent, keywords in self.INTENT_PATTERNS.items():
            if any(kw.lower() in question_lower for kw in keywords):
                intents.append(intent)
        return intents or ["scrna_cluster"]

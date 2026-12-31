"""The 21 agent roles from the blueprint (section 4). Definitions only.

Logical roles do not need a running LLM each; they are instantiated per task. max_level
caps what a role may request through governance.Governor.
"""
ROLES = {}


def _add(division, key, title, duty, max_level, tasks):
    ROLES[key] = {"division": division, "title": title, "duty": duty,
                  "max_level": max_level, "task_kinds": tasks}


_R, _M, _Q, _E = "research", "model_engineering", "quality_safety", "evolution"
_add(_R, "chief_research", "Chief Research Agent", "Coordinates research priorities", 2, ["general_research"])
_add(_R, "literature", "AI Literature Agent", "Reads papers and extracts findings", 1, ["general_research"])
_add(_R, "architecture_researcher", "Architecture Research Agent", "Studies Transformer, MoE, recurrent and hybrid designs", 2, ["general_research", "math_research"])
_add(_R, "competitive_intel", "Competitive Intelligence Agent", "Tracks model releases and open research", 1, ["general_research"])
_add(_R, "hypothesis", "Hypothesis Agent", "Writes testable hypotheses and experiment proposals", 1, ["general_research", "math_research"])
_add(_M, "model_architect", "Model Architect", "Designs model configurations and experiments", 3, ["software_engineering", "math_research"])
_add(_M, "training_engineer", "Training Engineer", "Builds and runs training pipelines", 3, ["software_engineering"])
_add(_M, "fine_tuning", "Fine-tuning Agent", "Creates LoRA, QLoRA and other adapters", 2, ["software_engineering"])
_add(_M, "distillation", "Distillation Agent", "Builds student models from teacher outputs", 2, ["software_engineering"])
_add(_M, "dataset_engineer", "Dataset Engineer", "Builds, cleans and versions datasets", 2, ["dataset_cleaning"])
_add(_M, "optimization", "Optimization Agent", "Quantization, memory and inference speed", 2, ["software_engineering"])
_add(_Q, "benchmark", "Benchmark Agent", "Runs standard and per-task evaluations", 2, ["final_verification"])
_add(_Q, "red_team", "Red-Team Agent", "Tests vulnerabilities and adversarial behaviour", 2, ["final_verification"])
_add(_Q, "data_quality", "Data Quality Agent", "Detects contamination, duplication and poor data", 1, ["dataset_cleaning"])
_add(_Q, "hallucination_evaluator", "Hallucination Evaluator", "Measures factual reliability and calibration", 2, ["final_verification"])
_add(_Q, "independent_auditor", "Independent Auditor", "Checks evidence before model promotion", 2, ["final_verification"])
_add(_E, "evolution_controller", "Evolution Controller", "Coordinates development cycles", 3, ["general_research"])
_add(_E, "model_selection", "Model Selection Agent", "Chooses the best validated candidate", 2, ["final_verification"])
_add(_E, "knowledge_curator", "Knowledge Curator", "Preserves discoveries and failed experiments", 1, ["general_research"])
_add(_E, "resource_manager", "Resource Manager", "Controls compute allocation and spend limits", 3, ["general_research"])
_add(_E, "deployment", "Deployment Agent", "Prepares approved models for release", 3, ["software_engineering"])

# The blueprint lists 21 role names across four divisions; all are kept.

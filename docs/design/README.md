
# Pokemon Agent — Final Design Folder

This folder contains the latest approved planning and specification documents for the Pokemon Blue autonomous agent project.

## Authoritative document set

The following versions are the current authoritative planning documents:

- Stage 00 — Project Charter & Research Specification
- Stage 01 — Requirements & Autonomy
- Stage 02 — Runtime & Tools
- Stage 03 v1.2 — Environment & Perception
- Stage 04 — Controller & Feedback
- Stage 05 v0.2 — Agent, Planning & Memory
- Stage 06 v1.1 — Gameplay Capabilities & Skills
- Stage 07 v1.1 — Evaluation & Feasibility
- Stage 08 v1.1 — Master Technical Specification
- Stage 09 v1.1 — Implementation Guide & Engineering Workflow

## Intended use

- Use **Stage 08 Master Technical Specification** as the main architectural reference.
- Use **Stage 09 Implementation Guide** as the execution and milestone plan for development agents.
- Use the earlier stage documents when additional rationale, requirement traceability, or design context is needed.

## Notes

- The project is intended to start from scratch rather than reusing the prior code implementation.
- The approved observation policy includes read-only map ID and player coordinates, and on-demand read-only player resources (party, bag, money), while keeping semantic place knowledge and learned routes in Agent memory.
- No model training or fine-tuning is in scope. The harness should support interchangeable finished models.

## Folder contents

### Stage_00_Project_Charter_and_Research_Spec
- STAGE_00_PROJECT_CHARTER_AND_RESEARCH_SPEC.md
- STAGE_00_EXECUTIVE_SUMMARY.md

### Stage_01_Requirements_and_Autonomy
- STAGE_01_REQUIREMENTS_AND_AUTONOMY_SPEC.md
- STAGE_01_DECISION_SUMMARY.md

### Stage_02_Runtime_and_Tools
- STAGE_02_RUNTIME_AND_TOOLS_SPEC.md
- STAGE_02_DECISION_SUMMARY.md

### Stage_03_Environment_and_Perception_v1_2
- STAGE_03_ENVIRONMENT_AND_PERCEPTION_SPEC.md
- STAGE_03_DECISION_SUMMARY.md
- STAGE_03_REVISION_NOTES.md

### Stage_04_Controller_and_Feedback
- STAGE_04_CONTROLLER_AND_FEEDBACK_SPEC.md
- STAGE_04_DECISION_SUMMARY.md

### Stage_05_Agent_Planning_and_Memory_v0_2
- STAGE_05_AGENT_PLANNING_AND_MEMORY_SPEC.md
- STAGE_05_DISCUSSION_SUMMARY.md

### Stage_06_Gameplay_Capabilities_and_Skills_v1_1
- STAGE_06_GAMEPLAY_CAPABILITIES_AND_SKILLS_SPEC.md
- STAGE_06_DECISION_SUMMARY.md
- STAGE_06_REVISION_NOTES.md

### Stage_07_Evaluation_and_Feasibility_v1_1
- STAGE_07_EVALUATION_AND_FEASIBILITY_SPEC.md
- STAGE_07_DECISION_SUMMARY.md
- REVISION_NOTES.md

### Stage_08_Master_Technical_Spec_v1_1
- MASTER_TECHNICAL_SPEC.md
- STAGE_08_DECISION_SUMMARY.md
- STAGE_08_INTEGRATION_NOTES.md
- REVISION_NOTES.md

### Stage_09_Implementation_Guide_v1_1
- IMPLEMENTATION_GUIDE.md
- STAGE_09_DECISION_SUMMARY.md
- MILESTONE_00_BOOTSTRAP_DRAFT.md
- MILESTONE_HANDOFF_TEMPLATE.md
- STAGE_09_REVIEW_NOTES.md
- REVISION_NOTES.md
- README.md

## Coverage review

See `MILESTONE_COVERAGE_AUDIT.md` for M00–M10 crosswalk, verification references and the minor count corrections applied to the packaged Stage 08/09 copies. No architectural or milestone changes were made.

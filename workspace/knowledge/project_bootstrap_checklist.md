# Project Bootstrap Checklist (Canonical)

> Canonical checklist for starting a new project under `workspace/projects/{project_name}`.

## 0) Quick Start (Minimum Viable Bootstrap)
- [ ] Create `workspace/projects/{project_name}/README.md`
- [ ] Create `workspace/projects/{project_name}/bible.md` (design doc / world bible)
- [ ] Create `workspace/projects/{project_name}/pdca/` and add the first PDCA log: `YYYY-MM-DD_pdca.md`
- [ ] Create `workspace/projects/{project_name}/docs/` (optional)
- [ ] Create `workspace/projects/{project_name}/assets/` (optional)
- [ ] Update `workspace/state.json` (`active_project`, `current_goal`, `pdca_stage`)

## 1) Research & Setup
- [ ] Scan `workspace/knowledge/` for reusable patterns, templates, and constraints
- [ ] Scan `workspace/projects/` for similar projects to reuse structure
- [ ] Identify stakeholders/users and success criteria
- [ ] Record assumptions and open questions in `bible.md`

## 2) World Building (Bible)
- [ ] Define the purpose and scope
- [ ] Define constraints (tools, data, time, security)
- [ ] Define architecture / components (if software)
- [ ] Define conventions (naming, directories, formatting)
- [ ] Define definitions (glossary)

## 3) Outlining
- [ ] Create `chapter_outline.md` or `task_outline.md`
- [ ] Break into milestones and acceptance criteria
- [ ] Identify dependencies and risks
- [ ] Identify acceptance criteria for each milestone

## 4) Drafting / Execution
- [ ] Implement in small increments
- [ ] Log decisions in PDCA
- [ ] Validate outputs (tests, lint, review)

## 5) Check & Act
- [ ] Verify deliverables meet acceptance criteria
- [ ] Capture lessons learned
- [ ] Promote reusable assets to `workspace/knowledge/`
- [ ] Update conventions if needed

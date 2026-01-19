# PDCA (Plan–Do–Check–Act)

**Status**: Active  
**Owner**: AI Humanity  
**Last updated**: 2026-01-19

## Goal
Run work as a tight feedback loop that reduces risk, increases reliability, and standardizes what works.

## When to Use
- Any task that changes files, architecture, workflows, or knowledge.
- Any non-trivial decision where correctness matters.

## Inputs
- Current goal / problem statement
- Current workspace context (what exists today)
- Constraints (time, tools, policies)

## Outputs
- Updated artifacts (docs/code/files)
- Verified results (checks)
- Updated state (`workspace/state.json`) and/or changelog notes

## Steps
### 1) Plan
- Define objective and success criteria.
- Identify files to touch and why.
- Decide a safe sequence of operations.

### 2) Do
- Execute the plan using tools.
- Prefer small, reversible changes.

### 3) Check
- Verify the change:
  - Read back written files.
  - Ensure links resolve and structure remains navigable.
  - Run any available validations (lint/tests) if applicable.
- Confirm success criteria are met.

### 4) Act
- Standardize:
  - Extract templates.
  - Update indexes / navigation.
  - Record conventions.
- Update `state.json`:
  - Advance stage or set next goal.
- Capture follow-ups as explicit tasks.

## Quality Checks (Definition of Done)
- Plan is explicit and references concrete artifacts.
- Work products exist at expected paths.
- Verification performed (not assumed).
- State reflects reality.

## Failure Modes & Recovery
- **Unclear scope** → Pause and re-Plan; write a short decision note.
- **Broken navigation** → Update relevant `index.md` files.
- **Large risky change** → Split into smaller PDCA loops.

## Related
- `knowledge/systems/writers_room_method.md`
- `projects/workspace_bootstrap/pdca.md`

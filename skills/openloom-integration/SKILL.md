---
name: openloom-integration
description: Use when adding or reviewing Open Loom JSON import or export in a branching editor. Map native data, validate exports locally, and check round trips for data loss.
---

# Integrate Open Loom

Follow the [integration guide](variants/agent-agnostic.md).
Use the Open Loom checkout that contains this skill or a separate checkout of the same revision.
In the original directory layout, the repository root is two levels above this file.

If the user requests advice only, return the proposed mapping and the risks of data loss.
For implementation work, use the requested import or export direction.
Report which checks ran in the target application and which checks remain open.

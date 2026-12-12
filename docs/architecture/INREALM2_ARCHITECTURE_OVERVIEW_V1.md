# InRealm2 Architecture Overview

**Document ID:** IR2-ARCH-000  
**Version:** 1.0  
**Status:** Draft baseline  
**Date:** 2026-12-10

## 1. Project definition

InRealm2 is a simplified Viewer/Runtime implementation of the original InRealm direction. It is not a new platform architecture and does not replace the original InRealm backend design.

The existing Second Life Viewer remains the Viewer foundation. InRealm2 adds a small mode controller and InRealm-specific Terrain/Water integration while reusing the existing SL Viewer systems for everything else.

## 2. Product modes

### Second Life Mode

Second Life Mode preserves normal SL Viewer operation and existing SL functionality, including Viewer Core, camera, UI, input, Avatar, Inventory, animation, audio, environment, SL terrain, SL objects, and SL networking.

### InRealm Mode

InRealm Mode loads an authorized InRealm Scene and renders its independent Terrain and Water through the existing SL Viewer rendering infrastructure.

The Viewer continues to reuse SL camera, UI, input framework, audio, environment, and general rendering facilities. InRealm-specific rendering additions are limited to Terrain and Water adapters. Other existing SL systems are not reimplemented.

The name **Hybrid Mode** is retired from product-facing UI and documentation. Historical code identifiers may remain temporarily for compatibility and are renamed only through reviewed, testable changes.

## 3. Backend continuity

The original `inrealm` repository is the backend architecture baseline:
- Go modular monolith.
- PostgreSQL durable system of record.
- Existing identity, authorization, ownership, world/scene, asset, session, presence, runtime, event, WebSocket, persistence and recovery modules.
- Existing versioned API and World Runtime contracts.

InRealm2 must not establish a competing backend or duplicate domain ownership. The existing Python/FastAPI + SQLite implementation in the current InRealm2 repository must be audited and migrated/reconciled against the canonical InRealm backend before retirement. No functionality may be silently discarded.

## 4. Avatar spatial isolation

Current phase:
- SL Avatar remains fully owned by the SL Viewer and SL Simulator.
- SL Avatar uses only SL native world coordinates.
- InRealm Scene does not allocate or maintain SL Avatar activity coordinates.
- No InRealm locomotion, Avatar physics body, Avatar animation runtime, Avatar transform replication, or SL asset transfer is introduced in this phase.
- Scene loading, mode switching, Terrain and Water rendering must not modify SL Agent state or SL movement packets.

Future objective:
- Develop a separately scoped **SL–InRealm Compatible Avatar** layer.
- Future compatibility must respect SL asset permissions and preserve independent SL/InRealm coordinate, physics and runtime rules.
- This future objective does not authorize Avatar activity in the current InRealm2 milestone.

## 5. Terrain and Water

Each InRealm Scene may contain multiple independent Terrain layers. Each layer has its own reference elevation, vertical editing range and optional water configuration.

Water visibility is derived from the relationship between terrain height and the configured water surface. Terrain above the water surface is dry. Water within land boundaries is treated as inland water (rivers/lakes); water surrounding land is treated as ocean.

The backend owns authoritative data and versions. The Viewer consumes versioned data and invalidates local render/derived caches when versions change.

## 6. Repository responsibilities

- `inrealm`: canonical backend and World Runtime implementation; authoritative APIs, persistence, permissions, synchronization and recovery.
- `inrealm2`: simplified product integration and migration/packaging workspace; must preserve the original backend architecture and avoid a competing backend.
- `sl-hybrid-viewer`: native SL Viewer integration, InRealm Mode controller, Terrain/Water render adapters and Viewer-side API client.

Cross-repository interfaces must be versioned and reviewed before implementation branches diverge.

## 7. Parallel workstreams

1. Viewer: InRealm Mode switching, Scene data integration, Terrain/Water rendering through SL pipeline.
2. Backend: multi-layer Terrain/Water schema, persistence, APIs and durable runtime events in the original InRealm backend.
3. Backend alignment: audit and import/reconcile original InRealm backend into the InRealm2 project without duplicating services.
4. Integration/QA: SL-mode regression, InRealm-mode rendering, protocol compatibility, reconnect/recovery and Avatar spatial-isolation tests.

## 8. Non-negotiable constraints

- Do not rewrite the SL Viewer.
- Do not replace the original InRealm backend technology route.
- Do not create a second authoritative Scene/identity/asset/runtime database.
- Do not introduce InRealm Avatar coordinates or activity in the current phase.
- Do not move or copy SL Avatar assets into InRealm.
- Do not modify normal SL behavior when InRealm Mode is inactive.
- Do not merge historical HybridWorld free-roam or panorama-only work without re-evaluating it against this specification.

## 9. Acceptance gates

- Normal SL Mode remains unchanged.
- InRealm Mode can load authorized Scene Terrain/Water data.
- Terrain/Water use versioned backend data and native SL render infrastructure.
- Backend uses the canonical InRealm Go/PostgreSQL architecture.
- SL Avatar transform, movement, animation, appearance, attachments, Inventory and simulator state remain SL-authoritative.
- Windows Viewer build, backend tests, PostgreSQL migration tests and end-to-end mode-switch tests pass.

---
**Architecture baseline:** InRealm2 v1.0

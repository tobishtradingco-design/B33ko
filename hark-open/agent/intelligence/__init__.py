"""B33KO Intelligence Core (blueprint Phase 1 foundation).

A separate, opt-in subsystem. It does not change the existing agent loop, web routes
or Telegram bot unless B33KO_INTELLIGENCE=1 is set, and even then it only adds the
read-only /api/v1/intelligence/status route.

Modules:
  store       one SQLite file (INTELLIGENCE_DB) with versioned migrations
  registry    model catalogue, capabilities, capability-based selection
  gateway     one controlled interface over existing providers: selection, failover,
              token/latency/cost ledger, privacy-aware request log
  contracts   structured agent task contracts and result records
  governance  four autonomy levels, role permissions, approvals, audit events
  lineage     model manifests, lineage tree, independent-evaluation promotion gate
  roles       the 21 blueprint agent roles (definitions only, no runtime)
  knowledge   tool-call lessons (the ten blueprint fields)

Nothing here trains a model or calls a live service by itself. Live calls happen only
through gateway.complete(), using the providers already configured by env.
"""
import os


def enabled():
    return os.getenv("B33KO_INTELLIGENCE", "0").strip().lower() in ("1", "true", "yes", "on")

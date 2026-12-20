"""Policy gate that denies prohibited actions and requires one-use approvals."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .policy import Decision, evaluate_action
from .store import StateStore


@dataclass(frozen=True)
class Authorization:
    decision: str
    reason: str
    approval_id: str | None = None


class ApprovalManager:
    def __init__(self, store: StateStore):
        self.store = store

    def authorize(self, action: str, details: dict[str, Any],
                  approval_id: str | None = None) -> Authorization:
        result = evaluate_action(action)
        if result.decision is Decision.DENY:
            return Authorization("deny", result.reason)
        if result.decision is Decision.ALLOW:
            return Authorization("allow", result.reason)
        if approval_id is None:
            return Authorization("approval_required", result.reason)
        matches = [
            item for item in self.store.list_approvals("approved")
            if item["approval_id"] == approval_id and item["action"] == action
        ]
        if not matches:
            return Authorization("approval_required",
                                 "No matching approved request exists.", approval_id)
        return Authorization("approved", "Matching human approval is recorded.", approval_id)

    def consume(self, action: str, approval_id: str, actor: str) -> None:
        result = evaluate_action(action)
        if result.decision is not Decision.APPROVAL_REQUIRED:
            raise ValueError("one-use approvals are only valid for approval-gated actions")
        self.store.consume_approval(approval_id, action, actor)

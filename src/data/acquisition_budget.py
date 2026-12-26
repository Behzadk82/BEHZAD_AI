"""Deterministic per-cycle acquisition budgets; no network or sleep behavior."""
from __future__ import annotations


class AcquisitionBudgetError(ValueError):
    pass


class AcquisitionBudget:
    def __init__(
        self, *, max_requests, max_bytes, max_records,
        per_source_max_requests=None, max_retries=0,
    ):
        for name, value in (
            ("max_requests", max_requests),
            ("max_bytes", max_bytes),
            ("max_records", max_records),
            ("max_retries", max_retries),
        ):
            minimum = 0 if name == "max_retries" else 1
            if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
                raise AcquisitionBudgetError(f"{name} must be an integer >= {minimum}")
        self.max_requests = max_requests
        self.max_bytes = max_bytes
        self.max_records = max_records
        self.per_source_max_requests = per_source_max_requests or max_requests
        if isinstance(self.per_source_max_requests, bool) or not isinstance(self.per_source_max_requests, int) or self.per_source_max_requests < 1:
            raise AcquisitionBudgetError("per_source_max_requests must be a positive integer")
        self.max_retries = max_retries
        self.requests = 0
        self.bytes_received = 0
        self.records_received = 0
        self.retries_used = 0
        self.source_requests = {}

    def reserve_request(self, source_id, *, retry=False):
        if not isinstance(source_id, str) or not source_id.strip():
            raise AcquisitionBudgetError("source_id is required")
        if self.requests >= self.max_requests:
            raise AcquisitionBudgetError("cycle_request_budget_exhausted")
        count = self.source_requests.get(source_id, 0)
        if count >= self.per_source_max_requests:
            raise AcquisitionBudgetError("source_request_budget_exhausted")
        if retry and self.retries_used >= self.max_retries:
            raise AcquisitionBudgetError("retry_budget_exhausted")
        self.requests += 1
        self.source_requests[source_id] = count + 1
        if retry:
            self.retries_used += 1
        return self.snapshot()

    def record_response(self, *, response_bytes, record_count):
        for name, value in (("response_bytes", response_bytes), ("record_count", record_count)):
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise AcquisitionBudgetError(f"{name} must be a non-negative integer")
        if self.bytes_received + response_bytes > self.max_bytes:
            raise AcquisitionBudgetError("cycle_byte_budget_exhausted")
        if self.records_received + record_count > self.max_records:
            raise AcquisitionBudgetError("cycle_record_budget_exhausted")
        self.bytes_received += response_bytes
        self.records_received += record_count
        return self.snapshot()

    def snapshot(self):
        return {
            "requests": self.requests,
            "max_requests": self.max_requests,
            "bytes_received": self.bytes_received,
            "max_bytes": self.max_bytes,
            "records_received": self.records_received,
            "max_records": self.max_records,
            "retries_used": self.retries_used,
            "max_retries": self.max_retries,
            "source_requests": dict(sorted(self.source_requests.items())),
            "remaining_requests": self.max_requests - self.requests,
            "remaining_bytes": self.max_bytes - self.bytes_received,
            "remaining_records": self.max_records - self.records_received,
        }


__all__ = ["AcquisitionBudget", "AcquisitionBudgetError"]

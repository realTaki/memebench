"""One scoped Kaggle hosted-session cancellation; never a provider billing claim.

Owner-side control plane only. Caller authenticates independently and runs the
management call under a separate, externally bounded supervisor. No default
client, credential discovery, CLI invocation, retry, or automatic scheduling.
"""
from dataclasses import dataclass
from time import monotonic_ns

import kagglesdk
from kagglesdk.benchmarks.types.benchmark_enums import BenchmarkCandidateType
from kagglesdk.benchmarks.types.benchmark_tasks_api_service import (
    ApiBatchScheduleBenchmarkTaskRunsResponse,
    ApiBenchmarkTaskRunIds,
    ApiCancelBenchmarkTaskRunsRequest,
    ApiCancelBenchmarkTaskRunsResponse,
)

SDK_VERSION = "0.1.40"


def positive_id(value):
    return type(value) is int and 0 < value < 2**63


def ticks(value):
    return type(value) is int and 0 <= value < 2**63


@dataclass(frozen=True)
class CancelObservation:
    run_id: int
    status: str
    queued_count: int | None
    active_count: int | None
    observed_ns: int
    active_termination_ack_within_grace: bool
    # With stock v0.6.3's generateContent/Chat, no public cancellation receipt
    # identifies the individual inference request or its upstream billing.
    provider_request_cancel_verified: bool = False
    provider_billing_stop_verified: bool = False


def cancel_one_scheduled_model_run(
    service, schedule_reply, *, approved_task_version_id, approved_model_version_id,
    hard_deadline_ns, acknowledgment_deadline_ns, clock_ns=monotonic_ns,
):
    """Cancel exactly one run ID returned by this approved scheduling response.

    This is a synchronous request. A management-process watchdog must bound the
    call itself: the public Kaggle Python transport does not set HTTP timeout.
    The clock window below verifies ACK observation, not transport cancellation.
    Both deadlines and clock_ns must share the external controller's monotonic
    clock domain; do not compare raw monotonic readings from another host.
    Never call this from the notebook/session being stopped. Close admission to
    new steps and discard late results independently at hard_deadline_ns.
    """
    if kagglesdk.__version__ != SDK_VERSION:
        raise ValueError("unsupported Kaggle external API binding version")
    if not positive_id(approved_task_version_id) or not positive_id(approved_model_version_id):
        raise ValueError("exact owner-approved single task and model version IDs required")
    if type(schedule_reply) is not ApiBatchScheduleBenchmarkTaskRunsResponse:
        raise ValueError("exactly one genuine schedule result required")
    # Generated reply objects are mutable. Read each field once before any
    # injected clock or transport call; request and receipt use the same ID.
    runs = tuple(schedule_reply.results)
    if len(runs) != 1:
        raise ValueError("exactly one genuine schedule result required")
    result = runs[0]
    run_id = result.run_id
    scheduled = result.run_scheduled
    task_version = result.benchmark_task_version_id
    model_version = result.benchmark_model_version_id
    candidate = result.candidate_type
    agent_id = result.agent_id
    parent_version = result.parent_task_version_id
    if (scheduled is not True or not positive_id(run_id)
            or not positive_id(task_version) or task_version != approved_task_version_id
            or not positive_id(model_version) or model_version != approved_model_version_id
            or candidate is not BenchmarkCandidateType.BENCHMARK_CANDIDATE_TYPE_MODEL_VERSIONS
            or type(agent_id) is not int or agent_id != 0
            or type(parent_version) is not int or parent_version not in (0, approved_task_version_id)):
        raise ValueError("scheduling reply does not bind the approved exact parent/model to a new hosted run")
    before = clock_ns()
    if (not all(ticks(t) for t in (before, hard_deadline_ns, acknowledgment_deadline_ns))
            or not hard_deadline_ns <= before < acknowledgment_deadline_ns):
        raise ValueError("outside the separate post-hard-deadline acknowledgment window")
    run_ids = ApiBenchmarkTaskRunIds()
    run_ids.ids = [run_id]
    request = ApiCancelBenchmarkTaskRunsRequest()
    request.include_active = True
    request.run_ids = run_ids
    response = service.api_cancel_benchmark_task_runs(request)
    observed_ns = clock_ns()
    if not ticks(observed_ns) or observed_ns < before:
        raise ValueError("invalid controller acknowledgment clock")
    if type(response) is not ApiCancelBenchmarkTaskRunsResponse:
        raise ValueError("expected the official cancellation result")
    queued, active = response.queued_cancelled_count, response.active_terminated_count
    if not (type(queued) is type(active) is int and 0 <= queued and 0 <= active and queued + active <= 1):
        raise ValueError("invalid cancellation counts for an exact singleton request")
    status = ("hosted_session_terminated" if active == 1 else
              "queued_run_cancelled" if queued == 1 else "not_acknowledged")
    return CancelObservation(run_id, status, queued, active, observed_ns,
                             active == 1 and observed_ns < acknowledgment_deadline_ns)


def strict_inference_admission():
    """Stock provider API has no exact inference-cancel ACK; default remains off."""
    return {"hosted_live_allowed": False, "provider_request_cancel_verified": False,
            "provider_billing_stop_verified": False,
            "reason": "stock_kaggle_model_proxy_no_supported_per_request_ack"}

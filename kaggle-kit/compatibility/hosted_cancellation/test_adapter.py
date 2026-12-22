"""Exercise the genuine kagglesdk 0.1.40 bindings, no sockets or credentials."""
import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import socket
import sys
import unittest

HERE = Path(__file__).resolve().parent
if __name__ != "__main__" or not sys.flags.isolated or not sys.dont_write_bytecode or sys.flags.optimize:
    raise SystemExit("run the offline fixture directly with Python -I -B and assertions enabled")
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--wheel", type=Path, required=True)
WHEEL = parser.parse_args().wheel.resolve()
if (WHEEL.name != "kagglesdk-0.1.40-py3-none-any.whl" or not WHEEL.is_file()
        or WHEEL.stat().st_size > (1 << 20)
        or sha256(WHEEL.read_bytes()).hexdigest() != "0c5d1cbca7372eead1147ec3dd2727801cec1e59bfb8c9967e2500b1272a3f6a"):
    raise SystemExit("expected the hash-verified official kagglesdk 0.1.40 wheel")
EVENTS = []
IMPORTING = True
def closed_network(event, args):
    if (event in {"socket.connect", "socket.sendto", "socket.getaddrinfo", "socket.gethostbyname", "subprocess.Popen"}
            or (event == "socket.__new__" and args[1] not in (socket.AF_UNIX,))):
        frames=[]; frame=sys._getframe(1)
        for _ in range(5):
            if frame is None: break
            frames.append((frame.f_globals.get("__name__"),frame.f_code.co_name));frame=frame.f_back
        ipv6_probe = (IMPORTING and event == "socket.__new__" and args[1] == socket.AF_INET6
                       and ("urllib3.util.connection","_has_ipv6") in frames)
        EVENTS.append((event, ipv6_probe))
        raise PermissionError(f"offline cancellation fixture blocked {event}")
sys.addaudithook(closed_network)
sys.path[:0] = [str(HERE), str(WHEEL)]

from requests import Response, Session
from requests.exceptions import ConnectionError
from kagglesdk.benchmarks.services.benchmark_tasks_api_service import BenchmarkTasksApiClient
from kagglesdk.benchmarks.types.benchmark_tasks_api_service import ApiBatchScheduleBenchmarkTaskRunsResponse
from kagglesdk.kaggle_http_client import KaggleEnv, KaggleHttpClient
from adapter import cancel_one_scheduled_model_run, strict_inference_admission

IMPORTING = False


def schedule(**overrides):
    values = dict(benchmarkTaskVersionId=72, benchmarkModelVersionId=43, agentId=0,
                  candidateType="BENCHMARK_CANDIDATE_TYPE_MODEL_VERSIONS", runScheduled=True, runId=91)
    values.update(overrides)
    return ApiBatchScheduleBenchmarkTaskRunsResponse.from_dict({"results":[values]})


class FakeSession(Session):
    def __init__(self, *, counts, error, on_send):
        super().__init__()
        self.trust_env = False
        self.requests = []
        self.counts, self.error, self.on_send = counts, error, on_send

    def send(self, request, **kwargs):
        self.requests.append(request)
        if self.on_send is not None:
            self.on_send()
        if self.error:
            raise ConnectionError("simulated no response")
        response = Response()
        response.status_code = 200
        response.headers["Content-Type"] = "application/json"
        response._content = json.dumps(dict(queuedCancelledCount=self.counts[0],
                                            activeTerminatedCount=self.counts[1])).encode()
        return response


def service(counts, error=False, on_send=None):
    http = KaggleHttpClient(env=KaggleEnv.PROD, verbose=False)
    # Provide fake Session at the real transport boundary: the official request
    # preparation and real generated response parser run, but never auth lookup.
    http._session = FakeSession(counts=counts, error=error, on_send=on_send)
    return BenchmarkTasksApiClient(http), http._session


class CancellationTest(unittest.TestCase):
    def call(self, api, reply=None, ns=(100, 101)):
        return cancel_one_scheduled_model_run(api, schedule() if reply is None else reply,
                                              approved_task_version_id=72, approved_model_version_id=43,
                                              hard_deadline_ns=100, acknowledgment_deadline_ns=130,
                                              clock_ns=iter(ns).__next__)

    def test_exact_wire_and_ack(self):
        api, sess = service((0,1))
        result = self.call(api)
        (r,) = sess.requests
        self.assertEqual(r.method, "POST")
        self.assertTrue(r.url.endswith("/benchmarks.BenchmarkTasksApiService/ApiCancelBenchmarkTaskRuns"))
        self.assertEqual(json.loads(r.body), {"includeActive": True, "runIds": {"ids": [91]}})
        self.assertNotIn("Authorization", r.headers)
        self.assertEqual(result.status,"hosted_session_terminated")
        self.assertTrue(result.active_termination_ack_within_grace)
        self.assertFalse(result.provider_request_cancel_verified)
        self.assertFalse(result.provider_billing_stop_verified)

    def test_mutable_schedule_keeps_approved_wire_and_receipt_id(self):
        reply = schedule()
        original = reply.results[0]
        reads = iter((100, 101))

        def clock():
            observed = next(reads)
            if observed == 100:
                original.run_id = 92
                reply.results.clear()
            return observed

        def on_send():
            original.run_id = 93

        api, sess = service((0, 1), on_send=on_send)
        receipt = cancel_one_scheduled_model_run(api, reply, approved_task_version_id=72,
                                                 approved_model_version_id=43, hard_deadline_ns=100,
                                                 acknowledgment_deadline_ns=130, clock_ns=clock)
        (request,) = sess.requests
        self.assertEqual(json.loads(request.body), {"includeActive": True, "runIds": {"ids": [91]}})
        self.assertEqual(receipt.run_id, 91)
        self.assertEqual(original.run_id, 93)
        self.assertEqual(reply.results, [])

    def test_queued_is_not_active(self):
        api, _ = service((1,0))
        result = self.call(api)
        self.assertEqual(result.status, "queued_run_cancelled")
        self.assertFalse(result.active_termination_ack_within_grace)

    def test_zero_counts_are_unknown(self):
        api, _ = service((0,0))
        result=self.call(api)
        self.assertEqual(result.status,"not_acknowledged")
        self.assertFalse(result.active_termination_ack_within_grace)

    def test_late_ack_is_not_timely(self):
        api, _=service((0,1))
        self.assertFalse(self.call(api,ns=(100,130)).active_termination_ack_within_grace)

    def test_bad_counts_are_not_ack(self):
        for counts in [(1,1),(-1,0),(0,2),(True,0)]:
            with self.subTest(counts=counts), self.assertRaises((TypeError,ValueError)):
                api, _=service(counts)
                self.call(api)

    def test_ineligible_id_never_issues_cancel(self):
        for fields in ({"runId":0},{"runId":True},{"runScheduled":False},{"agentId":8},
                       {"benchmarkTaskVersionId":81},{"benchmarkModelVersionId":9},
                       {"parentTaskVersionId":71}):
            api, sess=service((0,1))
            with self.subTest(fields=fields), self.assertRaises(ValueError): self.call(api,schedule(**fields))
            self.assertFalse(sess.requests)

    def test_boolean_version_id_cannot_equal_an_approved_integer_id(self):
        for fields, task_id, model_id in (({"benchmarkTaskVersionId": True}, 1, 43),
                                          ({"benchmarkModelVersionId": True}, 72, 1)):
            api, sess = service((0, 1))
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                cancel_one_scheduled_model_run(api, schedule(**fields), approved_task_version_id=task_id,
                                               approved_model_version_id=model_id, hard_deadline_ns=100,
                                               acknowledgment_deadline_ns=130, clock_ns=iter((100, 101)).__next__)
            self.assertFalse(sess.requests)

    def test_multiple_results_never_cancel(self):
        api, sess=service((0,1)); reply=schedule(); reply.results=[*reply.results,*reply.results]
        with self.assertRaises(ValueError): self.call(api,reply)
        self.assertFalse(sess.requests)

    def test_time_before_deadline_never_cancels(self):
        api, sess=service((0,1))
        with self.assertRaises(ValueError): self.call(api,ns=(99,101))
        self.assertFalse(sess.requests)

    def test_transport_error_never_claimed_and_no_retry(self):
        api, sess=service((0,1),error=True)
        with self.assertRaises(ConnectionError): self.call(api)
        self.assertEqual(len(sess.requests),1)

    def test_even_positive_hosted_ack_does_not_admit_provider(self):
        api, _=service((0,1)); result=asdict(self.call(api))
        self.assertTrue(result["active_termination_ack_within_grace"])
        self.assertFalse(strict_inference_admission()["hosted_live_allowed"])


if __name__ == "__main__":
    test = unittest.main(argv=[sys.argv[0]], verbosity=2, exit=False).result
    # requests/urllib3 may do a harmless IPv6 socket capability probe at import.
    # We fail on any actual connect, DNS, external subprocess, or unexpected probe.
    assert EVENTS in ([], [("socket.__new__", True)]), EVENTS
    print(json.dumps({"tests":test.testsRun,"passed":test.wasSuccessful(),"sdk":"0.1.40",
                      "network_connect_or_dns_attempts":0,"public_control_plane_only":True,
                      "hosted_called":False,"provider_called":False,"blocked_import_probe":len(EVENTS)}))
    raise SystemExit(0 if test.wasSuccessful() else 1)

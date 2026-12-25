import unittest
from tasks._harbor.outcome import classify
from tasks.copy_trading_zeroshot.harbor_batch import reconcile_trial

class OutcomeTest(unittest.TestCase):
    def setUp(self):
        self.attempt={"status":"error","auth_mode":"subscription_oauth","follow":None,
                      "usage":{"requests":6,"metered_requests":6}}
    def test_explicit_api_key_attempts_and_receipts_do_not_accept_oauth(self):
        from tasks._harbor.outcome import receipt_is_no_answer
        attempt={**self.attempt,"auth_mode":"api_key"}
        self.assertEqual(classify(attempt,"",1,"api_key")[:2],("no_answer","unclassified_adapter_failure"))
        self.assertEqual(classify(attempt,"",1,"subscription_oauth")[0],"infrastructure")
        self.assertEqual(classify(self.attempt,"",1,"api_key")[0],"infrastructure")
        receipt={"status":"no_answer","follow":None,"reason":"unclassified_adapter_failure","usage":{},"auth_mode":"api_key"}
        self.assertTrue(receipt_is_no_answer(receipt,"api_key"))
        self.assertFalse(receipt_is_no_answer(receipt,"subscription_oauth"))
        self.assertFalse(receipt_is_no_answer({**receipt,"auth_mode":"subscription_oauth"},"api_key"))

    def test_ambiguous_consumed_attempt_is_skip(self):
        self.assertEqual(classify(self.attempt,"",1)[:2],("no_answer","unclassified_adapter_failure"))
    def test_explicit_model_failure_even_on_error_exit(self):
        self.assertEqual(classify({**self.attempt,"reason":"invalid_final_output"},"",1)[:2],
                         ("no_answer","invalid_final_output"))
    def test_positive_mcp_failure_is_infrastructure(self):
        diag='{"event":"simple_oauth_error","phase":"agent_loop","leaves":[{"phase":"mcp_tool_call","category":"timeout"}]}'
        self.assertEqual(classify(self.attempt,diag,0)[0],"infrastructure")
    def test_provider_auth_and_unmetered_are_infrastructure(self):
        self.assertEqual(classify({**self.attempt,"reason":"provider_error"},"",1)[0],"infrastructure")
        self.assertEqual(classify({**self.attempt,"usage":{}},"",1)[0],"infrastructure")
    def test_provider_output_limit_is_participant_no_answer(self):
        diag='Pi diagnostic: {"failure":{"role":"main","stage":"stop-reason","stats":{"stop_reason":"length"},"layer":"provider_completion","provider":{"http_status":200,"terminal_event":"response.incomplete","response_status":"incomplete","incomplete_reason":"max_output_tokens","signal_aborted":false}}}'
        self.assertEqual(classify({**self.attempt,"reason":"provider_error"},diag,1)[:2],("no_answer","output_token_limit"))
    def test_explicit_adapter_timeout(self):
        self.assertEqual(classify({**self.attempt,"status":"timeout"},"",0)[:2],("no_answer","adapter_timeout"))
    def test_no_answer_is_not_a_submitted_boolean(self):
        trial={"agent_execution":{"started_at":"2026-12-24T05:00:00Z","finished_at":"2026-12-24T05:00:50Z"}}
        record={"item":1,"sample_id":"case","release":None,"synthetic":False,"status":"unanswered","follow":None,"submitted_at":None}
        answer={"status":"no_answer","reason":"unclassified_adapter_failure","auth_mode":"subscription_oauth","follow":None,"usage":{"metered_requests":1}}
        row=reconcile_trial(trial,record,timeout=300,expected={"item":1,"sample_id":"case","release":None},synthetic=False,participant_no_answer=answer)
        self.assertEqual((row["status"],row["follow"],row["seconds"]),("no_answer",False,50))

    def test_background_mcp_read_timeout_is_not_no_answer(self):
        diag='{"event":"simple_oauth_error","phase":"agent_consume_output","leaves":[{"category":"timeout","phase":"mcp_transport","phase_source":"exception_type","exception_kind":"ReadTimeout"}]}'
        result=classify(self.attempt,diag,0)
        self.assertEqual(result[0],"infrastructure")
        self.assertEqual(result[2][0]["leaves"][0]["exception_kind"],"ReadTimeout")


    def test_codex_exact_structural_fault_preserves_classification(self):
        result=classify({**self.attempt,"reason":"missing_final_frame"},"",0)
        self.assertEqual(result[:2],("no_answer","invalid_final_output"))
        self.assertEqual(result[2][0],{"event":"codex_sdk_fault","reason":"missing_final_frame",
                                     "requested_turns":6,"metered_turns":6})
        self.assertEqual(classify({**self.attempt,"reason":"cross_role_tool"},"",0)[:2],
                         ("no_answer","participant_error"))
        for reason in ("sdk_turn_failed","missing_turn_meter","codex_unclassified_fault"):
            result=classify({**self.attempt,"reason":reason},"",0)
            self.assertEqual(result[:2],("infrastructure",reason))
            self.assertEqual(result[2][0]["reason"],reason)

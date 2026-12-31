import unittest
from token_metrics import metric_text, selected_usage, token_data, effective_metric_text


class TokenMetricsTest(unittest.TestCase):
    def test_cached_input_is_not_counted_twice(self):
        s = {'meter_files_present': 1, 'usage': {
            'input_tokens_reported': 100, 'output_tokens_reported': 20,
            'cached_input_tokens': 75, 'cache_metered_input_tokens': 100,
            'usage_scope': 'native-sdk-turn'}}
        self.assertEqual(token_data(s), (100, 20, 75, 100, 'sdk-turn'))
        self.assertEqual(metric_text(*token_data(s)[:4], 3), '40 (75.00%)')

    def test_effective_tokens_require_complete_meter(self):
        self.assertEqual(effective_metric_text(100,20,75,100,3),'15')
        self.assertEqual(effective_metric_text(100,0,100,100,4),'0')
        for args in ((100,20,None,None,2),(100,20,25,50,2),(100,20,101,100,2),(100,20,0,100,0)):
            self.assertEqual(effective_metric_text(*args),'N/A')

    def test_cache_unknown_does_not_erase_reported_tokens(self):
        s = {'meter_files_present': 1, 'usage': {
            'input_tokens_reported': 100, 'output_tokens_reported': 20}}
        self.assertEqual(token_data(s), (100, 20, None, None, 'terminal'))
        self.assertEqual(metric_text(*token_data(s)[:4], 2), '60 (cache unknown)')

    def test_partial_cache_has_its_own_input_denominator(self):
        s = {'meter_files_present': 1, 'usage': {
            'input_tokens_reported': 100, 'output_tokens_reported': 20,
            'cached_input_tokens': 25, 'cache_metered_input_tokens': 50}}
        self.assertEqual(metric_text(*token_data(s)[:4], 2), '60 (50.00%)')

    def test_missing_or_zero_unmetered_is_unknown(self):
        for s in ({}, {'usage': {'input_tokens_reported': 0, 'output_tokens_reported': 0}},
                  {'meter_files_present': 0, 'usage': {'input_tokens_reported': 80, 'output_tokens_reported': 1}},
                  {'meter_files_present': 1, 'usage': {'input_tokens_reported': 100}}):
            self.assertEqual(token_data(s)[:4], (None, None, None, None))
            self.assertEqual(metric_text(*token_data(s)[:4], 200), 'Unknown (cache unknown)')

    def test_impossible_cache_counts_unknown(self):
        s = {'meter_files_present': 1, 'usage': {
            'input_tokens_reported': 100, 'output_tokens_reported': 20,
            'cached_input_tokens': 101, 'cache_metered_input_tokens': 100}}
        self.assertEqual(token_data(s)[:4], (100, 20, None, None))

    def test_select_scored_not_abandoned_and_modeling_whole_run(self):
        r = {'observations': {'selected_all_scored_usage': {'meter_files_present': 200},
                              'all_consumed_usage': {'meter_files_present': 202}},
             'provider_usage': {'meter_files_present': 1}}
        self.assertEqual(selected_usage(r, 'ZeroShot'), {'meter_files_present': 200})
        self.assertEqual(selected_usage(r, 'Modeling'), {'meter_files_present': 1})
        self.assertEqual(selected_usage({}, 'ZeroShot'), {})


if __name__ == '__main__':
    unittest.main()

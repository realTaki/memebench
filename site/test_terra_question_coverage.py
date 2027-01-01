"""Coverage of previously accepted observations in Q2/Q3/Q4; no model calls."""
import statistics
import re
import unittest
from test_harness_panels import Panels, HTML, read


class TerraQuestionCoverage(unittest.TestCase):
    def setUp(self):
        self.html = HTML.read_text()
        self.p = Panels()
        self.p.feed(self.html)

    def test_q2_core_transposes_every_q3_observation(self):
        raw = self.html.split('<section id="q2">', 1)[1].split('</section>', 1)[0]
        lookup = {}
        for t in self.p.tables:
            h = t['attrs'].get('data-q3-core')
            if h:
                for row in t['rows']:
                    lookup[int(t['attrs']['data-count']), row['attrs']['data-arm'], h] = row
        self.assertEqual(len(lookup), 24)
        tables = [t for t in self.p.tables if 'data-q2-core-matrix' in t['attrs']]
        self.assertEqual(len(tables), 2)
        for t in tables:
            self.assertEqual(t['context']['section'], 'q2')
            n = int(t['attrs']['data-q2-core-matrix'])
            self.assertEqual(t['context']['data-progress-task'], 'ZeroShot' if n == 200 else 'Modeling')
            self.assertEqual([r['attrs']['data-arm'] for r in t['rows']], ['luna', 'terra', 'sol', 'astra'])
            for row in t['rows']:
                for j, h in enumerate(('simple', 'pi', 'codex'), 1):
                    src = lookup[n, row['attrs']['data-arm'], h]
                    self.assertEqual(row['cells'][j], f"{src['cells'][3]}{src['cells'][1]} · {src['cells'][4]}")
                    self.assertIn(f'data-job="{src["attrs"]["data-job"]}" data-report-sha="{src["attrs"]["data-report-sha"]}"', raw)

    def test_observed_means_match_current_benchmark_both_axes(self):
        source = self.html.split('<h2>Benchmark results</h2>', 1)[1].split('</section>', 1)[0]
        h_names, m_names = ['simple', 'pi', 'codex'], ['luna', 'terra', 'sol', 'astra']
        lookup = {}
        for n, table in zip((200, 500), re.findall(r'<table[^>]*class="dense core-matrix"[^>]*>.*?</table>', source, re.S)):
            rows = re.findall(r'<tr><th scope="row">GPT[^<]*</th>(.*?)</tr>', table, re.S)
            self.assertEqual(len(rows), 4)
            for m, row in zip(m_names, rows):
                cells = re.findall(r'<td data-status="complete">(.*?)</td>', row, re.S)
                self.assertEqual(len(cells), 3)
                for h, cell in zip(h_names, cells):
                    if 'data-repeat-n=' in cell:
                        count, pnl, follows = [re.search(fr'{k}="([^"]+)"', cell).group(1) for k in ('data-repeat-n', 'data-mean-pnl-label', 'data-mean-follows-label')]
                    else:
                        count = '1'
                        pnl = re.search(r'<a href="[^>]+>(.*?)</a>', cell).group(1)
                        follows = re.search(r'<small>([\d.]+)/\d+</small>', cell).group(1)
                    lookup[n, m, h] = f'{pnl}{follows}/{n} · n={count}'
        self.assertEqual(len(lookup), 24)
        tables = [t for t in self.p.tables if 'data-observed-means' in t['attrs']]
        self.assertEqual(len(tables), 8)
        seen = {'q2': set(), 'q3': set()}
        for t in tables:
            q, n, *hs = t['attrs']['data-observed-means'].split('-')
            n = int(n)
            self.assertEqual(t['context']['section'], q)
            self.assertEqual(t['context']['data-progress-task'], 'ZeroShot' if n == 200 else 'Modeling')
            self.assertEqual([r['attrs']['data-arm'] for r in t['rows']], m_names)
            for r in t['rows']:
                for j, h in enumerate(h_names if q == 'q2' else hs, 1):
                    key = (n, r['attrs']['data-arm'], h)
                    self.assertEqual(r['cells'][j], lookup[key])
                    seen[q].add(key)
        self.assertEqual(seen['q2'], set(lookup))
        self.assertEqual(seen['q3'], set(lookup))

    def test_terra_q2_q4_tables_use_accepted_triplets(self):
        z = read('experiments/Q4-repeatability/terra-zeroshot-descriptive-stability.json')['results']
        sm = read('experiments/Q4-repeatability/terra-simple-modeling-solo-results.json')
        mc = read('experiments/Q4-repeatability/terra-pi-codex-modeling-solo-results.json')
        tables = [t for t in self.p.tables if 'data-terra-coverage' in t['attrs']]
        self.assertEqual(len(tables), 4)
        seen = set()
        for t in tables:
            q, number = t['attrs']['data-terra-coverage'].split('-')
            n = int(number)
            seen.add((q, n))
            self.assertEqual(t['context']['section'], q)
            self.assertEqual(t['context']['data-progress-task'], 'ZeroShot' if n == 200 else 'Modeling')
            self.assertEqual([r['attrs']['data-arm'] for r in t['rows']], ['simple', 'pi', 'codex'])
            for row in t['rows']:
                h = row['attrs']['data-arm'].capitalize()
                if n == 200:
                    runs, agreement = z[h]['runs'], z[h]['unanimous_pct']
                elif h == 'Simple':
                    runs = [sm['runs'][f'R{i}']['metrics'] for i in range(1, 4)]
                    agreement = sm['triplet_analysis']['triplet']['three_way_scored_action']['agreement_rate_pct']
                else:
                    runs = [mc['runs'][h][f'R{i}']['metrics'] for i in range(1, 4)]
                    agreement = mc['triplets'][h]['all_three_agreement_pct']
                self.assertEqual(row['attrs']['data-n'], '3')
                self.assertEqual(len(runs), 3)
                self.assertTrue(all(r['scored_cases'] == n for r in runs))
                f = [r['followed_cases'] for r in runs]
                p = [r['realized_pnl_usd'] for r in runs]
                roi = [r['return_pct'] for r in runs]
                def cash(v):
                    return f'+${v:.2f}' if v >= 0 else f'−${-v:.2f}'
                if q == 'q2':
                    expected = [f'{statistics.mean(f):.2f}/{n}', cash(statistics.mean(p)), f'{statistics.mean(roi):.2f}%', f'{cash(min(p))} to {cash(max(p))}']
                else:
                    expected = [' / '.join(map(str, f)), ' / '.join(map(cash, p)), f'{agreement:.1f}%']
                self.assertEqual(row['cells'][1:], expected)
        self.assertEqual(seen, {('q2', 200), ('q2', 500), ('q4', 200), ('q4', 500)})

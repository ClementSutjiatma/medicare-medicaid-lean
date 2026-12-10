"""Original 1987 rate columns, historical series boundaries and exact federal shares."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from extract_historical_fmap import TABLE_HASH, TARGET, audit, extract, render
from payment_review import corroboration,published_editions,read_registry,select

HISTORY='medicaid-historical-fmap-aspe'
MATCH='medicaid-fmap-fy1987-hold-harmless'

class HistoricalFMAP(unittest.TestCase):
    def test_reported_spending_and_estimates_keep_independent_access_dates(self):
        sources, methods = read_registry()
        def reports(day, audience):
            packet = corroboration(methods[MATCH], sources, day, audience)
            return {r['id']: r.get('reported_history') for r in packet['available_validation_sources']}
        key = 'fmap-history-hcfa-fy1990'
        self.assertNotIn(key, reports('2020-07-04', 'public'))
        self.assertNotIn(key, reports('2026-12-08', 'reviewer'))
        public = reports('2020-07-05', 'public')
        self.assertEqual(public[key]['net_adjusted_federal_share_thousands_usd'], 684430)
        self.assertEqual(public[key]['computed_total_thousands_usd'], 1211310)
        self.assertIsNone(public[key]['ordinary_matching_percentage_applied'])
        self.assertEqual(public['fmap-history-hcfa-fy1989']['basis'], 'budget estimate')
        self.assertEqual(public['fmap-history-hcfa-fy1989']['net_adjusted_federal_share_thousands_usd'], 680864)
        review = reports('2026-12-09', 'reviewer')
        self.assertEqual(review['fmap-history-hcfa1992-expenditures']['amount_in_millions_of_dollars'], 1246)
        self.assertIsNone(review['fmap-history-hcfa1992-expenditures']['actual_application_of_hold_harmless'])

    def test_pinned_series_and_original_tables(self):
        p=Path(os.getenv('PAYMENT_EVIDENCE_DIR',''))/TABLE_HASH
        if not p.is_file(): self.skipTest('requires the pinned HHS compilation')
        report=audit(p)
        self.assertEqual((report['state_fiscal_years_1966_2011'],report['register_jurisdictions']),(2300,56))
        self.assertEqual(report['printed_base_differences'],[dict(state='MI',column='fmfy8687',aspe_bp=5679,register_bp=5676)])
        self.assertEqual(report['lower_annual_rate_missing_star'],['FL'])
        self.assertEqual(len(report['matched_stars']),12)
        self.assertEqual(report['blank_fy2012_regular_cells'],50)
        self.assertEqual(TARGET.read_text(),render(p))
        self.assertIsNone(extract(p)[1]['FL']['fmfy87*'])

    def test_effective_public_and_reviewer_dates(self):
        s,m=read_registry()
        for day,audience,expected in [('1986-11-02','public','unresolved'),('1986-11-03','public','sources_selected'),
                                     ('2026-12-08','reviewer','unresolved'),('2026-12-09','reviewer','sources_selected')]:
            self.assertEqual(select(m[MATCH],s,{'expenditure':'1986-10-01'},day,audience)['status'],expected)
        for day,rate in [('1984-11-29','56.76'),('1984-12-12','56.79')]:
            h=published_editions(m[MATCH],s,{'expenditure':'1986-10-01'},day,'public')['history'][0]
            self.assertEqual(next(r['value'] for r in h['editions'] if r['source']==h['selected_source']),rate)
        self.assertEqual(select(m[MATCH],s,{'expenditure':'1987-10-01'},'2026-12-09')['status'],'unresolved')

    def calc(self,method,day,state,**extra):
        if not shutil.which('lake'): self.skipTest('requires pinned Lean')
        args=[sys.executable,'scripts/payment_review.py','calculate',method,'--event','expenditure='+day,'--as-of','2026-12-09','--input','state='+state]
        for k,v in extra.items(): args+=['--input',k+'='+str(v)]
        return json.loads(json.loads(subprocess.check_output(args,cwd=ROOT))['calculations'][0]['lean_output'])

    def test_historical_years_change_at_the_budget_act_transition(self):
        for date,fy in [('1965-07-01',1966),('1976-06-30',1976),('1976-10-01',1977),
                        ('1985-10-01',1986),('1986-10-01',1987),('2011-09-30',2011)]:
            self.assertEqual(self.calc(HISTORY,date,'MI')['fiscal_year'],fy)
        for date in ['1976-07-01','1976-09-30']: self.assertEqual(self.calc(HISTORY,date,'TX')['status'],'unresolved')
        self.assertEqual(self.calc(HISTORY,'1986-10-01','DC')['status'],'unresolved')
        self.assertEqual(self.calc(HISTORY,'1986-10-01','VA')['aspe_printed_hold_harmless_bp'],5314)
        self.assertIsNone(self.calc(HISTORY,'1986-10-01','FL')['aspe_printed_hold_harmless_bp'])

    def test_same_base_calculation_and_unknown_claim(self):
        amount=dict(expenditure_class='same-base-ordinary-section-1903',evidence_mode='stipulated',record_by='2026-12-09',eligible_cents=100_000_000)
        row=self.calc(MATCH,'1986-10-01','FL',**amount)
        self.assertEqual((row['protected_bp'],row['increase_over_recalculated_cent_numerator']//row['denominator']),(5616,620000))
        self.assertIsNone(row['actual_federal_draw_cents'])
        mi=self.calc(MATCH,'1987-09-30','MI',**amount)
        self.assertEqual((mi['original_biennial_bp'],mi['corrected_biennial_bp'],mi['protected_bp']),(5676,5679,5688))
        for overrides in [dict(expenditure_class='administration'),dict(record_by='2026-12-10'),dict(eligible_cents='unknown')]:
            self.assertEqual(self.calc(MATCH,'1987-09-30','FL',**(amount|overrides))['status'],'unresolved')

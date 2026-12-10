"""Dated Wisconsin refund, emergency facility and monthly limit decisions."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from payment_review import published_editions, read_registry, select

REFUND = 'wi-medicaid-2020-copay-refund'
LIMIT = 'wi-medicaid-2020-copay-limit'
VISIT = 'wi-badgercare-2020-ed-copay'
CASES = json.loads((ROOT / 'checks/payment-cases.json').read_text())


class Wisconsin(unittest.TestCase):
    def test_same_service_different_knowledge_and_audiences(self):
        sources, methods = read_registry()
        event = {'service':'2020-07-01'}
        for audience, cutoff, expected in [('public','2020-06-17',None),('public','2020-06-18','announced'),
                                           ('reviewer','2026-12-08',None),('reviewer','2026-12-09','spa')]:
            history = published_editions(methods[REFUND],sources,event,cutoff,audience)['history'][0]
            self.assertEqual(history['selected_source'], 'wi-costshare-'+expected if expected else None)
        for day, status in [('2020-06-30','unresolved'),('2020-07-01','sources_selected'),
                            ('2020-11-01','sources_selected'),('2020-11-02','unresolved')]:
            self.assertEqual(select(methods[REFUND],sources,{'service':day},'2026-12-09')['status'],status)
        self.assertEqual(select(methods[VISIT],sources,{'service':'2020-11-01'},'2026-12-09')['status'],'unresolved')
        self.assertEqual(sources['wi-costshare-spa']['approved_on'],'2020-12-23')

    def calc(self, method, **updates):
        if not shutil.which('lake'):
            self.skipTest('requires pinned Lean')
        case = CASES[method]
        inputs = next(iter(case['examples'].values())) | updates
        args = [sys.executable,'scripts/payment_review.py','calculate',method,'--as-of','2026-12-09',
                '--event','service='+case['events']['service']]
        for key,value in inputs.items():
            args += ['--input',key+'='+str(value)]
        result = json.loads(subprocess.check_output(args,cwd=ROOT))
        return json.loads(result['calculations'][0]['lean_output'])

    def test_refunds_use_separate_ledgers_and_inclusive_deadline(self):
        result = self.calc(REFUND)
        self.assertEqual((result['provider_deduction_unrestored_at_deadline_cents'],
                          result['provider_reimbursement_outstanding_cents'],result['member_refund_outstanding_cents']), (800,0,800))
        self.assertIsNone(self.calc(REFUND,collected_cents='unknown')['member_refund_outstanding_cents'])
        self.assertEqual(self.calc(REFUND,collected_cents='0')['member_refund_outstanding_cents'],0)
        self.assertEqual(self.calc(REFUND,deducted_by_deadline_cents=0)['provider_deduction_unrestored_at_deadline_cents'],0)
        self.assertEqual(self.calc(REFUND,ledger_through='2021-06-30')['status'],'unresolved')
        self.assertEqual(self.calc(REFUND,ledger_through='2021-06-29',provider_restored_cents=0,
                                   deducted_by_deadline_cents='unknown',restored_by_deadline_cents='unknown')['status'],'refund-review')
        for overrides in [dict(record_by='2026-12-10'),dict(scope='hmo'),dict(member_refunded_cents=801),
                          dict(ledger_through='2020-06-30'),dict(restored_by_deadline_cents=801)]:
            self.assertEqual(self.calc(REFUND,**overrides)['status'],'unresolved')

    def test_all_tier_edges_and_spousal_exceptions(self):
        tiers = [0,2600,5300,7900,10600,13200,15900,18600,21200,23900,26500]
        for i in range(1,11):
            for d,expected in [(0,tiers[i-1]),(1,tiers[i])]:
                with self.subTest(band=i,delta=d):
                    result = self.calc(LIMIT,member_group=f'income/{i*5000+d}/10000',spouse_group='outside')
                    self.assertEqual(result['member_limit_after_premium_cents'],expected)
        self.assertEqual(self.calc(LIMIT,member_group='ssi')['member_limit_after_premium_cents'],2600)
        self.assertEqual(self.calc(LIMIT,member_group='ssi',spouse_group='ssi')['member_limit_after_premium_cents'],1300)
        self.assertEqual(self.calc(LIMIT,member_group='group-b/2699')['member_limit_after_premium_cents'],0)
        self.assertEqual(self.calc(LIMIT,member_group='group-b/2700',spouse_group='outside')['member_limit_after_premium_cents'],2600)
        self.assertEqual(self.calc(LIMIT,prior_incurred_cents=1,limit_previously_met='yes')['remaining_copay_room_cents'],0)
        self.assertEqual(self.calc(LIMIT,member_group='outside')['status'],'unresolved')
        self.assertEqual(self.calc(LIMIT,member_group='income/900/0')['status'],'unresolved')

    def test_each_necessary_ed_condition_and_unknown_fields(self):
        result=self.calc(VISIT)
        self.assertEqual(result['maximum_special_ed_copay_cents'],800)
        self.assertFalse(result['may_refuse_treatment_for_nonpayment'])
        flags=list(next(iter(CASES[VISIT]['examples'].values())).keys())
        for key in flags:
            if key in ('facts','record_by','scope','verified_monthly_room_cents'): continue
            with self.subTest(condition=key):
                self.assertEqual(self.calc(VISIT,**{key:'no'})['maximum_special_ed_copay_cents'],0)
        self.assertIsNone(self.calc(VISIT,referral_provided_to_coordinate='unknown')['maximum_special_ed_copay_cents'])
        self.assertEqual(self.calc(VISIT,verified_monthly_room_cents=1)['maximum_special_ed_copay_cents'],1)
        self.assertEqual(self.calc(VISIT,verified_monthly_room_cents=0,eligible_childless_adult='unknown')['maximum_special_ed_copay_cents'],0)

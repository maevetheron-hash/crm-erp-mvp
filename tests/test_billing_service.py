import os
import unittest
from types import SimpleNamespace
from datetime import datetime, timedelta
from unittest.mock import patch


# Importamos o módulo do serviço sob teste
from app_core.services import billing_service as bs


class DummySession:
    def commit(self):
        return None

    def rollback(self):
        return None


class DummyDB:
    def __init__(self):
        self.session = DummySession()


class DummyOrg:
    def __init__(self, stripe_customer_id=None, stripe_subscription_id=None, nome='Org X'):
        self.id = 1
        self.nome = nome
        self.stripe_customer_id = stripe_customer_id
        self.stripe_subscription_id = stripe_subscription_id
        self.subscription_status = 'inactive'
        self.current_period_end = None


def make_unix(dt: datetime) -> int:
    return int(dt.timestamp())


class BillingServiceTests(unittest.TestCase):
    def setUp(self):
        os.environ['STRIPE_API_KEY'] = 'sk_test_dummy'
        # Redirecionar db do serviço para um dummy que não toca no banco real
        self._orig_db = bs.db
        bs.db = DummyDB()

    def tearDown(self):
        bs.db = self._orig_db

    @patch('app_core.services.billing_service.stripe')
    def test_active_subscription_snapshot(self, stripe):
        now = datetime.utcnow()
        cpe_start = make_unix(now - timedelta(days=15))
        cpe_end = make_unix(now + timedelta(days=15))

        org = DummyOrg(stripe_customer_id='cus_123', stripe_subscription_id='sub_123', nome='Minha Org')

        # checkout session (não usado aqui)
        stripe.checkout.Session.retrieve.return_value = {}

        # Customer
        stripe.Customer.retrieve.return_value = {'name': 'Comprador Teste', 'email': 'buyer@example.com'}

        # Subscription
        stripe.Subscription.retrieve.return_value = {
            'id': 'sub_123',
            'status': 'active',
            'current_period_start': cpe_start,
            'current_period_end': cpe_end,
            'items': {
                'data': [{
                    'price': {
                        'unit_amount': 2990,
                        'currency': 'brl',
                        'product': 'prod_123',
                        'recurring': {'interval': 'month', 'interval_count': 1},
                        'nickname': 'Plano Mensal'
                    }
                }]
            },
            'latest_invoice': {
                'payment_intent': {'status': 'succeeded'},
                'status': 'paid'
            }
        }

        # Product
        stripe.Product.retrieve.return_value = {'id': 'prod_123', 'name': 'Produto X'}

        # Upcoming invoice
        stripe.Invoice.upcoming.return_value = {
            'next_payment_attempt': cpe_end,
            'total': 2990,
            'currency': 'brl',
            'hosted_invoice_url': 'https://stripe.test/inv_upcoming'
        }

        # Paid invoices
        stripe.Invoice.list.return_value = SimpleNamespace(data=[{
            'created': cpe_start,
            'total': 2990,
            'currency': 'brl',
            'status': 'paid',
            'hosted_invoice_url': 'https://stripe.test/inv_1'
        }])

        snap = bs.build_billing_snapshot(org, session_id=None, locale='pt')

        self.assertEqual(snap['customer_name'], 'Comprador Teste')
        self.assertEqual(snap['plan_amount'], 2990)
        self.assertEqual(snap['plan_currency'], 'brl')
        self.assertTrue(snap['status_is_active'])
        self.assertEqual(snap['status_label'], 'Ativo')
        self.assertIn('Plano', snap.get('display_plan_name') or '')  # nickname
        self.assertEqual(snap['payment_status'], 'Pago')
        self.assertIsNotNone(snap['renewal_fmt'])
        self.assertGreater(len(snap['invoices']), 0)

    @patch('app_core.services.billing_service.stripe')
    def test_trialing_subscription_translations(self, stripe):
        now = datetime.utcnow()
        org = DummyOrg('cus_abc', 'sub_trial')

        stripe.Customer.retrieve.return_value = {'name': 'User', 'email': 'u@e.com'}
        stripe.Subscription.retrieve.return_value = {
            'id': 'sub_trial',
            'status': 'trialing',
            'current_period_start': make_unix(now - timedelta(days=3)),
            'current_period_end': make_unix(now + timedelta(days=11)),
            'items': {'data': [{'price': {'unit_amount': 1000, 'currency': 'usd', 'product': 'prod', 'recurring': {'interval': 'month', 'interval_count': 1}}}]},
            'latest_invoice': {'status': 'open'}
        }
        stripe.Product.retrieve.return_value = {'name': 'Prod'}
        stripe.Invoice.upcoming.return_value = None
        stripe.Invoice.list.return_value = SimpleNamespace(data=[])

        snap = bs.build_billing_snapshot(org, locale='pt')

        self.assertTrue(snap['status_is_active'])  # trial conta como ativo para acesso
        self.assertEqual(snap['status_label'], 'Em avaliação')
        # payment status traduzido
        self.assertIn(snap['payment_status'], ('Aberta', 'Pago', 'Rascunho', 'Incoletável', 'Anulada', None))

    @patch('app_core.services.billing_service.stripe')
    def test_renewal_fallback_from_org_period_end(self, stripe):
        org = DummyOrg('cus_x')
        org.current_period_end = datetime.utcnow() + timedelta(days=9)
        # Sem assinatura/invoices, forçar renewal_fmt a cair no current_period_end
        stripe.Customer.retrieve.return_value = {'name': 'OrgName'}
        stripe.Subscription.list.return_value = SimpleNamespace(data=[])
        stripe.Invoice.upcoming.side_effect = Exception('no upcoming')
        stripe.Invoice.list.return_value = SimpleNamespace(data=[])

        snap = bs.build_billing_snapshot(org, locale='pt')
        self.assertIsNotNone(snap['renewal_fmt'])

    @patch('app_core.services.billing_service.stripe')
    def test_customer_from_session_updates_org_customer_id(self, stripe):
        org = DummyOrg(None, None)
        # checkout session com customer embedado
        stripe.checkout.Session.retrieve.return_value = {
            'id': 'cs_test',
            'customer': {'id': 'cus_new', 'name': 'Buyer', 'email': 'b@ex.com'}
        }
        # chamadas seguintes
        stripe.Customer.retrieve.return_value = {'name': 'Buyer', 'email': 'b@ex.com'}
        stripe.Subscription.list.return_value = SimpleNamespace(data=[])
        stripe.Invoice.upcoming.side_effect = Exception('no upcoming')
        stripe.Invoice.list.return_value = SimpleNamespace(data=[])

        snap = bs.build_billing_snapshot(org, session_id='cs_test', locale='pt')
        self.assertEqual(org.stripe_customer_id, 'cus_new')
        self.assertEqual(snap['customer_name'], 'Buyer')


if __name__ == '__main__':
    unittest.main()



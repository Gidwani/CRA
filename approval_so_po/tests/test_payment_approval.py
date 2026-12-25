from odoo.addons.account.tests.common import AccountTestInvoicingCommon
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged


@tagged('post_install', '-at_install')
class TestPaymentApproval(AccountTestInvoicingCommon):

    @classmethod
    def get_default_groups(cls):
        return super().get_default_groups() | cls.quick_ref('approval_so_po.group_payment_manager')

    def _create_payment(self, inbound=True):
        method = self.inbound_payment_method_line if inbound else self.outbound_payment_method_line
        return self.env['account.payment'].create({
            'amount': 6825.0,
            'payment_type': 'inbound' if inbound else 'outbound',
            'partner_type': 'customer' if inbound else 'supplier',
            'partner_id': self.partner_a.id,
            'journal_id': method.journal_id.id,
            'payment_method_line_id': method.id,
        })

    def test_approve_customer_receipt_once(self):
        payment = self._create_payment()
        payment.action_post()
        self.assertEqual(payment.state, 'manager')
        self.assertFalse(payment.move_id)
        payment.action_manager_approve()
        self.assertEqual(payment.state, 'in_process')
        self.assertEqual(payment.move_id.state, 'posted')
        with self.assertRaises(UserError):
            payment.action_manager_approve()
        self.assertEqual(self.env['account.move'].search_count([
            ('origin_payment_id', '=', payment.id),
        ]), 1)

    def test_vendor_payment_reuses_draft_entry(self):
        payment = self._create_payment(inbound=False)
        payment._generate_journal_entry()
        entry = payment.move_id
        self.assertEqual(entry.state, 'draft')
        payment.action_post()
        payment.action_manager_approve()
        self.assertEqual(payment.move_id, entry)
        self.assertEqual(entry.state, 'posted')

    def test_approval_requires_payment_manager(self):
        payment = self._create_payment()
        payment.action_post()
        with self.assertRaises(AccessError):
            payment.with_user(self.simple_accountman).action_manager_approve()
        self.assertEqual(payment.state, 'manager')
        self.assertFalse(payment.move_id)

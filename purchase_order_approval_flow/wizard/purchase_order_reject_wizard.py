from odoo import _, fields, models
from odoo.exceptions import UserError


class PurchaseOrderRejectWizard(models.TransientModel):
    _name = 'purchase.order.reject.wizard'
    _description = 'Purchase Order Reject Wizard'

    purchase_order_id = fields.Many2one('purchase.order', required=True, readonly=True)
    reason = fields.Text(string='Rejection Reason', required=True)

    def action_reject(self):
        self.ensure_one()
        if not self.reason.strip():
            raise UserError(_('Rejection reason is required.'))
        self.purchase_order_id.action_set_rejected(self.reason.strip())
        return {'type': 'ir.actions.act_window_close'}

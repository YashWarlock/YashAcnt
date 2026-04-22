from odoo import _, api, fields, models
from odoo.exceptions import UserError


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    approval_type = fields.Selection(
        selection=[('goods', 'Goods'), ('service', 'Service')],
        string='PO Type',
        required=True,
        default='goods',
        tracking=True,
    )
    approval_state = fields.Selection(
        selection=[
            ('draft', 'Draft'),
            ('waiting_level1', 'Waiting Level 1 Approval'),
            ('waiting_finance', 'Waiting Finance Approval'),
            ('waiting_admin', 'Waiting Admin Head Approval'),
            ('approved', 'Approved'),
            ('rejected', 'Rejected'),
        ],
        string='Approval State',
        default='draft',
        tracking=True,
        copy=False,
    )
    rejection_reason = fields.Text(string='Rejection Reason', readonly=True, copy=False, tracking=True)

    def _check_role_for_state(self):
        self.ensure_one()
        user = self.env.user
        if self.approval_state == 'waiting_level1' and not user.has_group('purchase_order_approval_flow.group_po_level1_approver'):
            raise UserError(_('Only Level 1 Approver can approve this stage.'))
        if self.approval_state == 'waiting_finance' and not user.has_group('purchase_order_approval_flow.group_po_finance_approver'):
            raise UserError(_('Only Finance can approve this stage.'))
        if self.approval_state == 'waiting_admin' and not user.has_group('purchase_order_approval_flow.group_po_admin_head'):
            raise UserError(_('Only Admin Head can approve this stage.'))

    def _users_for_group(self, xml_id):
        group = self.env.ref(xml_id, raise_if_not_found=False)
        return group.users if group else self.env['res.users']

    def _notify_users(self, users, summary):
        users = users.filtered(lambda u: u.partner_id)
        if not users:
            return
        for user in users:
            self.activity_schedule(
                'mail.mail_activity_data_todo',
                user_id=user.id,
                summary=summary,
                note=summary,
            )
        self.message_post(
            body=summary,
            partner_ids=users.mapped('partner_id').ids,
            message_type='comment',
            subtype_xmlid='mail.mt_comment',
        )

    def _transition_and_notify(self, new_state):
        self.ensure_one()
        self.approval_state = new_state

        if new_state == 'waiting_level1':
            self._notify_users(self._users_for_group('purchase_order_approval_flow.group_po_level1_approver'),
                               _('PO %s is waiting for Level 1 approval.') % self.name)
        elif new_state == 'waiting_finance':
            self._notify_users(self._users_for_group('purchase_order_approval_flow.group_po_finance_approver'),
                               _('PO %s is waiting for Finance approval.') % self.name)
        elif new_state == 'waiting_admin':
            self._notify_users(self._users_for_group('purchase_order_approval_flow.group_po_admin_head'),
                               _('PO %s is waiting for Admin Head approval.') % self.name)
        elif new_state == 'approved':
            self._notify_users(self.create_uid, _('PO %s has been approved.') % self.name)

    def action_submit_for_approval(self):
        for order in self:
            if order.approval_state not in ('draft', 'rejected'):
                raise UserError(_('Only draft or rejected purchase orders can be submitted.'))
            order.rejection_reason = False
            next_state = 'waiting_level1' if order.approval_type == 'goods' else 'waiting_finance'
            order.message_post(body=_('PO submitted for approval by %s.') % self.env.user.display_name)
            order._transition_and_notify(next_state)

    def action_approve_stage(self):
        for order in self:
            if order.approval_state not in ('waiting_level1', 'waiting_finance', 'waiting_admin'):
                raise UserError(_('This purchase order is not waiting for approval.'))
            order._check_role_for_state()

            current_state = order.approval_state
            if current_state == 'waiting_level1':
                order._transition_and_notify('waiting_finance')
            elif current_state == 'waiting_finance':
                order._transition_and_notify('waiting_admin')
            elif current_state == 'waiting_admin':
                order._transition_and_notify('approved')
                super(PurchaseOrder, order).button_confirm()

            order.message_post(
                body=_('Stage %s approved by %s.') % (dict(order._fields['approval_state'].selection).get(current_state), self.env.user.display_name)
            )

    def action_open_reject_wizard(self):
        self.ensure_one()
        if self.approval_state not in ('waiting_level1', 'waiting_finance', 'waiting_admin'):
            raise UserError(_('Only purchase orders in approval stages can be rejected.'))
        return {
            'name': _('Reject Purchase Order'),
            'type': 'ir.actions.act_window',
            'res_model': 'purchase.order.reject.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_purchase_order_id': self.id},
        }

    def action_set_rejected(self, reason):
        self.ensure_one()
        self._check_role_for_state()
        self.write({
            'approval_state': 'rejected',
            'rejection_reason': reason,
        })
        self.message_post(body=_('PO rejected by %s. Reason: %s') % (self.env.user.display_name, reason))
        self._notify_users(self.create_uid, _('PO %s has been rejected. Reason: %s') % (self.name, reason))

    def button_confirm(self):
        for order in self:
            if order.approval_state != 'approved':
                raise UserError(_('You can only confirm a PO after final approval.'))
        return super().button_confirm()

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            vals.setdefault('approval_state', 'draft')
        return super().create(vals_list)

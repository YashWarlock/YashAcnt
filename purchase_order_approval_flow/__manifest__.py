{
    'name': 'Purchase Order Approval Flow',
    'version': '19.0.1.0.0',
    'summary': 'Multi-step purchase order approval with rejection reason and audit chatter',
    'category': 'Purchases',
    'depends': ['purchase', 'mail'],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'views/purchase_order_views.xml',
        'wizard/purchase_order_reject_wizard_views.xml',
    ],
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}

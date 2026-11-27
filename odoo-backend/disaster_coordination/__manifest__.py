# -*- coding: utf-8 -*-
{
    'name': 'Disaster Response & Emergency Coordination Platform',
    'version': '18.0.1.0.0',
    'category': 'Humanitarian / Public Safety',
    'summary': 'Coordinate disaster rescue, triage, spatial clustering, inventory matching, and responder dispatch.',
    'description': """
Global Disaster Response Coordination Platform (Global Help Network)
====================================================================
- Automated Multi-Factor Triage Engine (0-100 score)
- Spatial & Temporal Incident Clustering Engine (150m radius, 3h auto-grouping, centroid calculation)
- Multi-Organization Security Isolation & Tenant Partitioning
- Field Responder Roster & Outbox Synchronization
- Relief Inventory Stockpile Management (Cold Chain capable)
- 30-Day PII Auto-Anonymization Retention Cron (SHA-256 phone hash, 2-decimal GPS fuzzing, landmark redaction)
- REST / JSON API Controllers & Inbound SMS Telecom Webhooks
- Public Information Map Layers (GeoJSON Shelters, Water Points, Hazards)
    """,
    'author': 'Global Help Network Team',
    'website': 'https://help-network.org',
    'license': 'LGPL-3',
    'depends': ['base', 'hr', 'stock', 'web'],
    'data': [
        'security/disaster_security.xml',
        'security/ir.model.access.csv',
        'data/disaster_sequence.xml',
        'data/disaster_cron.xml',
        'views/disaster_request_views.xml',
        'views/disaster_incident_views.xml',
        'views/disaster_responder_views.xml',
        'views/disaster_resource_views.xml',
        'views/disaster_organization_views.xml',
        'views/disaster_audit_log_views.xml',
        'views/menu_views.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
}

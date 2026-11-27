# -*- coding: utf-8 -*-
"""
Base Abstract SMS Carrier Adapter Interface.
Strategy Pattern for multi-telecom routing and delivery.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional

class BaseSmsAdapter(ABC):
    """
    Abstract interface for SMS telecom carrier integrations.
    """
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}

    @abstractmethod
    async def send_sms(self, to_phone: str, message: str, **kwargs) -> Dict[str, Any]:
        """
        Sends outbound SMS to recipient phone number.
        Returns: { 'success': bool, 'message_id': str, 'status': str, 'error': Optional[str] }
        """
        pass

    @abstractmethod
    def parse_inbound_webhook(self, payload: Dict[str, Any], headers: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        """
        Standardizes carrier webhook payload into { 'from': str, 'body': str, 'message_id': str }.
        """
        pass

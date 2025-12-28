"""
Automation repository for Firestore database operations.
"""

from typing import Optional, List
from datetime import datetime
from google.cloud.firestore_v1.base_client import BaseClient

from app.models.automation import AutomationRule
from app.schemas.automation import AutomationRuleCreate, AutomationRuleUpdate
from app.core.database import AUTOMATIONS_COLLECTION, get_next_id


class AutomationRepository:
    """Repository for AutomationRule model Firestore operations"""
    
    def __init__(self, db: BaseClient):
        self.db = db
        self.collection = db.collection(AUTOMATIONS_COLLECTION)
    
    async def create(self, rule_data: AutomationRuleCreate, home_id: int) -> AutomationRule:
        """
        Create a new automation rule.
        
        Args:
            rule_data: Rule creation data
            home_id: Home ID that owns this rule
            
        Returns:
            Created automation rule
        """
        # Get next ID
        rule_id = await get_next_id(AUTOMATIONS_COLLECTION)
        
        # Convert actions to dicts
        actions = [{"type": a.type, "value": a.value} for a in rule_data.actions]
        
        rule = AutomationRule(
            id=rule_id,
            name=rule_data.name,
            home_id=home_id,
            room_id=rule_data.room_id,
            is_enabled=True,
            trigger_type=rule_data.trigger_type,
            trigger_sensor=rule_data.trigger_sensor,
            trigger_operator=rule_data.trigger_operator,
            trigger_value=rule_data.trigger_value,
            schedule_time=rule_data.schedule_time,
            schedule_days=rule_data.schedule_days,
            actions=actions,
            created_at=datetime.utcnow()
        )
        
        # Save to Firestore
        self.collection.document(str(rule_id)).set(rule.to_dict())
        
        return rule
    
    async def get_by_id(self, rule_id: int) -> Optional[AutomationRule]:
        """Get automation rule by ID"""
        doc = self.collection.document(str(rule_id)).get()
        if doc.exists:
            return AutomationRule.from_dict(doc.to_dict())
        return None
    
    async def list_by_home(self, home_id: int) -> List[AutomationRule]:
        """Get all automation rules for a home"""
        rules = []
        docs = self.collection.where("home_id", "==", home_id).stream()
        for doc in docs:
            rules.append(AutomationRule.from_dict(doc.to_dict()))
        return rules
    
    async def list_enabled_rules(self) -> List[AutomationRule]:
        """Get all enabled automation rules (for background evaluation)"""
        rules = []
        docs = self.collection.where("is_enabled", "==", True).stream()
        for doc in docs:
            rules.append(AutomationRule.from_dict(doc.to_dict()))
        return rules
    
    async def update(self, rule_id: int, rule_data: AutomationRuleUpdate) -> Optional[AutomationRule]:
        """
        Update an automation rule.
        
        Returns:
            Updated rule or None if not found
        """
        doc_ref = self.collection.document(str(rule_id))
        doc = doc_ref.get()
        
        if not doc.exists:
            return None
        
        rule = AutomationRule.from_dict(doc.to_dict())
        
        # Update fields if provided
        if rule_data.name is not None:
            rule.name = rule_data.name
        if rule_data.is_enabled is not None:
            rule.is_enabled = rule_data.is_enabled
        if rule_data.trigger_type is not None:
            rule.trigger_type = rule_data.trigger_type
        if rule_data.trigger_sensor is not None:
            rule.trigger_sensor = rule_data.trigger_sensor
        if rule_data.trigger_operator is not None:
            rule.trigger_operator = rule_data.trigger_operator
        if rule_data.trigger_value is not None:
            rule.trigger_value = rule_data.trigger_value
        if rule_data.schedule_time is not None:
            rule.schedule_time = rule_data.schedule_time
        if rule_data.schedule_days is not None:
            rule.schedule_days = rule_data.schedule_days
        if rule_data.actions is not None:
            rule.actions = [{"type": a.type, "value": a.value} for a in rule_data.actions]
        
        rule.updated_at = datetime.utcnow()
        
        doc_ref.set(rule.to_dict())
        
        return rule
    
    async def toggle_enabled(self, rule_id: int, is_enabled: bool) -> Optional[AutomationRule]:
        """Toggle rule enabled state"""
        doc_ref = self.collection.document(str(rule_id))
        doc = doc_ref.get()
        
        if not doc.exists:
            return None
        
        rule = AutomationRule.from_dict(doc.to_dict())
        rule.is_enabled = is_enabled
        rule.updated_at = datetime.utcnow()
        
        doc_ref.set(rule.to_dict())
        
        return rule
    
    async def update_last_triggered(
        self, 
        rule_id: int, 
        result: str,
        increment_count: bool = True
    ) -> None:
        """Update rule's last triggered timestamp and result"""
        doc_ref = self.collection.document(str(rule_id))
        doc = doc_ref.get()
        
        if not doc.exists:
            return
        
        rule = AutomationRule.from_dict(doc.to_dict())
        rule.last_triggered = datetime.utcnow()
        rule.last_result = result
        if increment_count:
            rule.trigger_count += 1
        
        doc_ref.set(rule.to_dict())
    
    async def delete(self, rule_id: int) -> bool:
        """
        Delete an automation rule.
        
        Returns:
            True if deleted, False if not found
        """
        doc_ref = self.collection.document(str(rule_id))
        doc = doc_ref.get()
        
        if not doc.exists:
            return False
        
        doc_ref.delete()
        return True

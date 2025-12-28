"""
Automation Service - Rule Evaluation Engine

Handles automation rule CRUD operations and periodic rule evaluation.
"""

import asyncio
from datetime import datetime
from typing import List, Dict, Any, Optional
from loguru import logger
from google.cloud.firestore_v1.base_client import BaseClient

from app.models.automation import AutomationRule
from app.schemas.automation import AutomationRuleCreate, AutomationRuleUpdate
from app.repositories.automation_repository import AutomationRepository
from app.services.device_service import DeviceService
from app.services.servo_state import should_send_servo_command
from app.integrations.thingsboard_service import get_thingsboard_service, ThingsBoardError


# Rule evaluation interval in seconds
RULE_EVALUATION_INTERVAL = 10

# Track last schedule trigger to prevent multiple triggers per minute
_last_schedule_triggers: Dict[int, datetime] = {}


class AutomationService:
    """Service for automation rule management and evaluation"""
    
    def __init__(self, db: BaseClient):
        self.db = db
        self.repository = AutomationRepository(db)
        self.device_service = DeviceService(db)
    
    # ==========================================
    # CRUD Operations
    # ==========================================
    
    async def create_rule(self, rule_data: AutomationRuleCreate, home_id: int) -> AutomationRule:
        """Create a new automation rule"""
        return await self.repository.create(rule_data, home_id)
    
    async def get_rule(self, rule_id: int) -> Optional[AutomationRule]:
        """Get a rule by ID"""
        return await self.repository.get_by_id(rule_id)
    
    async def list_home_rules(self, home_id: int) -> List[AutomationRule]:
        """List all rules for a home"""
        return await self.repository.list_by_home(home_id)
    
    async def update_rule(self, rule_id: int, rule_data: AutomationRuleUpdate) -> Optional[AutomationRule]:
        """Update a rule"""
        return await self.repository.update(rule_id, rule_data)
    
    async def toggle_rule(self, rule_id: int, is_enabled: bool) -> Optional[AutomationRule]:
        """Toggle rule enabled state"""
        return await self.repository.toggle_enabled(rule_id, is_enabled)
    
    async def delete_rule(self, rule_id: int) -> bool:
        """Delete a rule"""
        return await self.repository.delete(rule_id)
    
    async def verify_rule_ownership(self, rule_id: int, home_id: int) -> AutomationRule:
        """Verify that a rule belongs to the specified home"""
        from fastapi import HTTPException, status
        
        rule = await self.repository.get_by_id(rule_id)
        if not rule:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Automation rule not found"
            )
        if rule.home_id != home_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Rule does not belong to this home"
            )
        return rule
    
    # ==========================================
    # Rule Evaluation Engine
    # ==========================================
    
    def evaluate_condition(
        self, 
        rule: AutomationRule, 
        telemetry: Dict[str, Any]
    ) -> bool:
        """
        Evaluate if a rule's condition is met based on telemetry.
        
        Args:
            rule: The automation rule to evaluate
            telemetry: Current telemetry data from the device
            
        Returns:
            True if condition is met, False otherwise
        """
        if rule.trigger_type == "schedule":
            return self._check_schedule(rule)
        
        # Get the sensor value from telemetry
        sensor_key = rule.trigger_sensor
        if not sensor_key:
            return False
        
        # Map our sensor names to telemetry keys
        sensor_mapping = {
            "smoke_level": "smoke",
            "flame_status": "fire",
            "temperature": "temperature",
            "humidity": "humidity",
            "motion_status": "motion",
        }
        
        mapped_key = sensor_mapping.get(sensor_key, sensor_key)
        sensor_value = telemetry.get(mapped_key)
        
        if sensor_value is None:
            return False
        
        trigger_value = rule.trigger_value
        operator = rule.trigger_operator
        
        # Handle boolean/state comparisons
        if rule.trigger_type == "state_change":
            # For boolean values like fire, motion
            if isinstance(sensor_value, bool):
                expected = trigger_value.lower() in ("true", "flame_detected", "motion_detected", "1", "on")
                if operator == "eq":
                    return sensor_value == expected
                elif operator == "neq":
                    return sensor_value != expected
            # For string state values
            else:
                if operator == "eq":
                    return str(sensor_value).upper() == str(trigger_value).upper()
                elif operator == "neq":
                    return str(sensor_value).upper() != str(trigger_value).upper()
        
        # Handle numeric threshold comparisons
        try:
            sensor_num = float(sensor_value)
            threshold_num = float(trigger_value)
            
            if operator == "gt":
                return sensor_num > threshold_num
            elif operator == "gte":
                return sensor_num >= threshold_num
            elif operator == "lt":
                return sensor_num < threshold_num
            elif operator == "lte":
                return sensor_num <= threshold_num
            elif operator == "eq":
                return sensor_num == threshold_num
            elif operator == "neq":
                return sensor_num != threshold_num
        except (ValueError, TypeError):
            logger.warning(f"Could not compare values: {sensor_value} {operator} {trigger_value}")
            return False
        
        return False
    
    def _check_schedule(self, rule: AutomationRule) -> bool:
        """Check if a schedule-based rule should trigger now"""
        global _last_schedule_triggers
        
        if not rule.schedule_time or not rule.schedule_days:
            return False
        
        now = datetime.now()
        
        # Check if already triggered this minute
        last_trigger = _last_schedule_triggers.get(rule.id)
        if last_trigger and (now - last_trigger).total_seconds() < 60:
            return False
        
        # Check day of week
        day_names = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
        current_day = day_names[now.weekday()]
        if current_day not in rule.schedule_days:
            return False
        
        # Check time (within 1 minute tolerance for polling interval)
        try:
            schedule_hour, schedule_minute = map(int, rule.schedule_time.split(":"))
            if now.hour == schedule_hour and now.minute == schedule_minute:
                _last_schedule_triggers[rule.id] = now
                return True
        except ValueError:
            logger.error(f"Invalid schedule time format: {rule.schedule_time}")
        
        return False
    
    async def execute_actions(
        self, 
        rule: AutomationRule, 
        device_id: str
    ) -> Dict[str, Any]:
        """
        Execute the actions defined in a rule.
        
        Args:
            rule: The automation rule
            device_id: ThingsBoard device ID to send commands to
            
        Returns:
            Dict with execution results
        """
        tb_service = get_thingsboard_service()
        results = []
        
        for action in rule.actions:
            action_type = action.get("type")
            action_value = action.get("value")
            
            try:
                if action_type == "light":
                    state = action_value.lower() == "on"
                    await tb_service.set_light(state, device_id)
                    results.append({"type": "light", "state": action_value, "success": True})
                    logger.info(f"Rule '{rule.name}': Light set to {action_value}")
                
                elif action_type == "buzzer":
                    state = action_value.lower() == "on"
                    await tb_service.set_buzzer(state, device_id)
                    results.append({"type": "buzzer", "state": action_value, "success": True})
                    logger.info(f"Rule '{rule.name}': Buzzer set to {action_value}")
                
                elif action_type == "servo":
                    angle = int(action_value)

                    # Safeguard: avoid spamming the same servo angle repeatedly during rule re-evaluation.
                    # This helps prevent jitter/unintended "snap back" behavior.
                    if should_send_servo_command(device_id, angle, min_interval_seconds=2.0):
                        await tb_service.set_servo(angle, device_id)
                        results.append({"type": "servo", "angle": angle, "success": True})
                        logger.info(f"Rule '{rule.name}': Servo set to {angle}°")
                    else:
                        results.append({"type": "servo", "angle": angle, "success": True, "skipped": True})
                        logger.debug(f"Rule '{rule.name}': Skipped duplicate servo command ({angle}°)")
                
            except ThingsBoardError as e:
                logger.error(f"Failed to execute action {action_type}: {e}")
                results.append({"type": action_type, "success": False, "error": str(e)})
            except Exception as e:
                logger.error(f"Unexpected error executing action {action_type}: {e}")
                results.append({"type": action_type, "success": False, "error": str(e)})
        
        return {"actions": results, "success": all(r.get("success") for r in results)}
    
    async def evaluate_single_rule(self, rule: AutomationRule) -> Dict[str, Any]:
        """
        Evaluate and potentially execute a single rule.
        
        Returns:
            Dict with evaluation result
        """
        try:
            # Get device for this rule's room
            device = await self.device_service.get_room_device(rule.room_id)
            if not device:
                logger.debug(f"Rule '{rule.name}': No device found for room {rule.room_id}")
                return {"evaluated": False, "reason": "no_device"}
            
            # Get current telemetry
            tb_service = get_thingsboard_service()
            from app.routers.telemetry import transform_telemetry
            
            raw_telemetry = await tb_service.get_latest_telemetry(device.device_id)
            telemetry = transform_telemetry(raw_telemetry)
            telemetry_dict = telemetry.model_dump()
            
            # Evaluate condition
            condition_met = self.evaluate_condition(rule, telemetry_dict)
            
            if condition_met:
                logger.info(f"Rule '{rule.name}' condition met, executing actions...")
                result = await self.execute_actions(rule, device.device_id)
                
                # Update audit trail
                await self.repository.update_last_triggered(
                    rule.id, 
                    "success" if result["success"] else "failed"
                )
                
                return {
                    "evaluated": True,
                    "condition_met": True,
                    "actions_executed": result["actions"],
                    "success": result["success"]
                }
            
            return {"evaluated": True, "condition_met": False}
            
        except ThingsBoardError as e:
            logger.error(f"ThingsBoard error evaluating rule '{rule.name}': {e}")
            return {"evaluated": False, "reason": "thingsboard_error", "error": str(e)}
        except Exception as e:
            logger.error(f"Error evaluating rule '{rule.name}': {e}")
            return {"evaluated": False, "reason": "error", "error": str(e)}


async def run_rule_evaluation_loop(db: BaseClient):
    """
    Background task that periodically evaluates all enabled rules.
    
    This runs every RULE_EVALUATION_INTERVAL seconds and:
    1. Fetches all enabled rules
    2. Gets current telemetry for each rule's device
    3. Evaluates conditions
    4. Executes actions if conditions are met
    """
    logger.info(f"Starting rule evaluation loop (interval: {RULE_EVALUATION_INTERVAL}s)")
    
    service = AutomationService(db)
    
    while True:
        try:
            # Get all enabled rules
            rules = await service.repository.list_enabled_rules()
            
            if rules:
                logger.debug(f"Evaluating {len(rules)} enabled rules...")
                
                # Evaluate each rule
                for rule in rules:
                    await service.evaluate_single_rule(rule)
            
        except Exception as e:
            logger.error(f"Error in rule evaluation loop: {e}")
        
        # Wait before next evaluation
        await asyncio.sleep(RULE_EVALUATION_INTERVAL)

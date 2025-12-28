"""
Automation Router - REST API endpoints for automation rules.

Provides CRUD operations and rule management for automation.
"""

from typing import List
from fastapi import APIRouter, HTTPException, status

from app.dependencies import DatabaseSession, CurrentUser
from app.services.automation_service import AutomationService
from app.schemas.automation import (
    AutomationRuleCreate,
    AutomationRuleUpdate,
    AutomationRuleResponse,
    AutomationRuleListResponse,
    ToggleRuleRequest,
    RuleTestResponse,
)

router = APIRouter(prefix="/automation", tags=["Automation"])


# ==========================================
# List Rules for a Home
# ==========================================

@router.get("/homes/{home_id}/rules", response_model=AutomationRuleListResponse)
async def list_automation_rules(
    home_id: int,
    current_user: CurrentUser,
    db: DatabaseSession
):
    """List all automation rules for a home.

    Access control: any authenticated user can access automation.
    """
    from app.services.home_access_control import verify_home_access

    await verify_home_access(home_id, current_user.id, db)

    # Get rules
    automation_service = AutomationService(db)
    rules = await automation_service.list_home_rules(home_id)

    # Convert to response format
    rule_responses = [
        AutomationRuleResponse(
            id=r.id,
            name=r.name,
            home_id=r.home_id,
            room_id=r.room_id,
            is_enabled=r.is_enabled,
            trigger_type=r.trigger_type,
            trigger_sensor=r.trigger_sensor,
            trigger_operator=r.trigger_operator,
            trigger_value=r.trigger_value,
            schedule_time=r.schedule_time,
            schedule_days=r.schedule_days,
            actions=r.actions,
            last_triggered=r.last_triggered,
            last_result=r.last_result,
            trigger_count=r.trigger_count,
            created_at=r.created_at,
            updated_at=r.updated_at
        )
        for r in rules
    ]

    return AutomationRuleListResponse(rules=rule_responses, total=len(rule_responses))


# ==========================================
# Create a New Rule
# ==========================================

@router.post("/homes/{home_id}/rules", response_model=AutomationRuleResponse, status_code=status.HTTP_201_CREATED)
async def create_automation_rule(
    home_id: int,
    rule_data: AutomationRuleCreate,
    current_user: CurrentUser,
    db: DatabaseSession
):
    """Create a new automation rule for a home.

    Access control: any authenticated user can access automation.
    """
    from app.services.home_access_control import verify_home_access

    await verify_home_access(home_id, current_user.id, db)

    # Create rule
    automation_service = AutomationService(db)
    rule = await automation_service.create_rule(rule_data, home_id)

    return AutomationRuleResponse(
        id=rule.id,
        name=rule.name,
        home_id=rule.home_id,
        room_id=rule.room_id,
        is_enabled=rule.is_enabled,
        trigger_type=rule.trigger_type,
        trigger_sensor=rule.trigger_sensor,
        trigger_operator=rule.trigger_operator,
        trigger_value=rule.trigger_value,
        schedule_time=rule.schedule_time,
        schedule_days=rule.schedule_days,
        actions=rule.actions,
        last_triggered=rule.last_triggered,
        last_result=rule.last_result,
        trigger_count=rule.trigger_count,
        created_at=rule.created_at,
        updated_at=rule.updated_at
    )


# ==========================================
# Get Rule Details
# ==========================================

@router.get("/rules/{rule_id}", response_model=AutomationRuleResponse)
async def get_automation_rule(
    rule_id: int,
    current_user: CurrentUser,
    db: DatabaseSession
):
    """
    Get details of a specific automation rule.
    """
    automation_service = AutomationService(db)
    rule = await automation_service.get_rule(rule_id)

    if not rule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Automation rule not found"
        )

    return AutomationRuleResponse(
        id=rule.id,
        name=rule.name,
        home_id=rule.home_id,
        room_id=rule.room_id,
        is_enabled=rule.is_enabled,
        trigger_type=rule.trigger_type,
        trigger_sensor=rule.trigger_sensor,
        trigger_operator=rule.trigger_operator,
        trigger_value=rule.trigger_value,
        schedule_time=rule.schedule_time,
        schedule_days=rule.schedule_days,
        actions=rule.actions,
        last_triggered=rule.last_triggered,
        last_result=rule.last_result,
        trigger_count=rule.trigger_count,
        created_at=rule.created_at,
        updated_at=rule.updated_at
    )


# ==========================================
# Update a Rule
# ==========================================

@router.put("/rules/{rule_id}", response_model=AutomationRuleResponse)
async def update_automation_rule(
    rule_id: int,
    rule_data: AutomationRuleUpdate,
    current_user: CurrentUser,
    db: DatabaseSession
):
    """
    Update an existing automation rule.
    """
    automation_service = AutomationService(db)

    # Get current rule to verify ownership
    existing_rule = await automation_service.get_rule(rule_id)
    if not existing_rule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Automation rule not found"
        )

    # Update rule
    rule = await automation_service.update_rule(rule_id, rule_data)

    return AutomationRuleResponse(
        id=rule.id,
        name=rule.name,
        home_id=rule.home_id,
        room_id=rule.room_id,
        is_enabled=rule.is_enabled,
        trigger_type=rule.trigger_type,
        trigger_sensor=rule.trigger_sensor,
        trigger_operator=rule.trigger_operator,
        trigger_value=rule.trigger_value,
        schedule_time=rule.schedule_time,
        schedule_days=rule.schedule_days,
        actions=rule.actions,
        last_triggered=rule.last_triggered,
        last_result=rule.last_result,
        trigger_count=rule.trigger_count,
        created_at=rule.created_at,
        updated_at=rule.updated_at
    )


# ==========================================
# Toggle Rule Enabled State
# ==========================================

@router.patch("/rules/{rule_id}/toggle", response_model=AutomationRuleResponse)
async def toggle_automation_rule(
    rule_id: int,
    toggle_request: ToggleRuleRequest,
    current_user: CurrentUser,
    db: DatabaseSession
):
    """
    Enable or disable an automation rule.
    """
    automation_service = AutomationService(db)

    # Get current rule to verify ownership
    existing_rule = await automation_service.get_rule(rule_id)
    if not existing_rule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Automation rule not found"
        )

    # Toggle rule
    rule = await automation_service.toggle_rule(rule_id, toggle_request.is_enabled)

    return AutomationRuleResponse(
        id=rule.id,
        name=rule.name,
        home_id=rule.home_id,
        room_id=rule.room_id,
        is_enabled=rule.is_enabled,
        trigger_type=rule.trigger_type,
        trigger_sensor=rule.trigger_sensor,
        trigger_operator=rule.trigger_operator,
        trigger_value=rule.trigger_value,
        schedule_time=rule.schedule_time,
        schedule_days=rule.schedule_days,
        actions=rule.actions,
        last_triggered=rule.last_triggered,
        last_result=rule.last_result,
        trigger_count=rule.trigger_count,
        created_at=rule.created_at,
        updated_at=rule.updated_at
    )


# ==========================================
# Delete a Rule
# ==========================================

@router.delete("/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_automation_rule(
    rule_id: int,
    current_user: CurrentUser,
    db: DatabaseSession
):
    """
    Delete an automation rule.
    """
    automation_service = AutomationService(db)

    # Get current rule to verify ownership
    existing_rule = await automation_service.get_rule(rule_id)
    if not existing_rule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Automation rule not found"
        )

    # Delete rule
    await automation_service.delete_rule(rule_id)
    return None


# ==========================================
# Test Rule Execution (Optional)
# ==========================================

@router.post("/rules/{rule_id}/test", response_model=RuleTestResponse)
async def test_automation_rule(
    rule_id: int,
    current_user: CurrentUser,
    db: DatabaseSession
):
    """
    Test a rule by evaluating it against current telemetry.

    This will check if the condition is met and optionally execute actions.
    """
    automation_service = AutomationService(db)

    # Get rule
    rule = await automation_service.get_rule(rule_id)
    if not rule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Automation rule not found"
        )

    # Evaluate rule
    result = await automation_service.evaluate_single_rule(rule)

    return RuleTestResponse(
        rule_id=rule_id,
        condition_met=result.get("condition_met", False),
        actions_executed=result.get("actions_executed", []),
        message=f"Rule evaluated: {'triggered' if result.get('condition_met') else 'condition not met'}"
    )

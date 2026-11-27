# -*- coding: utf-8 -*-
"""
Unit Tests for Automated Triage Engine Formulation & Boundary Invariants.
Formula: P = clamp(0, 100, S_danger + S_vulnerable + S_needs + S_headcount + S_stale)
"""

import pytest
from datetime import datetime, timedelta

def compute_triage_score(
    immediate_danger: bool = False,
    household_size: int = 1,
    has_elderly: bool = False,
    has_infants: bool = False,
    has_pregnant: bool = False,
    has_disabled: bool = False,
    needs: list = None,
    last_checkin_time: datetime = None,
    current_time: datetime = None
) -> int:
    score = 0
    if needs is None:
        needs = []

    # 1. Immediate Danger (+50)
    if immediate_danger:
        score += 50

    # 2. Vulnerable (+10 each)
    vulnerable_count = sum([has_elderly, has_infants, has_pregnant, has_disabled])
    score += (vulnerable_count * 10)

    # 3. Categorized Needs (capped at 25)
    needs_score = 0
    for need in needs:
        cat = need.get('category')
        storage = need.get('food_storage_type', 'non_perishable')
        if cat == 'medical':
            needs_score += 15
        elif cat == 'water':
            needs_score += 10
        elif cat == 'shelter':
            needs_score += 8
        elif cat == 'food':
            needs_score += 8 if storage == 'refrigerated' else 5
        elif cat == 'clothing':
            needs_score += 3
        elif cat == 'search_rescue':
            needs_score += 20
    score += min(needs_score, 25)

    # 4. Headcount (+2 per person, max 20)
    headcount = max(1, household_size)
    score += min(headcount * 2, 20)

    # 5. Stale Check-in Penalty (+5/hr if > 2h)
    if last_checkin_time:
        now = current_time or datetime.utcnow()
        diff_seconds = (now - last_checkin_time).total_seconds()
        if diff_seconds > 7200:
            diff_hours = diff_seconds / 3600.0
            score += int(diff_hours * 5)

    return max(0, min(100, score))


def test_triage_base_case():
    """Minimal request: no danger, household=1, no vulnerable, no needs"""
    score = compute_triage_score(
        immediate_danger=False,
        household_size=1,
        needs=[]
    )
    # Headcount = 1 * 2 = 2
    assert score == 2


def test_triage_immediate_danger():
    """Request with immediate life threat danger flag (+50)"""
    score = compute_triage_score(
        immediate_danger=True,
        household_size=1
    )
    # 50 + 2 = 52
    assert score == 52


def test_triage_all_vulnerable_members():
    """All 4 vulnerability categories active (+40 pts)"""
    score = compute_triage_score(
        immediate_danger=False,
        household_size=4,
        has_elderly=True,
        has_infants=True,
        has_pregnant=True,
        has_disabled=True
    )
    # Vulnerable: 4 * 10 = 40, Headcount: 4 * 2 = 8 -> Total: 48
    assert score == 48


def test_triage_needs_weight_and_capping():
    """Needs weight accumulation should be capped at 25 pts"""
    needs = [
        {'category': 'medical'},            # 15
        {'category': 'water'},              # 10 -> Sum = 25
        {'category': 'shelter'},            # 8  -> Sum = 33 (capped at 25)
        {'category': 'food', 'food_storage_type': 'refrigerated'}  # 8
    ]
    score = compute_triage_score(
        immediate_danger=False,
        household_size=1,
        needs=needs
    )
    # Needs: 25 + Headcount: 2 = 27
    assert score == 27


def test_triage_family_with_infant_and_medical_danger():
    """
    Specification Invariant 2:
    Family of 4 with infant, medical need, and immediate danger:
    50 (danger) + 10 (infant) + 15 (medical) + 8 (headcount) = 83/100
    """
    score = compute_triage_score(
        immediate_danger=True,
        household_size=4,
        has_infants=True,
        needs=[{'category': 'medical'}]
    )
    assert score == 83


def test_triage_stale_checkin_penalty():
    """Stale check-in: after 4 hours elapsed without check-in -> 4 * 5 = +20 pts"""
    now = datetime(2026, 8, 28, 14, 0, 0)
    checkin_4h_ago = now - timedelta(hours=4)
    
    score = compute_triage_score(
        immediate_danger=False,
        household_size=1,
        last_checkin_time=checkin_4h_ago,
        current_time=now
    )
    # Headcount: 2 + Stale: int(4 * 5) = 20 -> Total: 22
    assert score == 22


def test_triage_checkin_within_grace_period():
    """Check-in within 2 hours receives 0 stale penalty"""
    now = datetime(2026, 8, 28, 14, 0, 0)
    checkin_1h_ago = now - timedelta(hours=1)
    
    score = compute_triage_score(
        immediate_danger=False,
        household_size=1,
        last_checkin_time=checkin_1h_ago,
        current_time=now
    )
    # Headcount: 2 + Stale: 0 -> Total: 2
    assert score == 2


def test_triage_max_clamping_invariant():
    """All maximum factors enabled simultaneously must be clamped strictly to 100"""
    now = datetime(2026, 8, 28, 14, 0, 0)
    checkin_10h_ago = now - timedelta(hours=10)

    score = compute_triage_score(
        immediate_danger=True,       # 50
        has_elderly=True,            # 10
        has_infants=True,            # 10
        has_pregnant=True,           # 10
        has_disabled=True,           # 10
        household_size=20,           # 20
        needs=[
            {'category': 'medical'}, # 15
            {'category': 'water'},   # 10
            {'category': 'search_rescue'} # 20 (capped at 25)
        ],
        last_checkin_time=checkin_10h_ago, # 50
        current_time=now
    )
    # Total sum before clamping = 50 + 40 + 20 + 25 + 50 = 185 -> Clamped to 100
    assert score == 100

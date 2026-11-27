#!/usr/bin/env python3
"""
Master Test Runner for Global Disaster Response Coordination Platform (Global Help Network).

Executes all automated test suites:
1. tests/test_r1_pwa.py
2. tests/test_r2_responder_app.py
3. tests/test_r3_odoo_models_triage.py
4. tests/test_r3_spatial_clustering.py
5. tests/test_r3_surge_sms.py
6. tests/test_r4_public_maps.py
7. tests/test_e2e_scenarios.py

Generates detailed timing, summary metrics, and returns exit code 0 on complete pass.
"""

import os
import sys
import time
import pytest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))

SUITES = [
    ("R1: Zero-Install Reporter PWA", "test_r1_pwa.py"),
    ("R2: Field Responder Mobile App", "test_r2_responder_app.py"),
    ("R3: Odoo Models, Security & Triage", "test_r3_odoo_models_triage.py"),
    ("R3: Spatial & Temporal Clustering", "test_r3_spatial_clustering.py"),
    ("R3: FastAPI Buffer & SMS Gateway", "test_r3_surge_sms.py"),
    ("R4: Public Maps & PMTiles Vector Layer", "test_r4_public_maps.py"),
    ("Tier 4: E2E Mission Scenarios", "test_e2e_scenarios.py"),
    ("Adversarial: Frontend & Mobile Resilience", "test_adversarial_frontend.py")
]

class TestCollectorPlugin:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.skipped = 0
        self.errors = 0
        self.test_details = []

    def pytest_runtest_logreport(self, report):
        if report.when == "call":
            if report.passed:
                self.passed += 1
                self.test_details.append((report.nodeid, "PASSED", report.duration))
            elif report.failed:
                self.failed += 1
                self.test_details.append((report.nodeid, "FAILED", report.duration))
            elif report.skipped:
                self.skipped += 1
                self.test_details.append((report.nodeid, "SKIPPED", report.duration))
        elif report.when == "setup" and report.failed:
            self.errors += 1
            self.test_details.append((report.nodeid, "ERROR (Setup)", report.duration))


def run_all_tests():
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass

    print("=" * 80)
    print("  GLOBAL DISASTER RESPONSE COORDINATION PLATFORM -- E2E TEST SUITE RUNNER")
    print("=" * 80)
    print(f"Directory: {TESTS_DIR}")
    print(f"Timestamp: {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}\n")

    overall_start = time.perf_counter()
    suite_results = []
    total_passed = 0
    total_failed = 0
    total_skipped = 0
    total_errors = 0

    for title, filename in SUITES:
        suite_path = os.path.join(TESTS_DIR, filename)
        if not os.path.exists(suite_path):
            print(f"[MISSING] Suite file not found: {filename}")
            suite_results.append((title, filename, "MISSING", 0, 0, 0, 0.0))
            total_errors += 1
            continue

        print(f"[*] Running Suite: {title} ({filename})...")
        t0 = time.perf_counter()
        
        plugin = TestCollectorPlugin()
        # Run pytest programmatically with warning suppression for clean output
        exit_code = pytest.main([
            suite_path,
            "-q",
            "--tb=short",
            "-W", "ignore::DeprecationWarning",
            "-W", "ignore::UserWarning"
        ], plugins=[plugin])
        
        duration = time.perf_counter() - t0
        status_str = "PASSED" if (exit_code == 0 and plugin.failed == 0 and plugin.errors == 0) else "FAILED"
        
        suite_results.append((
            title,
            filename,
            status_str,
            plugin.passed,
            plugin.failed,
            plugin.skipped,
            duration
        ))

        total_passed += plugin.passed
        total_failed += plugin.failed
        total_skipped += plugin.skipped
        total_errors += plugin.errors

        print(f"    Status: {status_str} | Passed: {plugin.passed} | Failed: {plugin.failed} | Time: {duration:.3f}s\n")

    total_duration = time.perf_counter() - overall_start

    # Print Summary Report Table
    print("=" * 80)
    print("                              TEST EXECUTION SUMMARY")
    print("=" * 80)
    print(f"{'Test Suite Name':<42} {'File':<24} {'Status':<8} {'Pass':<5} {'Fail':<5} {'Time':<7}")
    print("-" * 80)

    for title, filename, status_str, p, f, s, dur in suite_results:
        print(f"{title:<42} {filename:<24} {status_str:<8} {p:<5} {f:<5} {dur:.3f}s")

    print("-" * 80)
    print(f"Total Tests Executed : {total_passed + total_failed + total_skipped}")
    print(f"Total Passed         : {total_passed}")
    print(f"Total Failed         : {total_failed}")
    print(f"Total Skipped        : {total_skipped}")
    print(f"Total Duration       : {total_duration:.3f} seconds")
    print("=" * 80)

    if total_failed == 0 and total_errors == 0 and total_passed > 0:
        print("\n[SUCCESS] ALL TEST SUITES PASSED CLEANLY (Exit Code 0)\n")
        return 0
    else:
        print(f"\n[FAILURE] TEST SUITE FAILED: {total_failed} failures, {total_errors} errors\n")
        return 1


if __name__ == "__main__":
    sys.exit(run_all_tests())

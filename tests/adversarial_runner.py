#!/usr/bin/env python3
"""
Adversarial Stress Test Suite Runner for Global Help Network.
Executes empirical stress harnesses across:
1. Spatial & Temporal Clustering Boundary & Geodesic Invariants (test_adversarial_spatial_clustering.py)
2. Surge Buffer Concurrency, Rate Limiting & DLQ Lifecycle (test_adversarial_surge_concurrency.py)
3. Automated Triage Engine Combinatorial Matrix & Clamping (test_adversarial_triage_matrix.py)
4. SMS Ingestion Fuzzing, Malicious Injections & 22+ Country E.164 (test_adversarial_sms_fuzzing.py)
5. 30-Day PII Auto-Anonymization Lifecycle & Edge Cases (test_adversarial_pii_lifecycle.py)
"""

import os
import sys
import time
import pytest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))

ADVERSARIAL_SUITES = [
    ("Spatial & Temporal Clustering Boundary Invariants", "test_adversarial_spatial_clustering.py"),
    ("Surge Buffer 500+ Burst, Token Bucket & DLQ Lifecycle", "test_adversarial_surge_concurrency.py"),
    ("Automated Triage Matrix & Clamping Invariants", "test_adversarial_triage_matrix.py"),
    ("SMS Ingestion Fuzzing & 22+ Country E.164 Parsing", "test_adversarial_sms_fuzzing.py"),
    ("30-Day PII Auto-Anonymization Retention Lifecycle", "test_adversarial_pii_lifecycle.py")
]

class AdversarialCollectorPlugin:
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


def run_adversarial_tests():
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass

    print("=" * 80)
    print("   GLOBAL HELP NETWORK -- EMPIRICAL ADVERSARIAL CHALLENGE SUITE RUNNER")
    print("=" * 80)
    print(f"Directory: {TESTS_DIR}")
    print(f"Timestamp: {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}\n")

    overall_start = time.perf_counter()
    suite_results = []
    total_passed = 0
    total_failed = 0
    total_skipped = 0
    total_errors = 0

    for title, filename in ADVERSARIAL_SUITES:
        suite_path = os.path.join(TESTS_DIR, filename)
        if not os.path.exists(suite_path):
            print(f"[MISSING] Suite file not found: {filename}")
            suite_results.append((title, filename, "MISSING", 0, 0, 0, 0.0))
            total_errors += 1
            continue

        print(f"[*] Running Adversarial Suite: {title} ({filename})...")
        t0 = time.perf_counter()
        
        plugin = AdversarialCollectorPlugin()
        exit_code = pytest.main([
            suite_path,
            "-q",
            "--tb=short",
            "-W", "ignore::DeprecationWarning",
            "-W", "ignore::UserWarning",
            "-W", "ignore::SyntaxWarning"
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

    print("=" * 80)
    print("                     ADVERSARIAL STRESS TEST SUMMARY")
    print("=" * 80)
    print(f"{'Adversarial Suite Name':<50} {'Status':<8} {'Pass':<5} {'Fail':<5} {'Time':<7}")
    print("-" * 80)

    for title, filename, status_str, p, f, s, dur in suite_results:
        print(f"{title:<50} {status_str:<8} {p:<5} {f:<5} {dur:.3f}s")

    print("-" * 80)
    print(f"Total Adversarial Tests Executed : {total_passed + total_failed + total_skipped}")
    print(f"Total Passed                     : {total_passed}")
    print(f"Total Failed                     : {total_failed}")
    print(f"Total Duration                   : {total_duration:.3f} seconds")
    print("=" * 80)

    if total_failed == 0 and total_errors == 0 and total_passed > 0:
        print("\n[SUCCESS] ALL ADVERSARIAL STRESS TEST SUITES PASSED CLEANLY (Exit Code 0)\n")
        return 0
    else:
        print(f"\n[FAILURE] ADVERSARIAL SUITE FAILED: {total_failed} failures, {total_errors} errors\n")
        return 1


if __name__ == "__main__":
    sys.exit(run_adversarial_tests())

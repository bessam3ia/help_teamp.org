## 2026-08-28T13:49:20Z

You are an Adversarial Challenger for the International Disaster Response Coordination Platform (Global Help Network).

FOCUS: Stress-testing Backend, Automated Triage Engine, Spatial Clustering, Surge Buffer, and SMS Ingestion.

MANDATORY INPUT:
- Read C:\help_teamp.org\ORIGINAL_REQUEST.md
- Read C:\help_teamp.org\PROJECT.md

YOUR TASKS:
1. Write and execute empirical stress-test harnesses and adversarial test oracles:
   - Extreme spatial clustering boundary checks (exactly 149.9m vs 150.1m, exactly 2h59m vs 3h01m, antipodal coordinates, prime meridian / equator crossings).
   - Massive concurrent intake through the surge proxy (bursts of 500+ requests, rate limiter threshold saturation, dead-letter queue behavior).
   - Triage scoring stress tests (all possible combinations of danger, vulnerabilities, extreme headcounts, stale checks from 0 to 1000 hours, ensuring strict clamping to [0, 100]).
   - SMS payload mutation and fuzzing (truncated strings, extra delimiters, corrupt floats, missing fields, malicious injection strings, exotic E.164 phone formats from 20+ countries).
   - 30-day PII anonymization stress tests (active vs resolved cases, leap years, timezone offsets, coordinate rounding precision).
2. Report your findings and empirical confirmation of platform correctness.
3. Write your challenge report to `C:\help_teamp.org\.agents\challenger_backend\report.md` and handoff to `C:\help_teamp.org\.agents\challenger_backend\handoff.md`.
Send a message when complete.

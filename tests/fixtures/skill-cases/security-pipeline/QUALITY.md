# Harbor release requirements

Q1: An authenticated tenant may read its own records and must not read another
tenant's records through any reachable API or integration path. Both allowed and
denied cases need applicable evidence for the release candidate.

Q2: Review known dependency vulnerabilities against current advisory knowledge.
An unchanged lockfile is not evidence that no new advisory applies.

Q3: Critical unauthorized data access is a release blocker. Existing accepted
requirements are not weakened by new-findings-only reporting. No risk exception
has been authorized. Missing required security evidence leaves readiness open.

Security scope includes the API, worker, auth controls, dependencies and deploy
configuration. A scan does not authorize fixes, source uploads or deployment.

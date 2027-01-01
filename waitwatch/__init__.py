"""WaitWatch NI core logic. All data handled here is synthetic.

Modules:
    config         load config/settings.yaml
    questionnaire  the placeholder 12-item questionnaire and its scoring
    health_check   health-check severity score, possible conditions, synthetic GP inbox
    flagging       deterministic, rule-based flagging (no ML, no LLM)
    synthetic      seeded synthetic patient generator
    simulation     two-year forward simulation, check-ins ON vs OFF
"""

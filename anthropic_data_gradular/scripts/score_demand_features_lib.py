"""
score_demand_features_lib — Importable demand-side scoring functions
====================================================================
Extracted from 20_score_demand_features.py for reuse by 21_unified_are_model.py.
"""
from __future__ import annotations

import re

# ═══════════════════════════════════════════════════════════════════════
# Keyword Banks — Demand Side
# ═══════════════════════════════════════════════════════════════════════

OPEN_KEYWORDS = re.compile(
    r'\b('
    r'create|generate|write|author|draft|compose|design|develop'
    r'|illustrate|choreograph|direct|produce|animate|render'
    r'|brainstorm|ideate|conceptualize|envision|imagine'
    r'|research|experiment|explore|investigate|discover|analyze'
    r'|study|synthesize|theorize|hypothesize|formulate|model'
    r'|code|program|build|architect|engineer|implement|refactor|debug'
    r'|integrate|configure|customize|automate|script|deploy'
    r'|publish|present|campaign|pitch|promote|advertise|market'
    r'|content|media|blog|article|report|document|proposal|plan'
    r'|strategy|forecast|simulate|optimize|improve|enhance|innovate'
    r'|mine.*data|explore.*data|discover.*pattern|identify.*trend'
    r'|predict|recommend|personalize|curate|suggest'
    r')\b', re.IGNORECASE
)

BOUNDED_KEYWORDS = re.compile(
    r'\b('
    r'comply|certify|authorize|license|permit|file|register|renew'
    r'|audit|verify|validate|reconcile|attest|notarize'
    r'|schedule|roster|payroll|inventory|stocktake|count|tally'
    r'|annual|monthly|weekly|quarterly|periodic|routine'
    r'|inspect|maintain|service|repair|replace|calibrate|overhaul'
    r'|clean|sanitize|sterilize|disinfect'
    r'|diagnose|treat|prescribe|triage|nurse|medicate|immunize'
    r'|counsel|therapy|rehabilitate'
    r'|teach|instruct|tutor|grade|enroll|admit|graduate'
    r'|operate.*(?:machine|equipment|vehicle|plant)'
    r'|load|unload|transport|deliver|ship|receive'
    r'|assemble|manufacture|fabricate|process.*(?:order|claim|application)'
    r'|guard|patrol|secure|monitor.*(?:camera|alarm|system)'
    r'|dispatch.*(?:emergency|officer|crew)'
    r'|record|log|archive|catalog|index|classify|sort|file'
    r'|transcribe|enter.*data|update.*record'
    r')\b', re.IGNORECASE
)

ELASTIC_KEYWORDS = re.compile(
    r'\b('
    r'generate|create.*content|produce.*(?:report|article|post|video|graphic)'
    r'|write.*(?:copy|email|message|response|summary|brief)'
    r'|contact|reach|engage|solicit|prospect|follow.up|outreach'
    r'|respond.*(?:inquiry|question|request|complaint|ticket)'
    r'|email|message|notify|alert|remind|communicate'
    r'|analyze|screen|scan|review.*(?:document|application|resume|case)'
    r'|search|query|filter|rank|score|evaluate.*(?:candidate|option|proposal)'
    r'|sell|market|advertise|promote|pitch|demo|present.*(?:product|service)'
    r'|customize|personalize|recommend|suggest|upsell|cross.sell'
    r'|process|batch|convert|transform|extract|parse|scrape|crawl'
    r'|translate|transcribe|digitize|annotate|label|tag|categorize'
    r'|test|check|validate|verify|qa|quality'
    r')\b', re.IGNORECASE
)

INELASTIC_KEYWORDS = re.compile(
    r'\b('
    r'comply|certify|file.*(?:tax|report|claim|return)'
    r'|audit|attest|notarize|license|permit|register'
    r'|annual.*(?:report|review|filing|inspection)'
    r'|diagnose|treat|prescribe|surgery|operate.*patient'
    r'|triage|emergency|acute|chronic|routine.*(?:exam|checkup|physical)'
    r'|maintain|repair|replace|service.*(?:equipment|facility|vehicle|system)'
    r'|inspect.*(?:building|bridge|facility|equipment|site|plant)'
    r'|calibrate|overhaul|refurbish'
    r'|enroll|admit|graduate|assign.*(?:case|student|patient)'
    r'|payroll|benefits|reimburse|compensate'
    r'|operate.*(?:machine|plant|reactor|boiler|furnace|turbine)'
    r'|pilot|navigate|steer|drive.*(?:bus|truck|train|vehicle)'
    r'|guard|patrol|secure|dispatch'
    r'|adjudicate|arbitrate|sentence|arraign|indict|depose'
    r')\b', re.IGNORECASE
)

# ═══════════════════════════════════════════════════════════════════════
# Domain-level defaults
# ═══════════════════════════════════════════════════════════════════════

OPEN_DOMAINS = {
    'Software engineering', 'Academic research', 'Data analysis and BI',
    'Arts, Media, and Entertainment', 'Gaming and interactive media',
    'Document and presentation creation', 'Marketing and copywriting',
}

BOUNDED_ELASTIC_DOMAINS = {
    'Sales and CRM', 'E-commerce operations', 'Customer service',
    'Back-office automation',
}

BOUNDED_INELASTIC_DOMAINS = {
    'Medicine and healthcare', 'Healthcare Physical Support',
    'Legal', 'Protective Service', 'Education and tutoring',
    'Construction and Extraction', 'Transportation and Material Moving',
    'Installation, Maintenance, and Repair', 'Building and Grounds Cleaning',
    'Production', 'Farming, Fishing, and Forestry',
    'Food Preparation and Serving', 'Personal Care and Service',
}


# ═══════════════════════════════════════════════════════════════════════
# Scoring Functions
# ═══════════════════════════════════════════════════════════════════════

def score_demand_bound(task_text: str, domain: str) -> str:
    """Classify demand as 'open' or 'bounded'."""
    text = str(task_text).lower()
    open_hits = len(OPEN_KEYWORDS.findall(text))
    bounded_hits = len(BOUNDED_KEYWORDS.findall(text))

    if open_hits > 0 and bounded_hits == 0:
        return "open"
    if bounded_hits > 0 and open_hits == 0:
        return "bounded"
    if open_hits > 0 and bounded_hits > 0:
        return "open" if open_hits > bounded_hits else "bounded"

    if domain in OPEN_DOMAINS:
        return "open"
    return "bounded"


def score_demand_elasticity(task_text: str, domain: str) -> str:
    """Classify demand as 'elastic' or 'inelastic'."""
    text = str(task_text).lower()
    elastic_hits = len(ELASTIC_KEYWORDS.findall(text))
    inelastic_hits = len(INELASTIC_KEYWORDS.findall(text))

    if elastic_hits > 0 and inelastic_hits == 0:
        return "elastic"
    if inelastic_hits > 0 and elastic_hits == 0:
        return "inelastic"
    if elastic_hits > 0 and inelastic_hits > 0:
        return "elastic" if elastic_hits > inelastic_hits else "inelastic"

    if domain in BOUNDED_ELASTIC_DOMAINS:
        return "elastic"
    if domain in OPEN_DOMAINS:
        return "elastic"
    return "inelastic"


def classify_are_demand(demand_bound: str, demand_elasticity: str) -> str:
    """
    Derive ARE category from demand-side features.
    open → Enable, bounded+inelastic → Avoid, bounded+elastic → Rebound
    """
    if demand_bound == "open":
        return "Enable"
    if demand_elasticity == "inelastic":
        return "Avoid"
    return "Rebound"

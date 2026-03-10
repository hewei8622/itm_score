# Scoring method for the ITM O*NET Profiler

This document explains the prototype logic behind the I, T, and M indices.

## 1. Input layers

The app uses four input layers.

### A. Domain wells

These come from a curated set of O*NET knowledge areas.

Current built-in wells:

- Computers and Electronics
- Engineering and Technology
- Mathematics
- Administration and Management
- Economics and Accounting
- Communications and Media
- Education and Training
- Psychology
- Design
- Law and Government
- Biology
- Medicine and Dentistry

Each item is scored from 1 to 5 and normalized to 0 to 1.

### B. Skills and work patterns

These come from a curated set of O*NET skills and generalized work activities.

The current prototype uses these as signals for:

- judgment
- translation
- integration
- breadth learning capacity

### C. AI collaboration

These items are not directly from O*NET. They are added on top to capture how AI affects the user's range and behavior.

### D. Growth direction

This does not affect the raw profile but it changes the recommendation layer.

## 2. Intermediate metrics

### Core well depth

This is the highest normalized domain score.

- `peak1` = strongest well
- `peak2` = second strongest well
- `peak3` = third strongest well

### Concentration

Concentration estimates how focused the user's domain profile is.

A Herfindahl-style concentration index is used across the domain wells.

### Breadth

Breadth is estimated from how many knowledge wells are at or above a working threshold.

Prototype rule:

- count wells with score >= 0.5
- divide by 4
- cap at 1.0

This means 4 or more strong wells saturates the breadth index.

### Judgment

Judgment combines items such as:

- Critical Thinking
- Judgment and Decision Making
- Making Decisions and Solving Problems
- spotting weak outputs quickly
- trusted with high-consequence decisions

### Translation

Translation combines items such as:

- Speaking
- Writing
- Coordination
- Communicating with Persons Outside Organization
- translating between expert groups

### Integration

Integration combines items such as:

- Systems Analysis
- Complex Problem Solving
- Developing Objectives and Strategies
- connecting ideas from different domains
- using AI to connect information across domains or workflows

### AI leverage

This combines items such as:

- using AI for first passes
- using AI to explore adjacent domains
- using AI to connect domains

### Depth evidence

This estimates whether the user is trusted in a domain, not just familiar with it.

It combines:

- spotting weak outputs in the core area
- trusted with high-consequence decisions
- being the person others go to when problems get hard

## 3. Shape indices

All shape indices are normalized to 0 to 100.

### I index

Formula:

`I = 0.45 * peak1 + 0.25 * concentration + 0.20 * depthEvidence + 0.10 * judgment`

Interpretation:

- rewards one deep well
- rewards focused profile concentration
- rewards trusted judgment

### T index

Formula:

`T = 0.30 * peak1 + 0.20 * breadth + 0.20 * adjacentBreadth + 0.15 * translation + 0.10 * aiLeverage + 0.05 * depthEvidence`

Interpretation:

- requires one real pillar
- rewards breadth around that pillar
- rewards ability to translate across people and contexts

### M index

Formula:

`M = 0.20 * peak1 + 0.20 * peak2 + 0.10 * peak3 + 0.25 * integration + 0.15 * aiLeverage + 0.10 * breadth`

Interpretation:

- rewards more than one strong well
- rewards integration behavior
- rewards AI use as a linking layer across wells

Penalty logic:

- if `peak2` is still weak, M is discounted
- if `peak3` is still weak, M is discounted again

That prevents the app from calling someone M-shaped too early.

## 4. Stage labels

The prototype uses stage labels for readability.

Possible outputs:

- Explorer
- Emerging I
- Strong I
- Emerging T
- Strong T
- Emerging M
- Strong M

These labels are based on:

- which index is highest
- whether the top well is strong enough
- whether depth, breadth, translation, or integration are high enough to justify the label

## 5. What is missing for a production-grade version

The current version is useful but still a prototype.

To make it more statistically defensible, the next steps would be:

1. collect a normative response sample
2. calibrate the indices against real respondents
3. compare against richer O*NET descriptor sets, not just a curated subset
4. validate stage stability and recommendation quality over time
5. evaluate whether adaptive questioning can reduce item count without large accuracy loss

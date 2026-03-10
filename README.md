# ITM O*NET Profiler

This is a static web app prototype for assessing whether someone is currently more I-shaped, T-shaped, or M-shaped in the AI era.

## What it does

It combines three layers:

1. A **curated O*NET-based questionnaire** built around knowledge areas, skills, and generalized work activities.
2. An **ITM scoring model** that estimates:
   - **I**: one strong well plus concentration and judgment
   - **T**: one strong well plus breadth and translation
   - **M**: multiple strong wells plus integration and AI-enabled linking
3. An optional **official O*NET occupation matching layer** if the user uploads current O*NET text files.

## Built-in mode

The built-in mode works offline and uses a starter descriptor pack. It is enough to generate:

- I, T, and M profile indices
- a stage label such as Explorer, Emerging I, Strong T, or Emerging M
- top knowledge wells
- growth suggestions based on the chosen direction

## Enhanced mode with official O*NET files

Upload these files for stronger occupation matching:

- `Occupation Data.txt`
- `Knowledge.txt`
- `Skills.txt`
- `Work Activities.txt`
- optional: `Task Statements.txt`
- optional: `Scales Reference.txt`

The current prototype compares the user's answers to the uploaded O*NET occupation ratings using the subset of questionnaire items that align with those official files.

## What the current scoring means

These are **profile indices**, not validated percentiles.

That means:

- the scores are useful for relative interpretation inside this framework
- they are not yet benchmarked against a real population sample
- the next production step would be calibration on external response data

## Suggested next product steps

If you want to evolve this into a real product, the best next moves are:

1. Expand the built-in item bank using more O*NET dimensions such as Abilities, Work Styles, and Task Ratings.
2. Build a normative sample so the app can report percentile-style interpretations honestly.
3. Add adaptive questioning so users answer fewer items while preserving score quality.
4. Add role-specific ITM variants for engineer, researcher, product manager, founder, and executive.
5. Add a team view so organizations can see their portfolio mix of I, T, and M talent.

## Attribution note

This prototype includes information adapted from O*NET data and documentation. See `ATTRIBUTION.txt` for the attribution text and change notice.

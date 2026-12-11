---
name: buddy-matching
description: Rules for matching a new hire with an onboarding buddy. Use whenever selecting or ranking onboarding buddy candidates from a pool. Trigger on any request to pick, score or justify a buddy.
---

# Buddy Matching Rules

## Hard filters (a candidate failing any is excluded)
- Must be marked available.
- Must be on the same team as the new hire (or the closest adjacent team if none is available).
- Must have been at the company at least 6 months.
- Must share a working language with the new hire.
- Must not have already buddied 4 or more people (burnout rule).

## Scoring (0-10, highest wins)
- Same office / timezone: +3 (remote buddy for an on-site hire: +0)
- Level equal to or one above the new hire: +3 (more than one level above: +1; below: 0)
- Shared interests: +1 per shared interest, max +2
- Fewer prior buddies: +2 for 0, +1 for 1-2, +0 for 3+

## Output
Top pick plus a runner-up, each with their score breakdown and a one-line rationale. List excluded candidates with the rule that excluded them. Suggest the first three touchpoints (pre-start intro message, day-1 lunch, week-1 check-in).

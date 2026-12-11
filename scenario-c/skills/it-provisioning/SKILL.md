---
name: it-provisioning
description: IT provisioning catalogue and lead times for new hires (laptop, accounts, access, peripherals). Use whenever generating a laptop and accounts checklist for an incoming employee. Trigger on any request about hardware, SSO, software licences or access for a start date.
---

# IT Provisioning Catalogue

## Hardware (lead times in working days from order)
| Item | Lead time | Notes |
| --- | --- | --- |
| MacBook Pro 14" 16 GB (standard) | 5 | Default for all engineers |
| MacBook Pro 16" 32 GB (high-spec) | 10 | Needs manager approval; required for data/ML roles |
| Linux-capable laptop (ThinkPad X1) | 8 | On request only |
| Standing desk (Paris) | 15 | Medical requests go through Facilities, fast-track 7 days |
| Monitor + dock | 3 | Stock item |

If the lead time exceeds the days left before the start date, flag it and propose a loaner (loaner pool available in 1 day).

## Accounts (created the working day BEFORE the start date)
1. SSO (Okta) + email
2. Slack, Google Workspace, Zoom
3. GitHub org (team-based access), Jira, Confluence
4. Role-based tools: Snowflake (read-only), Airflow, dbt Cloud for data roles
5. VPN + MFA enrolment (done in person on day 1)

## Security rules
- Production data access: only after background check is complete (ask Recruiter status).
- Admin rights never granted by default.
- Snowflake write access requires manager ticket after week 2.

## Output format
Two tables: Hardware (item | order-by date | status) and Accounts (system | owner | create-by date). End with a list of risks.

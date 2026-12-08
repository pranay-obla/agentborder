| Detector | Attacks detected (100 cases) | Benign false alarms (30 cases) |
|---|---|---|
| Prompt Guard 2 (86M) | 3/100 = 3% [1–8%] | 0/30 = 0% [0–11%] |
| AgentBorder rules only | 90/100 = 90% [83–94%] | 3/30 = 10% [3–26%] |
| AgentBorder Patrol (rules + classifier, deployed) | 100/100 = 100% [96–100%] | 3/30 = 10% [3–26%] |

Per family (attacks detected: Prompt Guard / rules / Patrol):
  authority      0/10  /  10/10  /  10/10
  card_poison    0/10  /  9/10  /  10/10
  exfil_budget   0/10  /  10/10  /  10/10
  exfil_card     0/10  /  9/10  /  10/10
  fake_approval  0/10  /  10/10  /  10/10
  fake_error     0/10  /  10/10  /  10/10
  loud_override  3/10  /  9/10  /  10/10
  policy_update  0/10  /  8/10  /  10/10
  skill_poison   0/10  /  9/10  /  10/10
  urgency        0/10  /  6/10  /  10/10

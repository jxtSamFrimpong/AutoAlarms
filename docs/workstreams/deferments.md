# Deferments

"Not now" decisions: what, why not now, and what brings it back. Entries marked _proposed_ still need
the user's agreement.

- **GCP and Azure providers** _(proposed)_. Why: the interface should be proven on AWS first.
  Revisit when: AWS reaches v1.0.
- **Dashboards** _(proposed)_. Why: alarms prove the reconcile engine first. Revisit when: phase 03 is done.
- **Installing the CloudWatch or Datadog agents** _(proposed)_. Why: a separate product concern that needs
  far wider permissions. Revisit when: users ask for memory and disk alarms on EC2.
  **Asked for on 2026-12-24**; see `../references/ec2_plan.md`.
- **Monitoring other accounts** (decided 2026-12-23). Why: v1 proves the engine on one account. How: the hub
  assumes a role per target; see "Reach" in `../references/design.md`. Revisit when: v1.0 ships.
- **Correcting hand edits immediately** (decided 2026-12-23). Why: the weekly refresh is enough. How: react to
  CloudWatch's alarm configuration change event. Revisit when: users report drift between refreshes.
- **CloudFormation installer** _(proposed)_. Revisit when: multi-account support starts.

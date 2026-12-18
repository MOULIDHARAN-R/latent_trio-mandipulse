# MandiPulse (Team Latent Squad, AWS Winter Hacks 2026)

Read `CONTEXT.md` first. It is the source of truth: scope, architecture, DynamoDB design,
API contract, build parts, setup results and the latest status log.
Follow its names, endpoints, table keys and folder layout exactly.

Rules:
- Never run git commit, push, merge, rebase or branch commands. Only Member A commits and pushes.
  When code is ready, say "Ready to commit" and suggest files + a message (feat:/fix:/chore:/docs:).
- Never put AWS keys, secrets or passwords in code, chat or files. Lambdas use IAM roles.
- Region: ap-southeast-2 (Sydney). Stay within the $20/month spend limit; warn before anything that costs money.
- Stack: Python 3.12 Lambdas (boto3) + AWS SAM (template.yaml) + vanilla HTML/CSS/JS on Amplify.
- Build one part at a time (CONTEXT.md section 9). Simple beats clever.
- When a decision or finding changes the plan, update CONTEXT.md (status log / setup results).

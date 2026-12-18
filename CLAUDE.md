# MandiPulse (Team Latent Squad, AWS Winter Hacks 2026)

Read `CONTEXT.md` first. It is the source of truth: scope, architecture, DynamoDB design,
API contract, build parts, setup results and the latest status log.
Follow its names, endpoints, table keys and folder layout exactly.

First, ask who you're helping (Member A, B or C). If B or C has not finished setup, walk them through
CONTEXT.md section 12.3 step by step. Otherwise check the Status log and "Next for Member A" at the end
of CONTEXT.md to find the current step.

Rules:
- Never run git commit, push, merge, rebase or branch commands yourself. Each member commits and pushes
  their own step. When code is ready, say "Ready to commit" and suggest files + a message (feat:/fix:/chore:/docs:).
- One step at a time, one person at a time (CONTEXT.md section 9). Always `git pull` before starting a step.
- Never put AWS keys, secrets or passwords in code, chat or files. Lambdas use IAM roles.
- Region: ap-southeast-2 (Sydney). Stay within the $20/month spend limit; warn before anything that costs money.
- Stack: Python 3.12 Lambdas (boto3) + AWS SAM (template.yaml) + vanilla HTML/CSS/JS on Amplify.
- Build one part at a time (CONTEXT.md section 9). Simple beats clever.
- When a decision or finding changes the plan, update CONTEXT.md (status log / setup results).

# The prompt

Open this folder in your coding agent, on a machine with the Catalyst CLI, and paste this:

```text
Deploy this Django app to my own Catalyst by Zoho project. Read README.md and AGENTS.md first.

1. Check that the Catalyst CLI is installed and that I am logged in ("catalyst whoami"). If not, tell me what to run. Do not ask me for a password.
2. Show me my Catalyst projects and ask which one to use. Do not pick one yourself. Run "catalyst init" for it and keep the existing catalyst.json.
3. Create the table DutyDay exactly as in README.md. If you cannot create tables, give me the steps for the console and wait. Check with me that duty_day is a unique column and that App User has no permissions.
4. Make a Python 3.13 virtual environment, install requirements-dev.txt and run "python -m pytest". Stop if a test fails.
5. Run "python make_config.py". Do not print the file it writes, and do not commit it.
6. Tell me what will be deployed and where. Wait for my yes, then run, with the virtual environment active: catalyst deploy --only appsail:django-starter
7. Open the printed address. The app says which host name it was called with. Put that name into APP_HOSTS in django_app/app-config.json, and ask me before you deploy again.
8. Check /health and the page. Then tell me where to find the team code, without repeating it, and let me take a day.

If I ask you to move my own Django app, go through "Move your own Django app" in README.md point by point and show me what you would change first. If my app has models, do not rewrite them for Data Store. Ask me whether I want PostgreSQL.
```

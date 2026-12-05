# Herb message endpoint for Render

This is a small, token-protected HTTP text-message relay. It is not a phone
calling service and does not connect to the Herb or Phone Number tools in
Codex. Those tools do not expose a configurable webhook URL here.

## Routes

- `GET /health` — public Render health check
- `POST /messages` — add a message, with `speaker` set to `user` or `herb`
- `GET /messages?after=0` — read messages newer than the numeric ID

Use `Authorization: Bearer <HERB_ENDPOINT_TOKEN>` for both `/messages` routes.
Render generates `HERB_ENDPOINT_TOKEN` when the Blueprint is applied.

Example request body:

```json
{"speaker":"user","text":"Hello Herb"}
```

The service keeps up to 500 messages in memory. They are cleared when Render
restarts or spins the free service down. Free Render services also sleep after
15 minutes without incoming traffic, so they may take about a minute to wake.
This setup is for trying the endpoint, not reliable always-on calling.

## Deploy

1. Put this folder in a GitHub, GitLab, or Bitbucket repository and push the
   default branch.
2. In Render, choose **New → Blueprint**, connect that repository, select
   `outputs/herb-render/render.yaml`, and apply it.
3. Render will show the service URL. Keep the generated token private.

To keep the service always on, select a paid web-service plan in Render before
applying. Check Render's current pricing in the Dashboard first.

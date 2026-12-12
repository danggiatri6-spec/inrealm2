# Deploying the Viewer separately from InRealm2 Cloud

The scene preview page can be hosted independently from the Cloud API. Configure the Cloud API origin in `web/viewer/index.html` before publishing the Viewer:

```html
<meta name="inrealm-cloud-api-base" content="https://api.example.com" />
```

Use the API origin only (scheme + host + optional port); do not include credentials, a path, query string, or trailing API route. An empty value preserves same-origin development and legacy deployments.

## Required Cloud configuration

- Set `INREALM_VIEWER_BASE_URL` to the public HTTPS origin hosting this Viewer. The Cloud `/preview/{ticket}` redirect uses this value.
- Set `INREALM_PUBLIC_BASE_URL` to the public HTTPS Cloud API origin. Preview bootstrap responses use it to construct absolute asset-grant URLs.
- Add the exact Viewer origin (scheme + host + optional port) to `INREALM_CORS_ORIGINS`. Do not use a wildcard for credential-bearing owner APIs.
- Keep the Cloud API and Viewer on HTTPS in production.

## Request flow

1. The visitor opens the Cloud `/preview/{ticket}` URL.
2. Cloud redirects the browser to the separately hosted Viewer `/preview/{ticket}` URL.
3. Viewer reads the ticket from its path and requests `{Cloud API origin}/api/v1/preview/{ticket}`.
4. Cloud returns the manifest and absolute asset-grant URLs; the Viewer loads those URLs directly from Cloud.

The preview bootstrap request is cross-origin when Viewer and Cloud have different origins. The Cloud CORS allowlist must include the Viewer origin. Asset delivery uses short-lived grants and absolute URLs returned by Cloud; do not rewrite them to the Viewer origin.

The API base is deployment configuration, not a secret. Never put owner API keys, provisioning keys, gateway tokens, or other credentials in this HTML file or in public JavaScript.

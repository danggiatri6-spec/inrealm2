# InRealm Platform Backend (imported)

This directory contains the Go platform/runtime backend imported from
https://github.com/danggiatri6-spec/inrealm at source commit
`f5b6f136b1e1d16235bdf7dff0d323c870b09089`.

It is kept as an independent Go module. Do not merge it into the Python
FastAPI package or overwrite the existing Scene Pack, Three.js viewer, or
Second Life gateway.

## Local development

See [UPSTREAM_README.md](UPSTREAM_README.md) and the source `.env.example`.
From this directory:

```sh
docker compose up -d postgres
go test ./...
go run ./cmd/inrealm
```

The service listens on `:8080` by default and requires PostgreSQL for
platform APIs. Never enable `INREALM_DEV_AUTH` on a public/shared network.
Production must configure OIDC and TLS at ingress.

## Integration boundary

- Go platform: canonical identity, worlds, membership/authorization,
  sessions, world runtime, terrain, land and durable shared state.
- Existing InRealm2 FastAPI: Scene authoring, Scene Pack import/export,
  preview, content-addressed local asset store and SL region gateway.
- Existing Web Viewer: Scene composition preview; not yet an authoritative
  world client.
- The two APIs are not yet wired together. Keep them on separate service
  ports until the versioned adapter and authentication contract is implemented.
- Do not migrate existing SQLite records or switch production traffic as part
  of this source import.

See [the integration audit](../docs/INREALM_BACKEND_INTEGRATION_AUDIT.md).

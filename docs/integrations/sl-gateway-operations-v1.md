# SL Region Gateway v1 Operations and Test Plan

## Purpose

The region gateway observes visitors and requests a Scene preview URL from InRealm2. The only v1 handoff is `llLoadURL`; the Second Life Viewer asks each visitor to confirm opening the page.

The gateway does not embed the preview in the Viewer, hide neighboring SL objects, manipulate the camera/render pipeline, or make a Scene enterable.

## Installation

1. Create a gateway credential for this specific gateway through the authenticated InRealm2 management flow (backend provisioning endpoint is tracked separately).
2. Rez one scripted prim in the target region where scripts and HTTP requests are permitted.
3. Set `API_URL` to the HTTPS region-presence endpoint.
4. Set `GATEWAY_TOKEN` to the unique, revocable credential for this gateway. Never reuse a platform-wide token.
5. Restrict object/script modification permissions to trusted operators.
6. Configure a Region-to-Scene binding in the backend and confirm that the gateway is bound to the intended published Scene.
7. Reset the script and verify the owner startup message.

Do not distribute a script containing a live gateway token in a public object or public source repository. Rotate/revoke a credential immediately if exposed.

## Runtime behavior

- Polls region presence every 5 seconds using `llGetAgentList(AGENT_LIST_REGION, [])`.
- Sends one in-flight request per visitor at a time and maps the HTTP request ID back to the requesting avatar.
- Retries failed handoffs after a 30-second cooldown while the visitor remains in the region.
- After a successful response, shows at most one URL prompt during that visit.
- Clears prompt state after the visitor leaves, allowing a later re-entry to trigger a new handoff.
- Applies a 60-second prompt cooldown and bounds the cooldown state list to avoid unbounded memory growth.
- Validates that the returned avatar UUID matches the requested visitor and that the URL begins with HTTPS.
- Resets when region or object owner changes.

## Operator test matrix

| Scenario | Expected behavior |
|---|---|
| First avatar enters | One HTTPS request; one Viewer confirmation prompt after a valid response |
| Avatar remains in region | No repeated request or repeated prompt after success |
| Backend returns 5xx/429 | Error reported; retry permitted after cooldown |
| Malformed JSON or missing URL | No URL prompt; invalid response reported |
| Response avatar differs from request | Response rejected |
| Response URL is not HTTPS | Response rejected |
| Avatar leaves before response | Late response does not prompt the departed visitor |
| Avatar leaves and re-enters | A new request may be made after any active cooldown |
| Region or owner changes | Script resets and requires valid gateway configuration |
| Gateway credential revoked | Backend returns 401; gateway does not open a URL |

## Platform caveats

- LSL HTTP and region presence calls are subject to simulator/runtime limits. Test in the target region under realistic occupancy before deployment.
- `llLoadURL` is a user-confirmed browser handoff, not a silent redirect.
- LSL cannot inspect or hide neighboring parcel objects, manipulate the Viewer camera, render glTF, or provide an embedded panorama surface.
- The gateway token is visible to users with sufficient script/object access. Treat it as a revocable per-gateway secret and keep object permissions restricted.

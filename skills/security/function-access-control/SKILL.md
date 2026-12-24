---
name: function-access-control
description: Audit code for missing function level access control (OWASP A01:2025, API5:2023 BFLA, CWE-862, CWE-280) and fix it with deny by default, one shared guard and a route coverage test. Use for unprotected endpoints, missing role or permission checks, admin functions open to regular users, or authorization that fails open.
---

# Function level access control (OWASP A01:2025)

Find every function a caller can reach, decide who may call it, and prove the server enforces that. The fixes add **one** guard per codebase, make deny the default, and add a test that fails when someone ships a new route without a policy. They never scatter hand-written role checks across handlers.

Sources this skill follows. Read them when a case is unclear; do not restate them in the code or the report:
- OWASP Top 10 A01:2025 Broken Access Control: https://top10.owasp.org/2025/A01_2025-Broken_Access_Control/
- OWASP API5:2023 Broken Function Level Authorization: https://api-security.owasp.org/editions/2023/en/0xa5-broken-function-level-authorization/
- OWASP Authorization Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
- OWASP ASVS 5.0: V8 Authorization, mainly 8.1.1 (documented rules), 8.2.1 (function level access) and 8.3.1 (trusted service layer), plus 16.5.3 (no fail-open). The closest ASVS 4.0.3 items are 4.1.3 (for 8.2.1), 4.1.1 (for 8.3.1) and 4.1.5 (for 16.5.3). The numbering changed, so always cite the version.
- CWE-862 Missing Authorization, CWE-280 Improper Handling of Insufficient Permissions or Privileges.

Scope: **may this caller run this function at all?** Whether the caller may touch this particular record (IDOR, BOLA, CWE-639, ASVS 8.2.2) is a different check with a different fix. Report such cases as sightings under F7 and do not claim they were audited. Login, session and token cryptography are also out of scope.

## Rules

1. **Never invent the policy.** Code shows what is enforced, not what was intended. Take intent from docs, tests, sibling routes, UI visibility and role names, and cite the evidence. If there is none, the row is `needs decision`: ask, do not guess a role.
2. **Authenticated is not authorized.** "Has a valid session" is a sufficient policy only when every logged-in user, including one who signed up a minute ago, may run the function.
3. **Reuse the project's mechanism.** Extend the guard, policy class or authorization library already there. Never add a second one.
4. **Deny by default, public by declaration.** Public routes are listed explicitly. A route with no policy is refused.
5. **Do not judge by path.** Admin functions live under `/api/users/export_all` as often as under `/admin`. Classify by what the handler does.
6. **Local only.** Never send test requests to a deployed environment. Printing the route table or running tests executes the project's code: do that only for a project the user trusts, against local or test config.

## Workflow

### 1. Inventory every entry point (read only)

Get the list from the framework when the app can be loaded, because grep misses generated and nested routes. Then use grep to find what the framework does not list.

| Stack | Route list |
|---|---|
| Django / DRF | walk `get_resolver().url_patterns`; expand DRF routers and `@action` methods |
| Flask | `flask routes`, or `app.url_map.iter_rules()` |
| FastAPI | `app.routes`, recursing into mounts |
| Rails | `bin/rails routes` |
| Laravel | `php artisan route:list -v` (shows middleware) |
| Spring | `RequestMappingHandlerMapping` or the actuator `mappings` endpoint, locally |
| ASP.NET Core | `EndpointDataSource.Endpoints` with their metadata |
| Express, Go, others | read the registrations in source order, following mounted routers |
| Next.js | every `route.ts`, page, `pages/api/**` and every `"use server"` function |

Also inventory entry points that are not in the HTTP route table: GraphQL and gRPC methods, WebSocket and SSE handlers, message consumers and webhooks, AI agent and MCP tools, debug, metrics and API docs endpoints (often added by the framework or a library), mounted third-party panels, files served outside the guard. CLI commands and cron jobs count only if a less privileged actor can trigger them.

Record the count. The report must account for every entry point.

### 2. Build the access matrix

One row per **method and function**, not per URL:

`method + path | handler | what it does | effective guard (file:line) | who can call it today | who should | evidence`

- "Effective guard" is what actually runs, resolved through global config, parent router, class, method and skip or anonymous overrides. An annotation is not proof.
- Read the function that compares a held permission with the needed one. Then work out, for each role, which of the permissions used in the code it really passes, and compare that with the evidence. The table of roles alone does not show this.
- Label each function **public**, **any user**, **privileged** (admin, staff, support, a specific permission) or **internal** (service to service).
- Read the handler even for `GET`. A `GET` that resets data or starts a job is state-changing.
- Treat as privileged unless evidence says otherwise: user, role and invite management, impersonation, export and bulk operations, refunds and price changes, configuration and feature flags, audit logs, job triggers, deleting shared data.

If the app has more than about 100 entry points, do state-changing and privileged ones first and say what was not reviewed.

### 3. Audit

Record findings as `ID | CWE | severity | file:line | who can do what | fix`.

**F1 No check at all (CWE-862; CWE-306 if a critical function needs no login).** The handler runs for anyone.

**F2 Login checked, permission not (CWE-862).** A privileged function guarded only by "is logged in".

**F2b The check matches too much (CWE-863).** The guard runs, but compares loosely: by prefix or substring (`reports:view` also passes for `reports:view_internal`), a wildcard that covers more than its area, ignored case, or "any of" where all are needed. Every route looks guarded, so only the comparison itself shows it. Fix the comparison, not the single route.

**F3 One way in is guarded, another is not (CWE-862, CWE-425).** Compare every path to the same service function:
- `GET` guarded, but `POST`, `PUT`, `PATCH` or `DELETE` on the same resource not;
- `/v2` guarded, `/v1` still mounted; the web controller guarded, the API, GraphQL mutation, WebSocket message or bulk endpoint not;
- a proxy or gateway rule matching a path the app normalizes differently (case, trailing slash, encoding, method override);
- the page is guarded, the action or file it calls is not.

**F4 Check in a place the caller controls (CWE-602, CWE-807).** Hidden buttons, client-side route guards, or a role taken from a request body, query, unsigned cookie or a header such as `X-User-Role`. A header set by a gateway is acceptable only if the app cannot be reached around the gateway and the gateway strips the incoming copy.

**F5 The denial is not handled (CWE-280, often CWE-636 fail open).** The check exists, but a denial or an error does not stop the function:
- a `403` is sent without `return`, or `next()` is still called, so the action runs anyway;
- the result of `can()`, `hasPermission()` or `authorize()` is ignored, or an async check is not awaited (a Promise is always truthy);
- a token validator reports failure in its return value (`{'error': ...}`) and the framework hook accepts any non-empty result as an identity;
- `catch` or `except` around the check logs and continues, or a policy service timeout means allow;
- an unknown role or a missing policy falls through to allow;
- a multi-step operation is denied halfway and leaves partial changes behind. Check before the first side effect.

**F6 Default is allow (CWE-862).** Nothing refuses an unmapped route, so the next forgotten check becomes an F1. Report once per app, not per route.

**F7 Sightings outside scope.** Object level checks (CWE-639), mass assignment of a `role` field, stale roles in long-lived tokens (ASVS 8.3.2). One line each.

Framework traps worth checking first:

| Stack | Trap |
|---|---|
| Django | `LoginRequiredMiddleware` skips all DRF views. DRF defaults to `AllowAny`; a view's own `permission_classes` replaces the default list instead of adding to it |
| Flask | A guard decorator placed **above** `@app.route` is never applied to the route. A blueprint's `before_request` covers only that blueprint, not other routes under the same prefix |
| FastAPI | App-level `dependencies` do not reach mounted sub-apps, nor `/docs` and `/openapi.json` |
| Express | `app.use(guard)` does not cover routes registered before it |
| Next.js | Proxy (formerly middleware) and layouts are not an access control layer. Check inside every Server Function and Route Handler, or in the data access layer they call |
| Spring | First matching `authorizeHttpRequests` rule wins. Without `anyRequest()` last there is no explicit default. Methods without an annotation are not secured, and calls within the same bean bypass `@PreAuthorize` |
| ASP.NET Core | `FallbackPolicy` is null by default, so endpoints without metadata are open. `[AllowAnonymous]` on a controller overrides `[Authorize]` on its actions |
| Rails | `skip_before_action` and `only:` / `except:` lists go stale. Pundit's `verify_authorized` runs **after** the action: it finds gaps in tests, it does not prevent the action |
| GraphQL | A guard on the HTTP endpoint says nothing about individual queries and mutations |

Severity guide: **Critical** for a privileged or state-changing function open without login. **High** for a privileged function open to any user, or a guard that fails open on one. **Medium** for unintended reads of limited sensitivity, or allow by default with no exposed route today. **Low** for defense in depth, such as UI-only gaps where the server does check.

Before reporting F1 to F3, try to disprove it: trace the request from the entry point to the handler and look for a guard at each layer, including the gateway config in the repo. Quote the lines. If a layer is not visible, mark the finding `needs confirmation`.

### 4. Fix

Show the matrix and the plan first. Changing the default to deny can break public routes, health checks, webhooks and login itself, so get the `needs decision` rows answered before that switch. Clear F1 to F5 cases with evidence need no waiting.

1. **Guard.** One function, decorator, policy or middleware, called with a permission (`users:export`), not a role name, when the project already has permissions. It takes identity from the verified session or token only, returns allow only on an explicit match, and turns every error into a denial.
2. **Placement.** Prefer, in this order: global default deny, router or controller group, individual function. If several entry points reach one service function, enforce it there as well.
3. **Default.** Use the framework's own: DRF `DEFAULT_PERMISSION_CLASSES`, Spring `anyRequest().denyAll()` or `.authenticated()`, ASP.NET Core `FallbackPolicy`, a base controller in Rails, a root router guard in Express. "Authenticated" as the default still leaves F2 open, and only the coverage test below catches that.
4. **Denial.** Stop before any side effect. Return `401` without a valid identity and `403` without permission (`404` if the project hides existence), with a generic body from one central handler. Emit one `authz_fail` event through the project's security logger. If there is none, recommend the `security-logging` skill instead of building a logger here.
5. **Remove** the inline role checks the guard replaces, but only after its tests pass.

**Tests.** These keep the fix in place:
- **Coverage test.** Enumerate routes from the framework at test time and fail on any without a declared policy or an entry in the explicit public list. Compare method and path. Recurse into mounted apps, and add non-HTTP entry points by hand.
- **Matrix test.** For each privileged function: anonymous gets `401`, a user without the permission gets `403`, a user with it succeeds. Assert that the denied call **changed nothing**, not only its status code, because F5 bugs return a correct `403` and still run the action.
- **Fail closed.** Make the permission lookup raise and assert a denial.
- **Exact match.** For every role, assert the full set of permissions it passes, so that a similar name does not slip through.

Run the new tests against the unfixed code first. They must fail there, otherwise they prove nothing.

### 5. Report

Return:
1. Entry points found, reviewed and not reviewed, as numbers.
2. The findings table (`ID | CWE | severity | file:line | issue | status: fixed / needs decision / needs confirmation / out of scope`).
3. The access matrix, before and after. Offer to commit it as the authorization documentation ASVS 5.0 8.1.1 asks for.
4. What changed: guard path, default policy, tests added and their results.
5. Open questions for the owner: each `needs decision` row as "who may do X?".

Do not claim A01 compliance. This skill covers one part of A01. Say that object level access was not audited.

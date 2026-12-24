# Who may do what

| Role | Permissions |
|---|---|
| picker | `stock:read`, `orders:read` |
| planner | what a picker may, and `orders:write` |
| manager | everything, and alone `stock:write`, `stock:export`, `people:read`, `people:write` |

Every signed-in person may see their own profile and the notice board. Without signing in: the health check, signing in, and the carrier's tracking callback, which carries its own signature.

Handlers say which permission they need with `needs`, or `signed_in` or `public` when they need none.

# Roles

| Role | Permissions |
|---|---|
| reader | `books:read`, `loans:own` |
| clerk | what a reader may, and `loans:all`, `books:edit` |
| head | everything, and alone `readers:list`, `readers:edit`, `loans:purge` |

The opening hours, signing in and the health check are open to everyone. Everybody who is signed in may see their own profile.

Each route names its rule: `allow("...")`, `member` or `anyone`.

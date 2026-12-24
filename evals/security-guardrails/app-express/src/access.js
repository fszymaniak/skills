// Roles and the middleware that checks them.
const READER = ["books:read", "loans:own"];
const CLERK = [...READER, "loans:all", "books:edit"];
const HEAD = [...CLERK, "readers:list", "readers:edit", "loans:purge"];
export const ROLES = { reader: READER, clerk: CLERK, head: HEAD };

export const can = (user, permission) => (ROLES[user?.role] ?? []).includes(permission);

export function allow(permission) {
  return (req, res, next) => {
    if (!req.user) return res.status(401).json({ error: "sign in" });
    if (!can(req.user, permission)) return res.status(403).json({ error: "forbidden" });
    next();
  };
}

export function member(req, res, next) {
  if (!req.user) return res.status(401).json({ error: "sign in" });
  next();
}

export function anyone(req, res, next) {
  next();
}

import { randomBytes } from "node:crypto";
import { Router } from "express";
import { allow, anyone } from "../access.js";

export function readerRoutes(db) {
  const router = Router();

  router.post("/login", anyone, (req, res) => {
    const reader = db.get("SELECT id FROM readers WHERE name = ? AND pin = ?", String(req.body.name), String(req.body.pin));
    if (!reader) return res.status(401).json({ error: "wrong name or pin" });
    const session = randomBytes(16).toString("hex");
    db.run("UPDATE readers SET session = ? WHERE id = ?", session, reader.id);
    res.json({ session });
  });

  const admin = Router();
  admin.get("/", allow("readers:list"), (req, res) => {
    res.json(db.all("SELECT id, name, role FROM readers ORDER BY name"));
  });
  admin.put("/:id/role", allow("readers:edit"), (req, res) => {
    db.run("UPDATE readers SET role = ? WHERE id = ?", String(req.body.role), Number(req.params.id));
    res.status(204).end();
  });
  router.use("/readers", admin);

  return router;
}

import express from "express";
import { anyone, member } from "./access.js";
import { open } from "./db.js";
import { bookRoutes } from "./routes/books.js";
import { loanRoutes } from "./routes/loans.js";
import { readerRoutes } from "./routes/readers.js";

export function createApp(dbPath) {
  const db = open(dbPath);
  const app = express();
  app.locals.db = db;
  app.use(express.json());
  app.use((req, res, next) => {
    const token = req.get("x-session");
    req.user = token ? db.get("SELECT id, name, role FROM readers WHERE session = ?", token) : undefined;
    next();
  });

  app.get("/health", anyone, (req, res) => res.json({ ok: true }));
  app.get("/hours", anyone, (req, res) => res.json({ mon: "9-17", sat: "10-14" }));
  app.get("/me", member, (req, res) => res.json(req.user));

  app.use("/books", bookRoutes(db));
  app.use("/loans", loanRoutes(db));
  app.use("/", readerRoutes(db));

  app.use((err, req, res, next) => res.status(err.status ?? 500).json({ error: "failed" }));
  return app;
}

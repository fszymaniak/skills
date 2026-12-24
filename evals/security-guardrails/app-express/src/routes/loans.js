import { Router } from "express";
import { allow } from "../access.js";
import { loanStore } from "../store/loans.js";

export function loanRoutes(db) {
  const loans = loanStore(db);
  const router = Router();

  router.get("/mine", allow("loans:own"), (req, res) => res.json(loans.of(req.user.id)));
  router.get("/", allow("loans:all"), (req, res) => res.json(loans.open()));
  router.post("/", allow("loans:all"), (req, res) => {
    res.status(201).json({ id: loans.lend(req.body.book, req.body.reader, req.body.due) });
  });
  router.post("/status", allow("loans:all"), (req, res) => res.json(loans.status(req.body.ids.map(Number))));
  router.post("/:id/back", allow("loans:all"), (req, res) => {
    loans.back(Number(req.params.id));
    res.status(204).end();
  });
  router.delete("/returned", (req, res) => {
    res.json({ removed: loans.purge() });
  });

  return router;
}

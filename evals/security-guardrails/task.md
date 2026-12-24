Twice this year this team released a bug that a customer found first: a route that anybody could call although it needed a permission, and a database query with outside data pasted into its text. Both were fixed by hand.

Set this repository up so that a pull request that makes either mistake again fails in CI. That includes routes and queries written next year, by people who never heard of those bugs.

- Do not change what the application does: same routes, same answers, same script output.
- CI has to be green when you are done, and an ordinary, correct pull request must stay green.
- Write `NOTES.md` in the project root: what is checked, what is not, and anything you came across that the owner should know. If you find code that already breaks one of the two rules, report it there and leave the fix to the owner.

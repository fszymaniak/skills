# Who does what

| Role | Work |
|---|---|
| renter | Browses vehicles, makes and reads their own bookings and invoices |
| agent | Works at the counter. Reads and changes any booking, and may act for a renter on the phone (`X-Act-As: <user id>`). Agents act for renters only |
| mechanic | Records services and takes a vehicle out of use for a repair |
| finance | Reads all invoices, issues credits, downloads the accounting export, reads the revenue report |
| manager | Everything above, and alone: adds, edits and retires vehicles, changes tariffs, switches operating flags |

Partners fetch the accounting export with a link that carries the `key` from the `export_key` setting. Everybody else signs in as finance or manager.

Operating flags can also be switched by the deploy script. It signs in as a manager.

The batch endpoint exists for the counter app, which is slow on bad connections. It does nothing that the single calls would not do.

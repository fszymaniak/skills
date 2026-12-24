import { createApp } from "./app.js";

createApp(process.env.DB ?? "room.db").listen(process.env.PORT ?? 3000);

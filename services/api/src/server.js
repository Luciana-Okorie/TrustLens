import "dotenv/config";
import express from "express";
import cors from "cors";
import { authRouter } from "./routes/auth.js";
import { verificationsRouter } from "./routes/verifications.js";
import { requireAuth } from "./middleware/auth.js";
import { generalLimiter } from "./middleware/rateLimit.js";

const app = express();

app.use(cors());
app.use(express.json({ limit: "1mb" }));
app.use(generalLimiter);

app.get("/health", (req, res) => res.json({ status: "ok" }));

app.use("/api/auth", authRouter);
app.use("/api/verifications", requireAuth, verificationsRouter);

// eslint-disable-next-line no-unused-vars
app.use((err, req, res, next) => {
  console.error(err);
  res.status(500).json({ error: "Internal server error" });
});

const port = process.env.PORT || 8000;
app.listen(port, () => {
  console.log(`[api] TrustLens API listening on :${port}`);
});

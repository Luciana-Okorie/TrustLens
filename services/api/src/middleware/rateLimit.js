import rateLimit from "express-rate-limit";

export const generalLimiter = rateLimit({
  windowMs: Number(process.env.RATE_LIMIT_WINDOW_MS || 60_000),
  limit: Number(process.env.RATE_LIMIT_MAX || 100),
  standardHeaders: true,
  legacyHeaders: false,
  // Prefer authenticated user id when available so limits track the
  // person, not just the IP (important behind shared NATs/proxies).
  keyGenerator: (req) => req.user?.id || req.ip,
});

// Tighter limit specifically on verification creation — this is the
// expensive endpoint (LLM calls, retrieval) most worth protecting from abuse.
export const verifyLimiter = rateLimit({
  windowMs: Number(process.env.RATE_LIMIT_WINDOW_MS || 60_000),
  limit: Number(process.env.VERIFY_RATE_LIMIT_MAX || 10),
  standardHeaders: true,
  legacyHeaders: false,
  keyGenerator: (req) => req.user?.id || req.ip,
  message: { error: "Too many verification requests, slow down." },
});

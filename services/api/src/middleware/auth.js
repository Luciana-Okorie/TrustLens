import jwt from "jsonwebtoken";

export function requireAuth(req, res, next) {
  const header = req.headers.authorization || "";
  // EventSource (used for SSE progress) can't set custom headers, so the
  // stream endpoint is allowed to pass the token as a query param instead.
  // Everywhere else, only the Authorization header is honored.
  const token = header.startsWith("Bearer ")
    ? header.slice(7)
    : req.query.token || null;

  if (!token) {
    return res.status(401).json({ error: "Missing bearer token" });
  }

  try {
    const payload = jwt.verify(token, process.env.JWT_SECRET);
    req.user = { id: payload.sub, email: payload.email };
    next();
  } catch (err) {
    return res.status(401).json({ error: "Invalid or expired token" });
  }
}

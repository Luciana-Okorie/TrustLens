import IORedis from "ioredis";
import "dotenv/config";

export const connection = new IORedis(process.env.REDIS_URL || "redis://localhost:6379", {
  maxRetriesPerRequest: null, // required by BullMQ
});

connection.on("error", (err) => {
  console.error("[redis] connection error:", err.message);
});

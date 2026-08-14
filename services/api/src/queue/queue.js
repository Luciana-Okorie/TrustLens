import { Queue } from "bullmq";
import { connection } from "../redis.js";

export const VERIFICATION_QUEUE_NAME = "verification-processing";

export const verificationQueue = new Queue(VERIFICATION_QUEUE_NAME, {
  connection,
  defaultJobOptions: {
    attempts: 3,
    backoff: { type: "exponential", delay: 2000 },
    removeOnComplete: 500,
    removeOnFail: 500,
  },
});

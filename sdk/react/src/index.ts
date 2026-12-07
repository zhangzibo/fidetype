/**
 * Fidetype React component: show what the trust guard typed (COMMIT), offered (OFFER, ASK, OFFER_WORDS) or
 * withheld (ABSTAIN). Offered text goes into the user's text only after the user picks it.
 * Decisions are read through `@fidetype/sdk` (`DecisionTracker`).
 * Styles: `import "@fidetype/react/styles.css"`.
 */
export { FidetypeTyping } from "./FidetypeTyping.js";
export type { FidetypeTypingProps } from "./FidetypeTyping.js";
export type { TypingFeedbackRecord } from "./typingFeedbackRecord.js";
export { useFidetypeDecisions, entryText } from "./useFidetypeDecisions.js";
export type {
  Announcement, DecisionInput, EntryKind, EntryState, FeedbackOp, FidetypeTypingState, TypingEntry, TypingFeedback,
  UseFidetypeDecisionsOptions,
} from "./useFidetypeDecisions.js";
// Re-exported from the SDK (one copy of the full / prefix commit rule).
export { commitExtent } from "@fidetype/sdk";
export type { CommitExtent } from "@fidetype/sdk";

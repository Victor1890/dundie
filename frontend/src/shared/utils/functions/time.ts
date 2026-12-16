/**
 * Pause execution
 * @param ms {number} milliseconds
 * @returns {Promise<void>}
 * @example
 * ```ts
 * await sleep(1000); // pause for 1 second
 * ```
 */
export const sleep = (ms: number): Promise<void> => {
  return new Promise((resolve) => setTimeout(resolve, ms));
};

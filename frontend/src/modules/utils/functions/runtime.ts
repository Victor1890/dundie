export function readRuntimeConfig<T extends string | number | boolean>(
  key: string,
  defaultValue?: T,
): T {
  // @ts-ignore
  if (typeof window !== "undefined" && window.dundie?.__env__) {
    // @ts-ignore
    const runtimeValue = window.dundie.__env__[key];
    if (runtimeValue) return runtimeValue as unknown as T;
  }

  console.log("process.env:", process.env);

  const processValue = process.env[key];
  if (processValue) return processValue as unknown as T;

  if (defaultValue) return defaultValue;

  console.log(
    `Runtime configuration for key "${key}" is missing and no default value was provided.`,
    process.env,
  );
  throw new Error(
    `Runtime configuration for key "${key}" is missing and no default value was provided.`,
  );
}

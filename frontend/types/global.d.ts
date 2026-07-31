export declare global {

    interface Window {
        dundue?: {
            __env__?: Record<string, string | undefined>
        }
    }

    /**
     * A type that represents a value that can be either a promise or a direct value.
     * @template T - The type of the value.
     * @returns {MaybePromise<T>} - The value or a promise that resolves to the value.
     * 
     * @example
     * // A function that returns a string or a promise that resolves to a string
     * function getString(): MaybePromise<string> {
     *   return "Hello, World!";
     * }
     */
    type MaybePromise<T> = T | Promise<T>;

    type Prettify<T> = {
        [K in keyof T]: T[K];
    } & {};

    type NestedKeyOf<T> = {
        [K in keyof T & (string | number)]: T[K] extends object ? `${K}` | `${K}.${NestedKeyOf<T[K]>}` : `${K}`;
    }[keyof T & (string | number)];

}



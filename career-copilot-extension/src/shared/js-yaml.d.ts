declare module "*.mjs" {
  export const JSON_SCHEMA: unknown;
  export function load(input: string, options?: { schema?: unknown }): unknown;
}

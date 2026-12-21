/**
 * Copyright (c) 2026, RTE (https://www.rte-france.com)
 *
 * See AUTHORS.txt
 *
 * This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy of the MPL was not distributed with this
 * file, You can obtain one at http://mozilla.org/MPL/2.0/.
 *
 * SPDX-License-Identifier: MPL-2.0
 *
 * This file is part of the Antares project.
 */

import type { L, O } from "ts-toolbelt";

/**
 * Allow to use `any` with `Promise` type without disabling ESLint rule.
 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type PromiseAny = Promise<any>;

/**
 * Allow to define an empty object.
 * Don't use `{}` as a type. `{}` actually means "any non-nullish value".
 */
export type EmptyObject = Record<string, never>;

/**
 * Make all properties in T optional, except for those specified by K.
 */
export type PartialExceptFor<T, K extends keyof T> = O.Required<Partial<T>, K>;

/**
 * Make specified properties in T optional.
 */
export type PartialBy<T, K extends keyof T> = Omit<T, K> & Partial<Pick<T, K>>;

export function tuple<T extends unknown[]>(...items: T): T {
  return items;
}

/**
 * Check if a value is included in a list with type inference.
 *
 * @param value - The value to check.
 * @param list - The list to check against.
 * @returns `true` if the value is included in the list, `false` otherwise.
 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export function includes<T, U extends any[]>(value: T, list: U): value is L.UnionOf<U> {
  return list.includes(value);
}

/**
 * Array type that guarantees at least one element of type T.
 *
 * @template T - Element type
 * @example
 * const valid: NonEmptyArray<number> = [1, 2, 3]; // OK
 * const invalid: NonEmptyArray<number> = []; // Error
 */
export type NonEmptyArray<T> = [T, ...T[]];

/**
 * Type that excludes `null` from all properties of T.
 * Useful for types that may have nullable properties.
 *
 * @template T - The type to exclude null from
 * @example
 * type MyType = { a: string | null; b: number | null };
 * type NonNullMyType = ExcludeNullFromProps<MyType>; // { a: string; b: number }
 */
export type ExcludeNullFromProps<T> = { [K in keyof T]: Exclude<T[K], null> };

/**
 * Converts a boolean type to its string representation.
 * If T is not a boolean, it returns T unchanged.
 *
 * @template T - The type to convert.
 * @example
 * type Type1 = BooleanToStringOrIdentity<boolean>; // "false" | "true"
 * type Type2 = BooleanToStringOrIdentity<"foo" | true>; // "foo" | "true"
 * type Type3 = BooleanToStringOrIdentity<"baz">; // "baz"
 */
export type BooleanToStringOrIdentity<T> = T extends true ? "true" : T extends false ? "false" : T;

/**
 * Require either all or none of the specified properties in T.
 *
 * @template T - The object type.
 * @template K - Keys that must be all defined or all omitted. Defaults to all keys of T.
 *
 * @example All keys (K defaults to keyof T)
 * type Params = { studyId: string; outputId: string };
 * type OptionalParams = RequireAllOrNone<Params>;
 *
 * const a: OptionalParams = { studyId: "1", outputId: "2" }; // OK
 * const b: OptionalParams = {}; // OK
 * const c: OptionalParams = { studyId: "1" }; // Error
 *
 * @example Only some keys (other keys are unchanged)
 * type Query = { search: string; studyId: string; outputId: string };
 * type OptionalQuery = RequireAllOrNone<Query, "studyId" | "outputId">;
 *
 * const d: OptionalQuery = { search: "x", studyId: "1", outputId: "2" }; // OK
 * const e: OptionalQuery = { search: "x" }; // OK
 * const f: OptionalQuery = { search: "x", outputId: "2" }; // Error
 * const g: OptionalQuery = { studyId: "1", outputId: "2" }; // Error: `search` is required
 */
export type RequireAllOrNone<T, K extends keyof T = keyof T> = Omit<T, K> &
  (Required<Pick<T, K>> | Partial<Record<K, never>>);

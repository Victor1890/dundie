import type { IFieldConfig } from "./types";

export interface IFormWizard {
    name: string;
    sections: Array<IFormWizardSection>;
    logic?: Array<IFormWizardLogic>;
}

export interface IFormWizardSection {
    title?: string;
    description?: string;
    fields: Array<IFormWizardField>;
}

export interface IFormWizardField extends IFieldConfig<object> {
    rules?: Array<IFieldWizardValidationRule>;
}

export type FieldWizardValidationRuleName =
    | 'nonempty'
    | 'min'
    | 'max'
    | 'email'
    | 'regex'
    | 'url'
    | 'length'
    | 'uuid'
    | 'positive';

export interface IFieldWizardValidationRule {
    type: FieldWizardValidationRuleName
    value?: string | number
    message?: string
}

/**
 * Operators for evaluating wizard conditions on form fields.
 *
 * Categories:
 * - Validators: `IS_VALID`, `IS_EMPTY`, `IS_NOT_EMPTY` — derive truthiness from current field value and validation state.
 * - Comparators: `EQUALS`, `NOT_EQUALS`, `GREATER_THAN`, `LESS_THAN`, `GREATER_THAN_EQUALS`, `LESS_THAN_EQUALS`, `CONTAINS` — compare the field value to the provided `value`.
 * - Grouping: `AND`, `OR` — used only at the `IFormWizardLogic` level to aggregate multiple conditions; excluded from per-condition operators.
 *
 * Type compatibility notes:
 * - Numeric comparisons require a numeric field/value.
 * - `EQUALS`/`NOT_EQUALS` support string, number, and boolean.
 * - `CONTAINS` typically checks substring inclusion for strings.
 */
export enum FieldWizardOperatorEnum {
    /** Field passes validation rules (no errors). */
    IS_VALID = 'IS_VALID',
    /** Field has no value (empty string, null, undefined). */
    IS_EMPTY = 'IS_EMPTY',
    /** Field contains a value (non-empty). */
    IS_NOT_EMPTY = 'IS_NOT_EMPTY',
    /** Logical AND for aggregating multiple conditions (logic-level only). */
    AND = 'AND',
    /** Logical OR for aggregating multiple conditions (logic-level only). */
    OR = 'OR',
    /** Field value strictly equals the provided value. */
    EQUALS = 'EQUALS',
    /** Field value strictly equals the provided value, ignoring case. */
    EQUALS_CASE_INSENSITIVE = 'EQUALS_CASE_INSENSITIVE',
    /** Field value does not equal the provided value. */
    NOT_EQUALS = 'NOT_EQUALS',
    /** Field value is greater than the provided numeric value. */
    GREATER_THAN = 'GREATER_THAN',
    /** Field value is less than the provided numeric value. */
    LESS_THAN = 'LESS_THAN',
    /** Field value is greater than or equal to the provided numeric value. */
    GREATER_THAN_EQUALS = 'GREATER_THAN_EQUALS',
    /** Field value is less than or equal to the provided numeric value. */
    LESS_THAN_EQUALS = 'LESS_THAN_EQUALS',
    /** Field (string) contains the provided substring value. */
    CONTAINS = 'CONTAINS'
}

/**
 * Actions to perform on target fields when a condition evaluates to true.
 *
 * UI behavior intent:
 * - `DISABLE`/`ENABLE`: toggle interactive availability.
 * - `HIDE`/`SHOW`: toggle visual visibility.
 * - `ENABLE_READ_ONLY`/`DISABLE_READ_ONLY`: toggle editability while visible.
 * - `SET_VALUE`: programmatically assign the field value.
 */
export enum FieldWizardActionTypeEnum {
    /** Make the field non-interactive (disabled). */
    DISABLE = 'DISABLE',
    /** Make the field interactive (enabled). */
    ENABLE = 'ENABLE',
    /** Hide the field from the UI. */
    HIDE = 'HIDE',
    /** Show the field in the UI. */
    SHOW = 'SHOW',
    /** Render the field as read-only (cannot be edited). */
    ENABLE_READ_ONLY = 'ENABLE_READ_ONLY',
    /** Allow the field to be edited (not read-only). */
    DISABLE_READ_ONLY = 'DISABLE_READ_ONLY',
    /** Assign a specific value to the field. */
    SET_VALUE = 'SET_VALUE',
    /** Set a custom error message on the field. */
    SET_ERROR_MESSAGE = 'SET_ERROR_MESSAGE'
}

/**
 * Single action applied to a target field when a condition is met.
 *
 * - `type`: the action to execute (enable/disable/show/hide/read-only/set value).
 * - `targetFieldName`: the field to affect (supports the naming used in `IFormWizardField`).
 * - `value`: optional payload for actions like `SET_VALUE`.
 *
 * @example
 * const action: IFormWizardAction = {
 *   type: FieldWizardActionTypeEnum.ENABLE,
 *   targetFieldName: 'licenseNumber'
 * };
 */
interface IFormWizardAction {
    type: FieldWizardActionTypeEnum;
    targetFieldName: string;
    value?: string | number | boolean;
}

/**
 * A predicate evaluated against a single field. If true, its `actions` are applied.
 *
 * - `fieldName`: the field whose value/validity is checked.
 * - `operator`: non-group operator (AND/OR excluded) that defines the test.
 * - `value`: optional value used by comparator operators.
 * - `actions`: actions to execute when this condition evaluates to true.
 *
 * @remarks
 * Operators and values must be type-compatible (e.g., numeric comparisons require numbers).
 */
interface IFormWizardCondition {
    fieldName: string;
    operator: Exclude<FieldWizardOperatorEnum, FieldWizardOperatorEnum.AND | FieldWizardOperatorEnum.OR>;
    value?: string | number | boolean;
    actions: Array<IFormWizardAction>
}


/**
 * Aggregates multiple conditions using a logical operator.
 *
 * - `operator`: logical aggregator (`AND` or `OR`).
 * - `conditions`: the set of predicates to evaluate and aggregate.
 *
 * @example
 * const logic: IFormWizardLogic = {
 *   operator: FieldWizardOperatorEnum.AND,
 *   conditions: [
 *     {
 *       fieldName: 'age',
 *       operator: FieldWizardOperatorEnum.GREATER_THAN_EQUALS,
 *       value: 18,
 *       actions: [
 *         { type: FieldWizardActionTypeEnum.ENABLE, targetFieldName: 'licenseNumber' }
 *       ]
 *     }
 *   ]
 * };
 */
export interface IFormWizardLogic {
    operator: FieldWizardOperatorEnum.AND | FieldWizardOperatorEnum.OR;
    conditions: Array<IFormWizardCondition>;
}
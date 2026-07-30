import { FieldWizardOperatorEnum } from "../form.types";

/**
 * Class to evaluate conditions for form fields.
 * This class provides a static method to evaluate a condition against a field's value.
 * It supports various operators such as equals, not equals, greater than, less than, etc.
 * @example
 * const isFieldEmpty = ConditionEvaluator.evaluate(field, { operator: FieldOperatorEnum.IS_EMPTY });
 * const isFieldEqual = ConditionEvaluator.evaluate(field, { operator: FieldOperatorEnum.EQUALS, value: "test" });
 */
export class ConditionEvaluator {
    /**
     * Evaluates a condition against a field's value.
     * @param field The form field to evaluate the condition against.
     * @param condition The condition to evaluate.
     * @returns True if the condition is met, false otherwise.
     */
    public evaluate(condition: {
        fieldName: string;
        operator: Exclude<FieldWizardOperatorEnum, FieldWizardOperatorEnum.AND | FieldWizardOperatorEnum.OR>;
        value?: string | number | boolean;
    },
        currentValues: Record<string, string | number | boolean | Array<string>>
    ): boolean {
        const fieldValue = currentValues[condition.fieldName];
        const resolvedValue = this.resolveValue(condition.value, currentValues);

        switch (condition.operator) {
            case FieldWizardOperatorEnum.IS_VALID: {
                // Without access to react-hook-form errors here, treat non-empty as proxy for valid.
                return !this.isEmpty(fieldValue);
            }
            case FieldWizardOperatorEnum.IS_EMPTY:
                return this.isEmpty(fieldValue);
            case FieldWizardOperatorEnum.IS_NOT_EMPTY:
                return !this.isEmpty(fieldValue);
            case FieldWizardOperatorEnum.EQUALS:
                return fieldValue === resolvedValue;
            case FieldWizardOperatorEnum.NOT_EQUALS:
                return fieldValue !== resolvedValue;
            case FieldWizardOperatorEnum.EQUALS_CASE_INSENSITIVE:
                const fieldValueStr = fieldValue == null ? '' : String(fieldValue).toLowerCase();
                const resolvedStr = resolvedValue == null ? '' : String(resolvedValue).toLowerCase();
                return fieldValueStr === resolvedStr;
            case FieldWizardOperatorEnum.CONTAINS:
                return typeof fieldValue === 'string' && typeof resolvedValue === 'string'
                    ? fieldValue.includes(resolvedValue)
                    : false;
            case FieldWizardOperatorEnum.GREATER_THAN: {
                const a = this.toNumber(fieldValue);
                const b = this.toNumber(resolvedValue);
                return a !== null && b !== null ? a > b : false;
            }
            case FieldWizardOperatorEnum.LESS_THAN: {
                const a = this.toNumber(fieldValue);
                const b = this.toNumber(resolvedValue);
                return a !== null && b !== null ? a < b : false;
            }
            case FieldWizardOperatorEnum.GREATER_THAN_EQUALS: {
                const a = this.toNumber(fieldValue);
                const b = this.toNumber(resolvedValue);
                return a !== null && b !== null ? a >= b : false;
            }
            case FieldWizardOperatorEnum.LESS_THAN_EQUALS: {
                const a = this.toNumber(fieldValue);
                const b = this.toNumber(resolvedValue);
                return a !== null && b !== null ? a <= b : false;
            }
            default:
                return false;
        }
    }

    private isEmpty(val: unknown): boolean {
        return val === undefined || val === null || (typeof val === 'string' && val.trim() === '');
    }

    private toNumber(val: unknown): number | null {
        if (typeof val === 'number') return val;
        if (typeof val === 'string' && val.trim() !== '') {
            const n = Number(val);
            return Number.isFinite(n) ? n : null;
        }
        return null;
    }

    /**
     * Resolve placeholder values like "{authorizer.confirmEmail}" using current form values.
     */
    private resolveValue(value: unknown, currentValues: Record<string, string | number | boolean | Array<string>>): unknown {
        if (typeof value === 'string') {
            // return currentValues[value] ?? value;
            const match = value.match(/^\{(.+?)\}$/);
            if (match) {
                const refName = match[1];
                return currentValues[refName];
            }
        }
        return value;
    }
}


import { z } from 'zod';
import type { IFieldWizardValidationRule, IFormWizardField } from '../form.types';

const DEFAULT_INVALID_MESSAGE = "This field is invalid"

export class SchemaValidationBuilder {
    private schema: z.ZodTypeAny;
    private field: IFormWizardField;

    constructor(field: IFormWizardField) {
        this.field = field;
        this.schema = this.getBaseSchema();
    }

    private getBaseSchema(): z.ZodTypeAny {
        switch (this.field.type) {
            case 'text':
            case 'textarea':
            case 'pattern':
            case 'combobox':
            case 'date':
                return z.string({
                    error: DEFAULT_INVALID_MESSAGE
                }).trim();
            case 'number':
                return z.coerce.number({
                    error: DEFAULT_INVALID_MESSAGE
                });
            default:
                return z.string({
                    error: DEFAULT_INVALID_MESSAGE
                });
        }
    }

    private applyRule({ type, message, value }: IFieldWizardValidationRule) {

        const ruleAppliers: Record<string, (schema: z.ZodTypeAny) => z.ZodTypeAny> = {
            ZodString: (schema) => {
                if (!(type in schema)) throw new Error(`Validation rule "${type}" is not supported for this schema type.`);
                const method = (schema as any)[type] as (value?: any, options?: string) => z.ZodString;
                return method.apply(schema, value ? [type === 'regex' ? new RegExp(String(value)) : value, message] : [message]);
            },
            ZodNumber: (schema) => {
                if (!(type in schema)) throw new Error(`Validation rule "${type}" is not supported for this schema type.`);
                const method = (schema as any)[type] as (value?: any, options?: string) => z.ZodNumber;
                return method.apply(schema, value ? [value, message] : [message]);
            },
        };


        const schemaType = this.schema.constructor.name;
        const applier = ruleAppliers[schemaType];

        // eslint-disable-next-line @typescript-eslint/no-unnecessary-condition
        if (!applier) throw new Error(`Schema type "${schemaType}" is not supported.`);

        this.schema = applier(this.schema) as any;

    }

    private applyDefaultValue(): void {
        const defaultValue = this.field.value;
        if (!defaultValue) return;

        if (this.field.type === 'number') {
            const normalizedValue = typeof defaultValue === 'number' ? defaultValue : Number(defaultValue);
            if (Number.isNaN(normalizedValue)) return;
            this.schema = this.schema.default(normalizedValue);
            return;
        }

        this.schema = this.schema.default(defaultValue);
    }

    public build() {
        if (this.field.rules?.length) {
            for (const rule of this.field.rules) this.applyRule(rule);
        }

        this.applyDefaultValue();

        return this.schema;
    }
}
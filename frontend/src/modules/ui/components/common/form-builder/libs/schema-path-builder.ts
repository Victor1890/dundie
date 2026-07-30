import { z } from 'zod';
import { ConditionEvaluator } from './condition-evaluator';
import { SchemaValidationBuilder } from './schema-validation-builder';
import type { IFormWizardField, IFormWizardLogic, IFormWizardSection } from '../form.types';
import { FieldWizardActionTypeEnum, FieldWizardOperatorEnum } from '../form.types';


type Schema = z.ZodObject<z.ZodRawShape>;

export class SchemaPathBuilder {

    private schemaObject: Record<string, any> = {};
    private evaluator: ConditionEvaluator

    constructor(
        private sections: Array<IFormWizardSection>,
        private logic?: Array<IFormWizardLogic>
    ) {
        this.evaluator = new ConditionEvaluator()
    }

    public build(): Schema {
        for (const section of this.sections) this.processSection(section);
        const baseSchema = z.object(this.schemaObject) as Schema;
        return this.processLogic(baseSchema)
    }

    private processLogic(baseSchema: Schema): Schema {

        if (!this.logic?.length) return baseSchema

        const schemaWithLogic = baseSchema.superRefine((data, context) => {
            const flatValues = this.flattenValues(data);

            for (const rule of this.logic!) {
                const results = rule.conditions.map(cond => this.evaluator.evaluate(cond, flatValues));

                const shouldApply = rule.operator === FieldWizardOperatorEnum.AND
                    ? results.every(Boolean)
                    : results.some(Boolean);

                if (shouldApply) continue;

                for (const cond of rule.conditions) {
                    for (const action of cond.actions) {
                        if (action.type === FieldWizardActionTypeEnum.SET_ERROR_MESSAGE) {
                            context.addIssue({
                                code: 'custom',
                                message: String(action.value ?? 'Valor inválido'),
                                path: [action.targetFieldName]
                            })
                        }
                    }
                }
            }
        })

        return schemaWithLogic
    }

    private flattenValues(
        data: Record<string, unknown>,
        prefix = ''
    ): Record<string, string | number | boolean> {
        const result: Record<string, string | number | boolean> = {};
        for (const [key, value] of Object.entries(data)) {
            const path = prefix ? `${prefix}.${key}` : key;
            if (value !== null && typeof value === 'object' && !Array.isArray(value)) {
                Object.assign(result, this.flattenValues(value as Record<string, unknown>, path));
            } else if (
                typeof value === 'string' ||
                typeof value === 'number' ||
                typeof value === 'boolean'
            ) {
                result[path] = value;
            }
        }
        return result;
    }

    private processSection(section: IFormWizardSection): void {
        const fields = section.fields
        for (const field of fields) {
            if (field.type === 'divider' || field.type === 'blank') continue;
            if (field.hidden) continue;
            if (!field.name) continue;
            const fieldSchema = this.generateSchemaByField(field);
            this.mergeZodShape(this.schemaObject, fieldSchema.shape);
        }
    }

    private generateSchemaByField(field: IFormWizardField): Schema {
        const schemaObject: Record<string, any> = {};
        let current = schemaObject;
        const parts = field.name.split(".");

        for (let i = 0; i < parts.length; i++) {
            const currentPart = parts[i];
            const nextPart = parts[i + 1];
            const nextIsArrayIndex = !isNaN(Number(nextPart));

            if (i === parts.length - 1) {
                current[currentPart] = new SchemaValidationBuilder(field).build();
                break;
            }

            if (nextIsArrayIndex) {
                if (!current[currentPart]) current[currentPart] = z.array(z.object({}));
                const arraySchema = current[currentPart] as z.ZodArray<z.ZodObject<any>>;
                current = (arraySchema._def.type as unknown as z.ZodObject<any>).shape;
                i++;
            } else {
                if (!current[currentPart]) current[currentPart] = z.object({});
                current = current[currentPart].shape;
            }
        }

        // console.log("Generated schema for field:", field.name, schemaObject);

        return z.object(schemaObject);
    }

    private mergeZodShape(target: Record<string, any>, incoming: Record<string, any>): void {
        for (const key of Object.keys(incoming)) {
            const incomingVal = incoming[key];
            const targetVal = target[key];

            if (targetVal === undefined) {
                target[key] = incomingVal;
                continue;
            }

            // Both are ZodObject -> merge inner shapes
            if (this.isZodObject(targetVal) && this.isZodObject(incomingVal)) {
                const mergedInner = { ...this.getObjectShape(targetVal) } as Record<string, any>;
                this.mergeZodShape(mergedInner, this.getObjectShape(incomingVal));
                target[key] = z.object(mergedInner);
                continue;
            }

            // Both are ZodArray<ZodObject> -> merge element object shapes
            if (this.isZodArrayOfObject(targetVal) && this.isZodArrayOfObject(incomingVal)) {
                const targetElemShape = this.getArrayElementObjectShape(targetVal);
                const incomingElemShape = this.getArrayElementObjectShape(incomingVal);
                const mergedElem = { ...targetElemShape } as Record<string, any>;
                this.mergeZodShape(mergedElem, incomingElemShape);
                target[key] = z.array(z.object(mergedElem));
                continue;
            }

            // Fallback: last-wins overwrite for conflicting or non-mergeable nodes
            target[key] = incomingVal;
        }
    }

    private isZodObject(val: unknown): val is z.ZodObject<any> {
        return val instanceof z.ZodObject;
    }

    private isZodArrayOfObject(val: unknown): val is z.ZodArray<z.ZodObject<any>> {
        if (!(val instanceof z.ZodArray)) return false;
        const elem = (val as any)._def?.type;
        return elem instanceof z.ZodObject;
    }

    private getObjectShape(obj: z.ZodObject<any>): Record<string, any> {
        return (obj as any).shape as Record<string, any>;
    }

    private getArrayElementObjectShape(arr: z.ZodArray<z.ZodObject<any>>): Record<string, any> {
        const elem = (arr as any)._def?.type as z.ZodObject<any>;
        return (elem as any).shape as Record<string, any>;
    }
}
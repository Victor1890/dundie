import { FieldWizardActionTypeEnum, type IFormWizardField } from "../form.types";

interface IAction {
    type: FieldWizardActionTypeEnum;
    targetFieldName: string;
    value?: string | number | boolean;
}

export class ActionHandler {

    public static apply(action: IAction, fieldsMap: Map<string, IFormWizardField>, fieldErrors: Map<string, string>): void {

        const field = fieldsMap.get(action.targetFieldName);
        if (!field) return;

        switch (action.type) {
            case FieldWizardActionTypeEnum.DISABLE:
                field.disabled = true;
                break;
            case FieldWizardActionTypeEnum.ENABLE:
                field.disabled = false;
                break;
            case FieldWizardActionTypeEnum.HIDE:
                field.rules = field.rules?.filter(rule => rule.type !== 'nonempty');
                field.hidden = true;
                break;
            case FieldWizardActionTypeEnum.SHOW:
                field.hidden = false;
                break;
            case FieldWizardActionTypeEnum.ENABLE_READ_ONLY:
                field.readOnly = true;
                break;
            case FieldWizardActionTypeEnum.DISABLE_READ_ONLY:
                field.readOnly = false;
                break;
            case FieldWizardActionTypeEnum.SET_VALUE:
                field.value = action.value as unknown as IFormWizardField['value'];
                break;
            case FieldWizardActionTypeEnum.SET_ERROR_MESSAGE:
                if (typeof action.value === 'string') fieldErrors.set(action.targetFieldName, action.value);
                break;
            default:
                break;
        }

    }
}
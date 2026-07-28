import type { ReactNode } from "react";
import type { Control, FieldValues } from "react-hook-form";

export type FieldConfigType =
    | 'number'
    | 'text'
    | 'textarea'
    | 'divider'
    | 'file'
    | 'password'
    | 'blank'
    | 'tel'
    | 'pattern'
    | 'combobox'
    | 'date';

export type FieldConfigXs = 12 | 11 | 10 | 9 | 8 | 7 | 6 | 5 | 4 | 3 | 2 | 1;

export type FieldValueType =
    | string
    | number
    | boolean
    | Date
    | Array<string>

export interface TextareaConfigI {
    /**
     * The maximum number of characters allowed in the textarea. This can be used to limit the length of user input and provide feedback on how many characters are remaining.
     * @example 500
     */
    maxLength?: number;

    /**
     * The minimum number of characters required in the textarea. This can be used to ensure that users provide sufficient information before submitting a form.
     * @example 50
     */
    minLength?: number;

    /**
     * Whether the textarea is resizable by the user. If true, users can adjust the size of the textarea by dragging its corner. If false, the textarea will have a fixed size defined by CSS.
     * @default false
     */
    resizable?: boolean;
}

export interface OptionIDateConfigI {
    /**
     * The minimum date that can be selected.
     */
    minDate?: Date;
    // /**
    //  * The maximum date that can be selected.
    //  */
    maxDate?: Date;
    // /**
    //  * The function to determine if a date is unavailable.
    //  */
    isDateUnavailable?: (_date: Date) => boolean;
}

export interface OptionIFieldConfigI {
    /**
     * The value of the option.
     */
    value: string;

    /**
     * The content to display as the label.
     */
    label: string;

    /**
     * The description of the option.
     */
    description?: string;
    // isAllowed?: boolean

    [key: string]: string | number | boolean | undefined;
}

export interface SelectOptionI {

    /**
     * The name(s) of the field(s) that this select input depends on.
     * @example single: dependentOn: "province"
     * @example multi:  dependentOn: ["province", "municipality"]
     */
    dependentOn?: string | string[];

    /**
     * The options for the select input.
     * When dependentOn is a string, dependentValue is that field's value.
     * When dependentOn is an array, dependentValue is a Record mapping each field name to its value.
     */
    options: Array<OptionIFieldConfigI> | ((dependentValue: string | Record<string, string>, options: { signal: AbortSignal }) => MaybePromise<Array<OptionIFieldConfigI>>);

    /**
     * loading state for the select input.
     */
    isLoading?: boolean;

    /**
     * custom content for the select input.
     */
    customContent?: (option: OptionIFieldConfigI & { selected?: string | Array<string> }) => ReactNode;
}

export interface OptionIRadioGroupConfigI extends SelectOptionI { }

export interface OptionIPatternConfigI {
    /**
     * The pattern to match the input value
     * @default '0000-0000-0000-0000'
     */
    format?: string;

    /**
     * The mode to use for the input
     * @default 'text'
     */
    inputMode?: 'none' | 'text' | 'tel' | 'url' | 'email' | 'numeric' | 'decimal' | 'search';
}

export interface OptionFileConfigI {
    /**
     * Accepted file types, specified as an array of MIME types or file extensions.
     * @example ['image/jpeg', 'image/png']
     * @default ['image/*']
     */
    acceptedFileTypes?: Array<string>;

    /**
     * Maximum file size in bytes. Files larger than this size will be rejected.
     * @example The weight of file will depend on the use case, but for example, for profile pictures, a common limit is 5MB.
     */
    maxFileSize: string;

    /**
     * Maximum number of files that can be uploaded. If multiple file uploads are allowed, this limits the total number of files that can be selected.
     * @example 5
     */
    maxFiles: number;

    /**
     * Handler function to clear a file from the selection
     * @param file The file to be cleared
     * @returns void
     */
    handleOnClear?: (file: string) => void;

    /** Handler that is called before the value is loaded. Should return a Promise that resolves to a boolean indicating whether to proceed. */
    beforeLoad?: (value: FieldValueType) => Promise<boolean>;

    /** When true, displays a cropper dialog after the user selects or captures an image. The cropped result is then passed through validation and handleChange. */
    crop?: boolean;

    /**
     * Size constraints for image files, including minimum and maximum dimensions and resolution. This is an optional configuration that can be used to validate image uploads against specific size requirements.
     */
    size?: Partial<{
        /**
         * Minimum width of the image in pixels. Images with a width smaller than this value will be rejected.
         * @example 800
         */
        minWidth?: number;

        /**
         * Minimum height of the image in pixels. Images with a height smaller than this value will be rejected.
         * @example 600
         */
        minHeight?: number;

        /**
         * Maximum width of the image in pixels. Images with a width larger than this value will be rejected.
         * @example 1920
         */
        maxWidth?: number;

        /**
         * Maximum height of the image in pixels. Images with a height larger than this value will be rejected.
         * @example 1080
         */
        maxHeight?: number;

        /**
         * Minimum resolution of the image in pixels. Images with a resolution smaller than this value will be rejected.
         * @example 300
         */
        minResolution?: number;

        /**
         * Maximum resolution of the image in pixels. Images with a resolution larger than this value will be rejected.
         * @example 600
         */
        maxResolution?: number;
    }>

    description?: Partial<{
        /**
         * Label while the file is uploading
         * @default 'Subiendo'
         */
        loading: string;

        /**
         * Label used to indicate to the user that an action can be cancelled
         * @default 'Click para cancelar'
         */
        tapToCancel: string;

        /**
         * Label for the button to remove a file from the selection
         * @default 'Eliminar'
         */
        btnRemoveItem: string;

        /**
         * Label for the button to abort the file upload process
         * @default 'Cancelar'
         */
        btnAbortItemLoad: string;

        /**
         * Label for the button to retry uploading a file after a failed attempt
         * @default 'Reintentar'
         */
        btnRetryItemLoad: string;

        /**
         * Label for the button to start uploading a file
         * @default 'Subir'
         */
        btnProcessItem: string;

        /**
         * Options for error messages when the file upload fails validation. Each property corresponds to a specific validation error case, providing a user-friendly message to indicate the reason for the failure.
         */
        errors?: Partial<{
            /**
             * Label when the file type is not accepted
             * @default 'El tipo de archivo no es válido'
             */
            format: string;

            /**
             * Label when the file size exceeds the minimum limit
             * @default 'El archivo es demasiado pequeño'
             */
            sizeTooSmall: string;

            /**
             * Label when the file size exceeds the maximum limit
             * @default 'El archivo es demasiado grande'
             */
            sizeTooBig: string;

            /**
             * Label when the image resolution is too low
             * @default 'La resolución de la imagen es muy baja'
             */
            resolutionTooLow: string;

            /**
             * Label when the image resolution is too high
             * @default 'La resolución de la imagen es muy alta'
             */
            resolutionTooHigh: string;

            /**
             * Label when the file size is below the minimum expected size
             * @default 'El tamaño mínimo esperado es {minWidth}px x {minHeight}px'
             */
            expectMinSize: string;

            /**
             * Label when the file size exceeds the maximum expected size
             * @default 'El tamaño máximo esperado es {maxWidth}px x {maxHeight}px'
             */
            expectMaxSize: string;

            /**
             * Label when the image resolution is below the minimum expected resolution
             * @default 'La resolución mínima esperada es {minResolution}px'
             */
            expectMinResolution: string;

            /**
             * Label when the image resolution exceeds the maximum expected resolution
             * @default 'La resolución máxima esperada es {maxResolution}px'
             */
            expectMaxResolution: string;

            /**
             * Label when the application cannot access the user's camera, typically due to permission issues. This message prompts the user to allow camera access in order to proceed with file uploads that require camera functionality.
             * @default 'No se pudo acceder a la cámara. Por favor, permite el acceso.'
             */
            cameraAccess: string

            /**
             * Label when the application fails to load the image, which can occur due to various reasons such as network issues, unsupported file formats, or corrupted files. This message informs the user that the image could not be loaded and encourages them to try again.
             * @default 'No se pudo cargar la imagen. Por favor, intenta nuevamente.'
             */
            imageLoad: string
        }>
    }>
}

export interface AlertI {
    /** The type of alert to display, which can be 'error', 'warning', 'info', or 'success'. This determines the visual style and iconography of the alert message. */
    type?: 'error' | 'warning' | 'info' | 'success';

    /** The title of the alert message, providing a brief summary of the alert condition. This should be concise and attention-grabbing to effectively communicate the nature of the alert to the user. */
    title?: string;

    /** The content of the alert description to be displayed to the user. This should provide clear and concise information about the alert condition. */
    description: string | string[];

    /** The position where the alert message should be displayed on the screen. This can be 'top' or 'bottom', allowing for flexible placement of the alert based on the application's layout and design requirements. */
    position: 'top' | 'bottom'

}

export interface IFieldConfig<T> {
    /**
     * The name of the input element, used when submitting an HTML form. See [MDN](https://developer.mozilla.org/en-US/docs/Web/HTML/Element/input#htmlattrdefname).
     */
    name: NestedKeyOf<T> | 'divider' | 'blank' | string;

    /** The content to display as the label. */
    label: string;

    /** The type of input to render. */
    type: FieldConfigType;

    /** The number of columns the input should span. */
    xs?: FieldConfigXs;

    /** Whether user input is required on the input before form submission. */
    required?: boolean;

    /** The description of the input. */
    description?: {
        /** The content of the description. */
        content: string;

        /** The position of the description, either 'top' or 'bottom'. */
        position?: 'top' | 'bottom';
    };

    /** The alert message to display for the input. */
    alert?: AlertI;

    /** Whether the input is disabled. */
    disabled?: boolean;

    /** Whether the input is read-only. */
    readOnly?: boolean;

    /** Whether the input is hidden. */
    hidden?: boolean;

    /** Whether the input can be copied or not */
    copyable?: boolean;

    /** Whether the input can be pasted or not */
    pasteable?: boolean;

    /** Temporary text that occupies the text input when it is empty. */
    placeholder?: string;

    /**
     * Element to add to the left side of the input as an icon.
     */
    startIcon?: React.ReactNode;

    /**
     * Element to add to the right side of the input as an icon.
     */
    endIcon?: React.ReactNode;

    /**
     * The orientation of the separator only for divider component.
     * @default 'horizontal'
     */
    // orientation?: 'horizontal' | 'vertical';

    /** The current value (controlled). */
    value?: FieldValueType;

    /** The default value (uncontrolled). */
    // defaultValue?: FieldValueType;

    /** Handler that is called when the value changes. */
    handleChange?: (value: FieldValueType) => void;


    /**
     * @description Options for select, multi-select and multi-radio
     */
    select?: SelectOptionI;

    /**
     * @description Options for radio group
     */
    radioGroup?: OptionIRadioGroupConfigI;

    /**
     * @description Options for pattern
     */
    pattern?: OptionIPatternConfigI;

    /**
     * @description Options for dates
     */
    date?: OptionIDateConfigI;

    /**
     * @description Options for file
     */
    file?: OptionFileConfigI;


    /**
     * @description Options for textarea
     */
    textarea?: TextareaConfigI;

    /** custom css class for the input element. */
    className?: string;
}

export interface IFormInputPropsI<T extends FieldValues> {
    /**
     * The fields to render in the form.
     * @example
     * ```jsx
     * [
     *    {
     *       label: 'Email',
     *       name: 'email',
     *       type: 'email',
     *       placeholder: 'example@gmail.com',
     *       required: true,
     *       value: form?.email,
     *       handleChange: (value: string) => setForm({ ...form, email: value }),
     *       xs: 12
     *    }
     * ]
     * ```
     * */
    fields: Array<Prettify<IFieldConfig<T>>>;

    control: Control<T>;
}
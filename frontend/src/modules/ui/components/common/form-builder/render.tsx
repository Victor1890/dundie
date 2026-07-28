import { RHFPatternInput } from "./rhf/RHFPatternInput";
import { RHFInput } from "./rhf/RHFInput";
import { RHFCombobox } from "./rhf/RHFCombobox";
import { RHFDatePicker } from "./rhf/RHFDatePicker";
import { RHFFile } from "./rhf/RHFFile";
import type { IFormInputPropsI } from "./types";
import type { Control, FieldValues } from "react-hook-form";
import { Divider } from "@/modules/ui/components/divider";
import { RHFTextarea } from "./rhf/RHFTextarea";

interface FieldRendererProps<T extends FieldValues> {
  field: IFormInputPropsI<T>["fields"][0];
  control: Control<T>;
}

export function FieldRenderer<T extends FieldValues = any>({
  field,
  control,
}: FieldRendererProps<T>) {
  const name = String(field.name);
  const type = field.type;
  const stringValue = typeof field.value === "string" ? field.value : "";
  const dateValue =
    field.value instanceof Date || typeof field.value === "string"
      ? field.value
      : undefined;
  const ratingValue = typeof field.value === "number" ? field.value : 0;

  switch (type) {
    case "divider":
      return (
        <Divider
          className="w-full"
          aria-label={typeof field.label === "string" ? field.label : "divider"}
        />
      );
    case "pattern":
      return (
        <RHFPatternInput
          name={name}
          className="border-[#8395AD] rounded-[6px] min-h-11 border shadow-none text-primary-text bg-[#F5F9FE] px-3 py-2.5"
          control={control as Control<FieldValues>}
          readOnly={field.readOnly}
          label={field.label}
          disabled={field.disabled}
          placeholder={field.placeholder}
          required={field.required}
          description={field.description?.content}
          descriptionPosition={field.description?.position}
          pattern={field.pattern?.format}
          inputMode={field.pattern?.inputMode || "text"}
          value={stringValue}
          onChange={field.handleChange}
          onCopy={(e) => {
            if (field.copyable === false) e.preventDefault();
          }}
          onPaste={(e) => {
            if (field.pasteable === false) e.preventDefault();
          }}
          alert={field.alert}
        />
      );
    case "text":
      return (
        <RHFInput
          name={name}
          className="border-[#8395AD] border shadow-none min-h-11 text-primary-text bg-[#F5F9FE] px-3 py-2.5"
          control={control as Control<FieldValues>}
          label={field.label}
          disabled={field.disabled}
          readOnly={field.readOnly}
          placeholder={field.placeholder}
          type={type}
          value={stringValue}
          onChange={(event) => {
            const value = event.target.value;
            field.handleChange?.(value);
          }}
          onCopy={(e) => {
            if (field.copyable === false) e.preventDefault();
          }}
          onPaste={(e) => {
            if (field.pasteable === false) e.preventDefault();
          }}
          required={field.required}
          description={field.description?.content}
          descriptionPosition={field.description?.position}
          alert={field.alert}
        />
      );
    case "textarea":
      return (
        <RHFTextarea
          name={name}
          className={
            "border-[#8395AD] border shadow-none min-h-11 text-primary-text bg-[#F5F9FE] px-3 py-2.5"
          }
          control={control as Control<FieldValues>}
          maxLength={field.textarea?.maxLength}
          minLength={field.textarea?.minLength}
          label={field.label}
          disabled={field.disabled}
          readOnly={field.readOnly}
          placeholder={field.placeholder}
          value={stringValue}
          onChange={(event) => {
            const value = event.target.value;
            field.handleChange?.(value);
          }}
          onCopy={(e) => {
            if (field.copyable === false) e.preventDefault();
          }}
          onPaste={(e) => {
            if (field.pasteable === false) e.preventDefault();
          }}
          required={field.required}
          description={field.description?.content}
          descriptionPosition={field.description?.position}
          alert={field.alert}
        />
      );
    case "number":
      return (
        <RHFNumeric
          name={name}
          className="border-[#8395AD] border shadow-none min-h-11 text-primary-text bg-[#F5F9FE] px-3 py-2.5"
          control={control as Control<FieldValues>}
          label={field.label}
          disabled={field.disabled}
          placeholder={field.placeholder}
          required={field.required}
          description={field.description?.content}
          descriptionPosition={field.description?.position}
          alert={field.alert}
        />
      );
    case "combobox":
      return (
        <RHFCombobox
          name={name}
          className="border-[#8395AD] border shadow-none min-h-11 text-primary-text bg-[#F5F9FE] px-3 py-2.5"
          control={control as Control<FieldValues>}
          label={field.label}
          disabled={field.disabled}
          placeholder={field.placeholder}
          description={field.description?.content}
          descriptionPosition={field.description?.position}
          options={field.select?.options || []}
          dependentOn={field.select?.dependentOn}
          value={stringValue}
          noOptionsMessage={"No hay opciones disponibles"}
          isReadOnly={field.readOnly}
          isDisabled={field.disabled}
          isLoading={field.select?.isLoading}
          onChange={(v) => field.handleChange?.(v)}
          alert={field.alert}
        />
      );
    case "country-combobox":
      return (
        <RHFCountryCombobox
          name={name}
          className="border-[#8395AD] border shadow-none min-h-11 text-primary-text bg-[#F5F9FE] px-3 py-2.5"
          control={control as Control<FieldValues>}
          label={field.label}
          disabled={field.disabled}
          placeholder={field.placeholder}
          description={field.description?.content}
          descriptionPosition={field.description?.position}
          options={
            typeof field.select?.options === "function"
              ? []
              : field.select?.options || []
          }
          dependentOn={field.select?.dependentOn}
          noOptionsMessage={"No hay opciones disponibles"}
          isReadOnly={field.readOnly}
          isDisabled={field.disabled}
          isLoading={field.select?.isLoading}
          onChange={(v) => field.handleChange?.(v)}
          alert={field.alert}
        />
      );
    case "otp":
      return (
        <RHFOTP
          name={name}
          className="border-[#8395AD] rounded-[6px] min-h-11 border shadow-none text-primary-text bg-[#F5F9FE] px-3 py-2.5"
          control={control as Control<FieldValues>}
          label={field.label}
          disabled={field.disabled}
          required={field.required}
          description={field.description?.content}
          descriptionPosition={field.description?.position}
          pattern={field.otp?.length ? "0".repeat(field.otp.length) : undefined}
          buttonAction={field.buttonAction}
          alert={field.alert}
        />
      );
    case "date":
      return (
        <RHFDatePicker
          name={name}
          className="border-[#8395AD] rounded-[6px] min-h-11 border shadow-none text-primary-text bg-[#F5F9FE] px-3 py-2.5"
          control={control as Control<FieldValues>}
          value={dateValue}
          onSelect={(date) => field.handleChange?.(date)}
          label={field.label}
          disabled={field.disabled}
          placeholder={field.placeholder}
          required={field.required}
          description={field.description?.content}
          descriptionPosition={field.description?.position}
          minDate={field.date?.minDate}
          maxDate={field.date?.maxDate}
          isReadOnly={field.readOnly}
          isDateUnavailable={field.date?.isDateUnavailable}
          endIcon={field.endIcon}
          alert={field.alert}
        />
      );
    case "file":
      return (
        <RHFFile
          name={name}
          value={stringValue}
          control={control as Control<FieldValues>}
          maxFileSize={field.file?.maxFileSize}
          size={field.file?.size}
          alert={field.alert}
          // maxFiles={field.file?.maxFiles}
          // allowMultiple={(field.file?.maxFiles ?? 0) > 1}
          handleChange={field.handleChange}
          handleOnClear={field.file?.handleOnClear}
          beforeLoad={field.file?.beforeLoad}
          crop={field.file?.crop}
          label={field.label}
          disabled={field.disabled}
          description={field.description?.content}
          descriptionPosition={field.description?.position}
          errorMessages={field.file?.description?.errors}
          // labelFileLoading={field.file?.description?.loading}
          // labelTapToCancel={field.file?.description?.tapToCancel}
          // labelButtonAbortItemLoad={field.file?.description?.btnAbortItemLoad}
          // labelButtonRemoveItem={field.file?.description?.btnRemoveItem}
          // labelButtonRetryItemLoad={field.file?.description?.btnRetryItemLoad}
          // labelButtonProcessItem={field.file?.description?.btnProcessItem}
          acceptedFileTypes={field.file?.acceptedFileTypes ?? ["image/*"]}
          // imageValidateSizeLabelExpectedMaxResolution={field.file?.description?.errors?.expectMaxResolution}
          // imageValidateSizeLabelExpectedMinResolution={field.file?.description?.errors?.expectMinResolution}
          // imageValidateSizeLabelExpectedMaxSize={field.file?.description?.errors?.expectMaxSize}
          // imageValidateSizeLabelExpectedMinSize={field.file?.description?.errors?.expectMinSize}
          // imageValidateSizeLabelFormatError={field.file?.description?.errors?.format}
          // imageValidateSizeLabelImageSizeTooSmall={field.file?.description?.errors?.sizeTooSmall}
          // imageValidateSizeLabelImageSizeTooBig={field.file?.description?.errors?.sizeTooBig}
          // imageValidateSizeLabelImageResolutionTooLow={field.file?.description?.errors?.resolutionTooLow}
          // imageValidateSizeLabelImageResolutionTooHigh={field.file?.description?.errors?.resolutionTooHigh}
        />
      );
    case "rating":
      return (
        <RHFStartRating
          name={name}
          control={control as Control<FieldValues>}
          label={field.label}
          description={field.description?.content}
          descriptionPosition={field.description?.position}
          alert={field.alert}
          disabled={field.disabled}
          hidden={field.hidden}
          value={ratingValue}
          maxRating={field.rating?.maxRating}
          editable={
            !field.readOnly || !field.disabled || field.rating?.editable
          }
          onRatingChange={field.handleChange}
        />
      );
    case "radio-group":
      return (
        <RHFRadioGroup
          name={name}
          control={control as Control<FieldValues>}
          label={field.label}
          description={field.description?.content}
          descriptionPosition={field.description?.position}
          alert={field.alert}
          disabled={field.disabled}
          value={stringValue}
          options={field.radioGroup?.options || []}
          onChange={field.handleChange}
        />
      );
    default:
      return null;
  }
}

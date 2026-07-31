import * as React from "react";
import { CalendarIcon } from "lucide-react";
import {
  endOfDay,
  endOfMonth,
  endOfWeek,
  endOfYear,
  format,
  startOfDay,
  startOfMonth,
  startOfWeek,
  startOfYear,
  subDays,
} from "date-fns";
import { formatInTimeZone, toDate } from "date-fns-tz";
import { cva } from "class-variance-authority";
import { es } from "date-fns/locale";
import type { VariantProps } from "class-variance-authority";
import type { DateRange, DayPickerBase } from "react-day-picker";
import { cn } from "@/modules/ui/utils";
import { Button } from "@/modules/ui/components/button";
import { Calendar } from "@/modules/ui/components/calendar";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/modules/ui/components/popover";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/modules/ui/components/select";

const MONTHS = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
];

const multiSelectVariants = cva(
  "flex items-center justify-center whitespace-nowrap rounded-md text-sm font-medium text-foreground ring-offset-background transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50",
  {
    variants: {
      variant: {
        default: "bg-primary text-primary-foreground hover:bg-primary/90",
        destructive:
          "bg-destructive text-destructive-foreground hover:bg-destructive/90",
        outline:
          "border border-input bg-background hover:bg-accent hover:text-accent-foreground",
        secondary:
          "bg-secondary text-secondary-foreground hover:bg-secondary/80",
        ghost: "hover:bg-accent hover:text-accent-foreground text-background",
        link: "text-primary underline-offset-4 hover:underline text-background",
      },
    },
    defaultVariants: {
      variant: "outline",
    },
  },
);

export interface CalendarDatePickerProps
  extends DayPickerBase, VariantProps<typeof multiSelectVariants> {
  id?: string;
  className?: string;
  date: DateRange;
  closeOnSelect?: boolean;
  numberOfMonths?: 1 | 2;
  yearsRange?: number;
  onDateSelect: (range: { from: Date; to: Date }) => void;
  placeholder?: string;
  isDisabled?: boolean;
  isReadOnly?: boolean;
  endIcon?: React.ReactNode;
  name: string;
}

export const CalendarDatePicker = React.forwardRef<
  HTMLButtonElement,
  CalendarDatePickerProps
>(
  (
    {
      id = "calendar-date-picker",
      className,
      date,
      closeOnSelect = false,
      numberOfMonths = 2,
      yearsRange = 100,
      onDateSelect,
      variant,
      placeholder,
      isDisabled,
      isReadOnly = false,
      endIcon,
      ...props
    },
    ref,
  ) => {
    const today = React.useMemo(() => new Date(), []);
    const btnId = React.useMemo(() => `calendar-date-picker-btn-${id}`, [id]);

    const [isPopoverOpen, setIsPopoverOpen] = React.useState(false);
    const [selectedRange, setSelectedRange] = React.useState<string | null>(
      numberOfMonths === 2 ? "Este año" : "Hoy",
    );
    const [monthFrom, setMonthFrom] = React.useState<Date | undefined>(
      props.fromDate || props.toDate || date?.from || today,
    );
    const [yearFrom, setYearFrom] = React.useState<number | undefined>(
      props.fromDate?.getFullYear() ||
        props.toDate?.getFullYear() ||
        date?.from?.getFullYear() ||
        today.getFullYear(),
    );
    const [monthTo, setMonthTo] = React.useState<Date | undefined>(
      numberOfMonths === 2 ? date?.to : date?.to,
    );

    const [yearTo, setYearTo] = React.useState<number | undefined>(
      numberOfMonths === 2
        ? date?.to?.getFullYear()
        : date?.from?.getFullYear(),
    );
    const [highlightedPart, setHighlightedPart] = React.useState<string | null>(
      null,
    );

    const timeZone = React.useMemo(
      () => Intl.DateTimeFormat().resolvedOptions().timeZone,
      [],
    );

    const handleClose = React.useCallback(() => setIsPopoverOpen(false), []);

    const handleTogglePopover = () => setIsPopoverOpen((prev) => !prev);

    const selectDateRange = (from: Date, to: Date, range: string) => {
      const startDate = startOfDay(toDate(from, { timeZone }));
      const endDate =
        numberOfMonths === 2 ? endOfDay(toDate(to, { timeZone })) : startDate;
      onDateSelect({ from: startDate, to: endDate });
      setSelectedRange(range);
      setMonthFrom(from);
      setYearFrom(from.getFullYear());
      setMonthTo(to);
      setYearTo(to.getFullYear());
      if (closeOnSelect) {
        setIsPopoverOpen(false);
      }
    };

    const handleDateSelect = (range: DateRange | undefined) => {
      if (range) {
        let from = startOfDay(toDate(range.from as Date, { timeZone }));
        let to = range.to ? endOfDay(toDate(range.to, { timeZone })) : from;
        if (numberOfMonths === 1) {
          if (range.from !== date.from) {
            to = from;
          } else {
            from = startOfDay(toDate(range.to as Date, { timeZone }));
          }
        }
        onDateSelect({ from, to });
        setMonthFrom(from);
        setYearFrom(from.getFullYear());
        setMonthTo(to);
        setYearTo(to.getFullYear());
        setIsPopoverOpen(false);
      }
      setSelectedRange(null);
    };

    const handleMonthChange = (newMonthIndex: number, part: string) => {
      setSelectedRange(null);
      if (part === "from") {
        if (yearFrom !== undefined) {
          if (newMonthIndex < 0 || newMonthIndex > yearsRange + 1) return;
          const newMonth = new Date(yearFrom, newMonthIndex, 1);
          const from =
            numberOfMonths === 2
              ? startOfMonth(toDate(newMonth, { timeZone }))
              : date?.from
                ? new Date(
                    date.from.getFullYear(),
                    newMonth.getMonth(),
                    date.from.getDate(),
                  )
                : newMonth;
          const to =
            numberOfMonths === 2
              ? date.to
                ? endOfDay(toDate(date.to, { timeZone }))
                : endOfMonth(toDate(newMonth, { timeZone }))
              : from;
          if (from <= to) {
            // onDateSelect({ from, to });
            setMonthFrom(newMonth);
            setMonthTo(date.to);
          }
        }
      } else {
        if (yearTo !== undefined) {
          if (newMonthIndex < 0 || newMonthIndex > yearsRange + 1) return;
          const newMonth = new Date(yearTo, newMonthIndex, 1);
          const from = date.from
            ? startOfDay(toDate(date.from, { timeZone }))
            : startOfMonth(toDate(newMonth, { timeZone }));
          const to =
            numberOfMonths === 2
              ? endOfMonth(toDate(newMonth, { timeZone }))
              : from;
          if (from <= to) {
            // onDateSelect({ from, to });
            setMonthTo(newMonth);
            setMonthFrom(date.from);
          }
        }
      }
    };

    const handleYearChange = (newYear: number, part: string) => {
      setSelectedRange(null);
      if (part === "from") {
        if (years.includes(newYear)) {
          const newMonth = monthFrom
            ? new Date(newYear, monthFrom ? monthFrom.getMonth() : 0, 1)
            : new Date(newYear, 0, 1);
          const from =
            numberOfMonths === 2
              ? startOfMonth(toDate(newMonth, { timeZone }))
              : date.from
                ? new Date(newYear, newMonth.getMonth(), date.from.getDate())
                : newMonth;
          const to =
            numberOfMonths === 2
              ? date.to
                ? endOfDay(toDate(date.to, { timeZone }))
                : endOfMonth(toDate(newMonth, { timeZone }))
              : from;
          if (from <= to) {
            // onDateSelect({ from, to });
            setYearFrom(newYear);
            setMonthFrom(newMonth);
            setYearTo(date.to?.getFullYear());
            setMonthTo(date.to);
          }
        }
      } else {
        if (years.includes(newYear)) {
          const newMonth = monthTo
            ? new Date(newYear, monthTo.getMonth(), 1)
            : new Date(newYear, 0, 1);
          const from = date.from
            ? startOfDay(toDate(date.from, { timeZone }))
            : startOfMonth(toDate(newMonth, { timeZone }));
          const to =
            numberOfMonths === 2
              ? endOfMonth(toDate(newMonth, { timeZone }))
              : from;
          if (from <= to) {
            // onDateSelect({ from, to });
            setYearTo(newYear);
            setMonthTo(newMonth);
            setYearFrom(date.from?.getFullYear());
            setMonthFrom(date.from);
          }
        }
      }
    };

    const years = React.useMemo(() => {
      let years = Array.from(
        { length: yearsRange + 1 },
        (_, i) => today.getFullYear() - yearsRange + i,
      );

      const minDate = props.fromDate;
      const maxDate = props.toDate;

      if (maxDate && minDate) {
        years = years.filter(
          (year) =>
            year >= minDate.getFullYear() && year <= maxDate.getFullYear(),
        );
      } else if (maxDate) {
        years = years.filter((year) => year <= maxDate.getFullYear());
      } else if (minDate) {
        years = years.filter((year) => year >= minDate.getFullYear());
      }

      return years;
    }, [yearsRange, props.toDate, props.fromDate, today]);

    const dateRanges = React.useMemo(
      () => [
        { label: "Today", start: today, end: today },
        {
          label: "Yesterday",
          start: subDays(today, 1),
          end: subDays(today, 1),
        },
        {
          label: "This Week",
          start: startOfWeek(today, { weekStartsOn: 1 }),
          end: endOfWeek(today, { weekStartsOn: 1 }),
        },
        {
          label: "Last Week",
          start: subDays(startOfWeek(today, { weekStartsOn: 1 }), 7),
          end: subDays(endOfWeek(today, { weekStartsOn: 1 }), 7),
        },
        { label: "Last 7 Days", start: subDays(today, 6), end: today },
        {
          label: "This Month",
          start: startOfMonth(today),
          end: endOfMonth(today),
        },
        {
          label: "Last Month",
          start: startOfMonth(subDays(today, today.getDate())),
          end: endOfMonth(subDays(today, today.getDate())),
        },
        {
          label: "This Year",
          start: startOfYear(today),
          end: endOfYear(today),
        },
        {
          label: "Last Year",
          start: startOfYear(subDays(today, 365)),
          end: endOfYear(subDays(today, 365)),
        },
      ],
      [today],
    );

    const handleMouseOver = (part: string) => {
      setHighlightedPart(part);
    };

    const handleMouseLeave = React.useCallback(() => {
      setHighlightedPart(null);
    }, []);

    const handleWheel = (event: React.WheelEvent, _part: string) => {
      event.preventDefault();
      setSelectedRange(null);
      if (highlightedPart === "firstDay") {
        const newDate = new Date(date.from as Date);
        const increment = event.deltaY > 0 ? -1 : 1;
        newDate.setDate(newDate.getDate() + increment);
        if (newDate <= (date.to as Date)) {
          if (numberOfMonths === 2) {
            onDateSelect({ from: newDate, to: new Date(date.to as Date) });
          } else {
            onDateSelect({ from: newDate, to: newDate });
          }
          setMonthFrom(newDate);
        } else if (newDate > (date.to as Date) && numberOfMonths === 1) {
          onDateSelect({ from: newDate, to: newDate });
          setMonthFrom(newDate);
        }
      } else if (highlightedPart === "firstMonth") {
        const currentMonth = monthFrom ? monthFrom.getMonth() : 0;
        const newMonthIndex = currentMonth + (event.deltaY > 0 ? -1 : 1);
        handleMonthChange(newMonthIndex, "from");
      } else if (highlightedPart === "firstYear" && yearFrom !== undefined) {
        const newYear = yearFrom + (event.deltaY > 0 ? -1 : 1);
        handleYearChange(newYear, "from");
      } else if (highlightedPart === "secondDay") {
        const newDate = new Date(date.to as Date);
        const increment = event.deltaY > 0 ? -1 : 1;
        newDate.setDate(newDate.getDate() + increment);
        if (newDate >= (date.from as Date)) {
          onDateSelect({ from: new Date(date.from as Date), to: newDate });
          setMonthTo(newDate);
        }
      } else if (highlightedPart === "secondMonth") {
        const currentMonth = monthTo ? monthTo.getMonth() : 0;
        const newMonthIndex = currentMonth + (event.deltaY > 0 ? -1 : 1);
        handleMonthChange(newMonthIndex, "to");
      } else if (highlightedPart === "secondYear" && yearTo !== undefined) {
        const newYear = yearTo + (event.deltaY > 0 ? -1 : 1);
        handleYearChange(newYear, "to");
      }
    };

    React.useEffect(() => {
      const firstDayElement = document.getElementById(`firstDay-${id}`);
      const firstMonthElement = document.getElementById(`firstMonth-${id}`);
      const firstYearElement = document.getElementById(`firstYear-${id}`);
      const secondDayElement = document.getElementById(`secondDay-${id}`);
      const secondMonthElement = document.getElementById(`secondMonth-${id}`);
      const secondYearElement = document.getElementById(`secondYear-${id}`);

      const elements = [
        firstDayElement,
        firstMonthElement,
        firstYearElement,
        secondDayElement,
        secondMonthElement,
        secondYearElement,
      ];

      const addPassiveEventListener = (element: HTMLElement | null) => {
        if (element) {
          element.addEventListener(
            "wheel",
            handleWheel as unknown as EventListener,
            {
              passive: false,
            },
          );
        }
      };

      elements.forEach(addPassiveEventListener);

      return () => {
        elements.forEach((element) => {
          if (element) {
            element.removeEventListener(
              "wheel",
              handleWheel as unknown as EventListener,
            );
          }
        });
      };
    }, [highlightedPart, date]);

    const formatWithTz = (date: Date, fmt: string) =>
      formatInTimeZone(date, timeZone, fmt);

    return (
      <>
        <style>
          {`
            .date-part {
              touch-action: none;
            }
          `}
        </style>
        <Popover open={isPopoverOpen} onOpenChange={setIsPopoverOpen}>
          <PopoverTrigger asChild>
            <Button
              data-sys-name={props.name}
              id={btnId}
              ref={ref}
              className={cn(
                "cursor-pointer",
                multiSelectVariants({ variant, className }),
                isReadOnly && "cursor-not-allowed",
              )}
              onClick={handleTogglePopover}
              suppressHydrationWarning
              disabled={isDisabled}
              aria-readonly={isReadOnly}
            >
              <div className="flex items-center justify-start w-full">
                <CalendarIcon className={cn("mr-2 size-4")} />
                <span className={cn(isReadOnly && "text-[#020817]")}>
                  {date?.from ? (
                    date.to ? (
                      <>
                        <span
                          id={`firstDay-${id}`}
                          className={cn(
                            "date-part",
                            highlightedPart === "firstDay" &&
                              "underline font-bold",
                          )}
                          onMouseOver={() => handleMouseOver("firstDay")}
                          onMouseLeave={handleMouseLeave}
                        >
                          {format(date.from, "PPP", {
                            locale: es,
                          })}
                        </span>{" "}
                        <span
                          id={`firstMonth-${id}`}
                          className={cn(
                            "date-part",
                            highlightedPart === "firstMonth" &&
                              "underline font-bold",
                          )}
                          onMouseOver={() => handleMouseOver("firstMonth")}
                          onMouseLeave={handleMouseLeave}
                        >
                          {format(date.from, "LLL", {
                            locale: es,
                          })}
                        </span>
                        ,{" "}
                        <span
                          id={`firstYear-${id}`}
                          className={cn(
                            "date-part",
                            highlightedPart === "firstYear" &&
                              "underline font-bold",
                          )}
                          onMouseOver={() => handleMouseOver("firstYear")}
                          onMouseLeave={handleMouseLeave}
                        >
                          {format(date.from, "y", {
                            locale: es,
                          })}
                        </span>
                        {numberOfMonths === 2 && (
                          <>
                            {" - "}
                            <span
                              id={`secondDay-${id}`}
                              className={cn(
                                "date-part",
                                highlightedPart === "secondDay" &&
                                  "underline font-bold",
                              )}
                              onMouseOver={() => handleMouseOver("secondDay")}
                              onMouseLeave={handleMouseLeave}
                            >
                              {formatWithTz(date.to, "dd")}
                            </span>{" "}
                            <span
                              id={`secondMonth-${id}`}
                              className={cn(
                                "date-part",
                                highlightedPart === "secondMonth" &&
                                  "underline font-bold",
                              )}
                              onMouseOver={() => handleMouseOver("secondMonth")}
                              onMouseLeave={handleMouseLeave}
                            >
                              {formatWithTz(date.to, "LLL")}
                            </span>
                            ,{" "}
                            <span
                              id={`secondYear-${id}`}
                              className={cn(
                                "date-part",
                                highlightedPart === "secondYear" &&
                                  "underline font-bold",
                              )}
                              onMouseOver={() => handleMouseOver("secondYear")}
                              onMouseLeave={handleMouseLeave}
                            >
                              {formatWithTz(date.to, "y")}
                            </span>
                          </>
                        )}
                      </>
                    ) : (
                      <React.Fragment>
                        {format(date.from, "PPP", {
                          locale: es,
                        })}
                      </React.Fragment>
                    )
                  ) : (
                    <span className="text-muted-foreground">{placeholder}</span>
                  )}
                </span>
              </div>
              {endIcon && <span className="ml-2">{endIcon}</span>}
            </Button>
          </PopoverTrigger>
          {isPopoverOpen && (
            <PopoverContent
              className="w-auto p-4"
              align="start"
              onInteractOutside={handleClose}
              onEscapeKeyDown={handleClose}
              style={{
                maxHeight: "var(--radix-popover-content-available-height)",
                overflowY: "auto",
              }}
            >
              <div className="flex">
                {numberOfMonths === 2 && (
                  <div className="hidden md:flex flex-col gap-1 pr-4 text-left border-r border-foreground/10">
                    {dateRanges.map(({ label, start, end }) => (
                      <Button
                        key={label}
                        variant="ghost"
                        size="sm"
                        className={cn(
                          "justify-start hover:bg-primary/90 hover:text-background",
                          selectedRange === label &&
                            "bg-primary text-background hover:bg-primary/90 hover:text-background",
                        )}
                        onClick={() => {
                          selectDateRange(start, end, label);
                          setMonthFrom(start);
                          setYearFrom(start.getFullYear());
                          setMonthTo(end);
                          setYearTo(end.getFullYear());
                        }}
                      >
                        {label}
                      </Button>
                    ))}
                  </div>
                )}
                <div className="flex flex-col">
                  <div className="flex items-center gap-4 justify-center">
                    <div className="flex gap-2 ml-3">
                      <Select
                        onValueChange={(value) => {
                          handleMonthChange(MONTHS.indexOf(value), "from");
                          setSelectedRange(null);
                        }}
                        value={
                          monthFrom ? MONTHS[monthFrom.getMonth()] : undefined
                        }
                      >
                        <SelectTrigger className="sm:flex w-30.5 focus:ring-0 focus:ring-offset-0 font-medium hover:bg-accent hover:text-accent-foreground">
                          <SelectValue placeholder="Meses" />
                        </SelectTrigger>
                        <SelectContent>
                          {MONTHS.map((month) => (
                            <SelectItem key={month} value={month}>
                              {month}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                      <Select
                        onValueChange={(value) => {
                          handleYearChange(Number(value), "from");
                          setSelectedRange(null);
                        }}
                        value={yearFrom ? yearFrom.toString() : undefined}
                      >
                        <SelectTrigger className="sm:flex w-30.5 focus:ring-0 focus:ring-offset-0 font-medium hover:bg-accent hover:text-accent-foreground">
                          <SelectValue placeholder="Años" />
                        </SelectTrigger>
                        <SelectContent>
                          {years.map((year) => (
                            <SelectItem key={year} value={year.toString()}>
                              {year}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                    {numberOfMonths === 2 && (
                      <div className="flex gap-2">
                        <Select
                          onValueChange={(value) => {
                            handleMonthChange(MONTHS.indexOf(value), "to");
                            setSelectedRange(null);
                          }}
                          value={
                            monthTo ? MONTHS[monthTo.getMonth()] : undefined
                          }
                        >
                          <SelectTrigger className="hidden sm:flex w-30.5 focus:ring-0 focus:ring-offset-0 font-medium hover:bg-accent hover:text-accent-foreground">
                            <SelectValue placeholder="Month" />
                          </SelectTrigger>
                          <SelectContent>
                            {MONTHS.map((month, idx) => (
                              <SelectItem key={idx} value={month}>
                                {month}
                              </SelectItem>
                            ))}
                          </SelectContent>
                        </Select>
                        <Select
                          onValueChange={(value) => {
                            handleYearChange(Number(value), "to");
                            setSelectedRange(null);
                          }}
                          value={yearTo ? yearTo.toString() : undefined}
                        >
                          <SelectTrigger className="hidden sm:flex w-30.5 focus:ring-0 focus:ring-offset-0 font-medium hover:bg-accent hover:text-accent-foreground">
                            <SelectValue placeholder="Year" />
                          </SelectTrigger>
                          <SelectContent>
                            {years.map((year, idx) => (
                              <SelectItem key={idx} value={year.toString()}>
                                {year}
                              </SelectItem>
                            ))}
                          </SelectContent>
                        </Select>
                      </div>
                    )}
                  </div>
                  <div className="flex">
                    <Calendar
                      {...props}
                      noShowCaption={true}
                      mode="range"
                      defaultMonth={monthFrom}
                      month={monthFrom}
                      onMonthChange={setMonthFrom}
                      selected={date}
                      onSelect={handleDateSelect}
                      numberOfMonths={numberOfMonths}
                      showOutsideDays={false}
                      className={className}
                    />
                  </div>
                </div>
              </div>
            </PopoverContent>
          )}
        </Popover>
      </>
    );
  },
);

CalendarDatePicker.displayName = "CalendarDatePicker";

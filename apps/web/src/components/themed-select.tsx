"use client";

import { AnimatePresence, motion } from "framer-motion";
import { createPortal } from "react-dom";
import {
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
} from "react";
import { Icon } from "./icon";

export type ThemedSelectOption = {
  value: string;
  label: string;
  description?: string;
};

export function ThemedSelect({
  options,
  name,
  value,
  defaultValue,
  onValueChange,
  placeholder = "Select an option",
  ariaLabel,
  className = "",
  buttonClassName = "",
  disabled = false,
}: {
  options: ThemedSelectOption[];
  name?: string;
  value?: string;
  defaultValue?: string;
  onValueChange?: (value: string) => void;
  placeholder?: string;
  ariaLabel: string;
  className?: string;
  buttonClassName?: string;
  disabled?: boolean;
}) {
  const listboxId = useId();
  const buttonRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false);
  const [internalValue, setInternalValue] = useState(defaultValue ?? "");
  const [activeIndex, setActiveIndex] = useState(0);
  const [menuPosition, setMenuPosition] = useState({
    left: 0,
    top: 0,
    width: 240,
    maxHeight: 320,
  });
  const currentValue =
    value !== undefined
      ? value
      : internalValue || defaultValue || options[0]?.value || "";
  const selected = useMemo(
    () => options.find((option) => option.value === currentValue),
    [currentValue, options],
  );

  useEffect(() => {
    function updatePosition() {
      const rect = buttonRef.current?.getBoundingClientRect();
      if (!rect) return;
      const desiredHeight = Math.min(320, options.length * 58 + 12);
      const spaceBelow = window.innerHeight - rect.bottom - 12;
      const opensUp = spaceBelow < Math.min(desiredHeight, 220) && rect.top > spaceBelow;
      const available = opensUp ? rect.top - 12 : spaceBelow;
      setMenuPosition({
        left: Math.min(rect.left, window.innerWidth - Math.max(rect.width, 220) - 10),
        top: opensUp
          ? Math.max(8, rect.top - Math.min(desiredHeight, available) - 7)
          : rect.bottom + 7,
        width: Math.max(rect.width, 220),
        maxHeight: Math.max(120, Math.min(desiredHeight, available)),
      });
    }
    function closeOnOutside(event: PointerEvent) {
      const target = event.target as Node;
      if (!buttonRef.current?.contains(target) && !menuRef.current?.contains(target)) {
        setOpen(false);
      }
    }
    function closeOnEscape(event: globalThis.KeyboardEvent) {
      if (event.key === "Escape") setOpen(false);
    }
    if (open) updatePosition();
    window.addEventListener("resize", updatePosition);
    window.addEventListener("scroll", updatePosition, true);
    document.addEventListener("pointerdown", closeOnOutside);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      window.removeEventListener("resize", updatePosition);
      window.removeEventListener("scroll", updatePosition, true);
      document.removeEventListener("pointerdown", closeOnOutside);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, [open, options.length]);

  function choose(nextValue: string) {
    if (value === undefined) setInternalValue(nextValue);
    onValueChange?.(nextValue);
    setOpen(false);
    buttonRef.current?.focus();
  }

  function handleKeyDown(event: KeyboardEvent<HTMLButtonElement>) {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      if (!open) {
        setOpen(true);
        const selectedIndex = options.findIndex((option) => option.value === currentValue);
        setActiveIndex(Math.max(selectedIndex, 0));
        return;
      }
      const direction = event.key === "ArrowDown" ? 1 : -1;
      setActiveIndex((index) => (index + direction + options.length) % options.length);
    }
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      if (open && options[activeIndex]) choose(options[activeIndex].value);
      else setOpen(true);
    }
  }

  const menu =
    typeof document !== "undefined"
      ? createPortal(
          <AnimatePresence>
            {open && (
              <motion.div
                ref={menuRef}
                id={listboxId}
                role="listbox"
                aria-label={ariaLabel}
                className="fixed z-[120] overflow-y-auto rounded-2xl border border-orange-200/20 bg-[#211916] p-1.5 shadow-[0_26px_80px_rgba(0,0,0,.62)] backdrop-blur-2xl"
                style={menuPosition}
                initial={{ opacity: 0, y: -7, scale: 0.97 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: -5, scale: 0.98 }}
                transition={{ duration: 0.17, ease: [0.16, 1, 0.3, 1] }}
              >
                {options.map((option, index) => {
                  const isSelected = option.value === currentValue;
                  const isActive = index === activeIndex;
                  return (
                    <button
                      type="button"
                      role="option"
                      aria-selected={isSelected}
                      className={`flex w-full items-center gap-3 rounded-xl px-3 py-3 text-left transition-colors ${
                        isSelected
                          ? "bg-[var(--brand)] text-white"
                          : isActive
                            ? "bg-white/[.08] text-white"
                            : "text-[var(--ink-soft)] hover:bg-white/[.06] hover:text-white"
                      }`}
                      key={option.value}
                      onMouseEnter={() => setActiveIndex(index)}
                      onClick={() => choose(option.value)}
                    >
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-xs font-black">{option.label}</span>
                        {option.description && (
                          <span
                            className={`mt-1 block truncate text-[9px] ${
                              isSelected ? "text-white/65" : "text-[var(--ink-muted)]"
                            }`}
                          >
                            {option.description}
                          </span>
                        )}
                      </span>
                      {isSelected && <Icon name="check" size={14} />}
                    </button>
                  );
                })}
                {!options.length && (
                  <p className="muted px-3 py-5 text-center text-xs">No options available</p>
                )}
              </motion.div>
            )}
          </AnimatePresence>,
          document.body,
        )
      : null;

  return (
    <div className={`relative min-w-0 ${className}`}>
      {name && <input type="hidden" name={name} value={currentValue} />}
      <button
        ref={buttonRef}
        type="button"
        className={`field flex items-center justify-between gap-3 text-left font-bold ${buttonClassName}`}
        onClick={() => {
          if (disabled) return;
          const selectedIndex = options.findIndex((option) => option.value === currentValue);
          setActiveIndex(Math.max(selectedIndex, 0));
          setOpen((state) => !state);
        }}
        onKeyDown={handleKeyDown}
        aria-label={ariaLabel}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={open ? listboxId : undefined}
        disabled={disabled}
      >
        <span className={`min-w-0 flex-1 truncate ${selected ? "" : "text-[var(--ink-muted)]"}`}>
          {selected?.label ?? placeholder}
        </span>
        <Icon
          name="chevron"
          size={13}
          className={`shrink-0 text-[var(--brand-bright)] transition-transform duration-200 ${
            open ? "-rotate-90" : "rotate-90"
          }`}
        />
      </button>
      {menu}
    </div>
  );
}

import { useEffect, useRef, useState } from 'react';
import { Check, ChevronDown } from 'lucide-react';

export default function SelectField({
  id,
  label,
  ariaLabel,
  value,
  onChange,
  options,
  disabled = false,
  buttonClassName = '',
  valueClassName = '',
  chevronClassName = 'text-slate-200',
  optionClassName = '',
  menuClassName = '',
}) {
  const [isOpen, setIsOpen] = useState(false);
  const containerRef = useRef(null);
  const menuOpen = isOpen && !disabled;

  const selectedOption =
    options.find((option) => String(option.value) === String(value)) ||
    options[0] || { value: '', label: '' };

  useEffect(() => {
    if (!menuOpen) {
      return undefined;
    }

    function handleClickOutside(event) {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target)
      ) {
        setIsOpen(false);
      }
    }

    function handleKeyDown(event) {
      if (event.key === 'Escape') {
        setIsOpen(false);
      }
    }

    document.addEventListener('mousedown', handleClickOutside);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [menuOpen]);

  function handleSelectOption(option) {
    if (option.disabled) {
      return;
    }
    onChange({ target: { value: String(option.value) } });
    setIsOpen(false);
  }

  return (
    <div ref={containerRef} className="relative">
      {label && (
        <label
          htmlFor={id}
          className="mb-1.5 block text-xs font-medium text-slate-400"
        >
          {label}
        </label>
      )}
      <button
        id={id}
        type="button"
        disabled={disabled}
        aria-label={!label ? ariaLabel : undefined}
        aria-haspopup="listbox"
        aria-expanded={menuOpen}
        onClick={() => {
          if (!disabled) {
            setIsOpen((prev) => !prev);
          }
        }}
        className={`flex w-full items-center justify-between gap-2 rounded-md border bg-slate-900 px-3 py-2 text-left text-sm text-slate-100 transition-colors focus:outline-none disabled:cursor-not-allowed disabled:opacity-55 ${
          menuOpen
            ? 'border-cyan-500'
            : 'border-slate-800 hover:border-slate-700 focus:border-cyan-500'
        } ${buttonClassName}`}
      >
        <span className={`truncate ${valueClassName}`}>
          {selectedOption.label}
        </span>
        <ChevronDown
          className={`h-4 w-4 shrink-0 transition-transform ${chevronClassName} ${
            menuOpen ? 'rotate-180' : ''
          }`}
        />
      </button>

      {menuOpen && (
        <ul
          role="listbox"
          aria-labelledby={label ? id : undefined}
          aria-label={!label ? ariaLabel : undefined}
          className={`absolute z-30 mt-1 max-h-60 w-full overflow-y-auto rounded-md border border-slate-700 bg-slate-900 py-1 shadow-xl ${menuClassName}`}
        >
          {options.map((option) => {
            const isSelected = String(option.value) === String(value);
            const isOptionDisabled = Boolean(option.disabled);
            return (
              <li
                key={String(option.value)}
                role="option"
                aria-selected={isSelected}
                aria-disabled={isOptionDisabled}
              >
                <button
                  type="button"
                  disabled={isOptionDisabled}
                  onClick={() => handleSelectOption(option)}
                  className={`flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-sm transition-colors ${
                    isSelected
                      ? 'bg-cyan-600 font-medium text-slate-100'
                      : isOptionDisabled
                        ? 'cursor-not-allowed text-slate-500'
                        : 'text-slate-200 hover:bg-slate-800 hover:text-slate-100'
                  } ${optionClassName}`}
                >
                  <span className="min-w-0 truncate">
                    {option.label}
                    {option.hint ? (
                      <span className="ml-1.5 text-[11px] font-normal text-slate-400">
                        {option.hint}
                      </span>
                    ) : null}
                  </span>
                  {isSelected && (
                    <Check className="h-4 w-4 shrink-0 text-slate-100" />
                  )}
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

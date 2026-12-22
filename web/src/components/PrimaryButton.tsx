import type { ButtonHTMLAttributes, ReactNode } from "react";

interface PrimaryButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  children: ReactNode;
  size?: "md" | "lg";
  fullWidth?: boolean;
}

export function PrimaryButton({
  children,
  size = "md",
  fullWidth = false,
  className = "",
  ...rest
}: PrimaryButtonProps) {
  return (
    <button
      type="button"
      className={`primary-btn primary-btn--${size} ${fullWidth ? "primary-btn--full" : ""} ${className}`.trim()}
      {...rest}
    >
      {children}
    </button>
  );
}

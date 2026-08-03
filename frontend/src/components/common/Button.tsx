import type { ButtonHTMLAttributes, ReactNode } from "react";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  children: ReactNode;

  variant?: "primary" | "secondary" | "danger";

  size?: "sm" | "md" | "lg";

  loading?: boolean;
}

function Button({
  children,
  variant = "primary",
  size = "md",
  loading = false,
  className = "",
  disabled,
  ...props
}: ButtonProps) 

{
const variantStyles = {
  primary:
    "bg-blue-600 hover:bg-blue-700 text-white",

  secondary:
    "bg-slate-200 hover:bg-slate-300 text-slate-900",

  danger:
    "bg-red-600 hover:bg-red-700 text-white",
};

const sizeStyles = {
  sm: "px-3 py-2 text-sm",

  md: "px-4 py-2 text-base",

  lg: "px-6 py-3 text-lg",
};

return (
  <button
    className={`
      rounded-lg
      font-medium
      transition-colors
      duration-200
      cursor-pointer
      disabled:opacity-50
      disabled:cursor-not-allowed
      ${variantStyles[variant]}
      ${sizeStyles[size]}
      ${className}
    `}
    disabled={disabled || loading}
    {...props}
  >
    {loading ? "Loading..." : children}
  </button>
);
}

export default Button; 
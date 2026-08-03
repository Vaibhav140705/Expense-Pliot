import type { HTMLAttributes, ReactNode } from "react";

interface CardProps extends HTMLAttributes<HTMLDivElement> {
  children: ReactNode;
}

function Card({
  children,
  className = "",
  ...props
}: CardProps) 

{
    return (
  <div
    className={`
      rounded-xl
      border
      border-slate-200
      bg-white
      shadow-sm
      p-6
      ${className}
    `}
    {...props}
  >
    {children}
  </div>
);
}

export default Card;
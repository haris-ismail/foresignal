import { cn } from '@/lib/utils';

type BadgeVariant = 'default' | 'success' | 'warning' | 'danger' | 'info';

interface BadgeProps {
  children: React.ReactNode;
  variant?: BadgeVariant;
  className?: string;
}

const variantStyles: Record<BadgeVariant, string> = {
  default:
    'bg-[var(--panel)] text-[var(--text-secondary)]',
  success:
    'bg-[var(--success)]/12 text-[var(--success)]',
  warning:
    'bg-[var(--warning)]/16 text-[var(--warning)]',
  danger:
    'bg-[var(--danger)]/12 text-[var(--danger)]',
  info:
    'bg-[var(--primary)]/12 text-[var(--primary)]',
};

export function Badge({ children, variant = 'default', className }: BadgeProps) {
  return (
    <span
      className={cn(
        'inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium',
        variantStyles[variant],
        className
      )}
    >
      {children}
    </span>
  );
}

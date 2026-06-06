import { useState, useCallback, Fragment } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useForm, Controller } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import {
  Users,
  UserPlus,
  MoreHorizontal,
  Shield,
  Trash2,
  ChevronDown,
  X,
} from "lucide-react";
import { cn, getInitials, formatDate } from "@/lib/utils";
import { QUERY_KEYS } from "@/lib/constants";
import { useAuthStore } from "@/stores/authStore";
import client from "@/api/client";
import { AxiosError } from "axios";
import {
  getDemoTeamMembers,
  inviteDemoTeamMember,
  removeDemoTeamMember,
  updateDemoTeamMemberRole,
} from "@/lib/demoData";
import { simulateLatency, withDemoFallback } from "@/lib/demoMode";

// ── Types ───────────────────────────────────────────────────
interface Member {
  id: string;
  email: string;
  display_name: string | null;
  avatar_url: string | null;
  role: string;
  email_verified: boolean;
  last_login_at: string | null;
  created_at: string;
}

type UserRole = "owner" | "admin" | "manager" | "sdr" | "viewer";

const ROLES: UserRole[] = ["owner", "admin", "manager", "sdr", "viewer"];

const ROLE_COLORS: Record<UserRole, { bg: string; text: string }> = {
  owner: { bg: "bg-purple-100", text: "text-purple-700" },
  admin: { bg: "bg-blue-100", text: "text-blue-700" },
  manager: { bg: "bg-green-100", text: "text-green-700" },
  sdr: { bg: "bg-amber-100", text: "text-amber-700" },
  viewer: { bg: "bg-gray-100", text: "text-gray-600" },
};

const ADMIN_ROLES: UserRole[] = ["owner", "admin"];

// ── API calls ───────────────────────────────────────────────
async function fetchMembers(): Promise<Member[]> {
  return withDemoFallback(
    async () => {
      const response = await client.get<Member[]>("/org/members");
      return response.data;
    },
    () => getDemoTeamMembers()
  );
}

async function inviteMember(data: { email: string; role: string }): Promise<{ detail: string }> {
  return withDemoFallback(
    async () => {
      const response = await client.post<{ detail: string }>("/org/invite", data);
      return response.data;
    },
    async () => {
      await simulateLatency();
      return inviteDemoTeamMember(data.email, data.role as UserRole);
    }
  );
}

async function updateMemberRole(
  userId: string,
  role: string
): Promise<Member> {
  return withDemoFallback(
    async () => {
      const response = await client.patch<Member>(
        `/org/members/${userId}/role`,
        { role }
      );
      return response.data;
    },
    async () => {
      await simulateLatency();
      return updateDemoTeamMemberRole(userId, role as UserRole);
    }
  );
}

async function removeMember(userId: string): Promise<void> {
  return withDemoFallback(
    async () => {
      await client.delete(`/org/members/${userId}`);
    },
    async () => {
      await simulateLatency();
      removeDemoTeamMember(userId);
    }
  );
}

// ── Schemas ─────────────────────────────────────────────────
const inviteSchema = z.object({
  email: z.string().email("Please enter a valid email address"),
  role: z.enum(["owner", "admin", "manager", "sdr", "viewer"], {
    required_error: "Please select a role",
  }),
});

type InviteFormData = z.infer<typeof inviteSchema>;

// ── Helper to extract error messages ────────────────────────
function getErrorMessage(error: unknown): string {
  if (error instanceof AxiosError) {
    const detail = error.response?.data?.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && detail.length > 0) {
      return detail[0]?.msg || "An error occurred";
    }
  }
  if (error instanceof Error) return error.message;
  return "An unexpected error occurred";
}

// ── Role Badge Component ────────────────────────────────────
function RoleBadge({ role }: { role: string }) {
  const colors = ROLE_COLORS[role as UserRole] || ROLE_COLORS.viewer;
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium capitalize",
        colors.bg,
        colors.text
      )}
    >
      {role}
    </span>
  );
}

// ── Member Avatar Component ─────────────────────────────────
function MemberAvatar({
  member,
  size = "md",
}: {
  member: Member;
  size?: "sm" | "md";
}) {
  const sizeClasses = size === "sm" ? "h-8 w-8 text-xs" : "h-10 w-10 text-sm";

  if (member.avatar_url) {
    return (
      <img
        src={member.avatar_url}
        alt={member.display_name || member.email}
        className={cn("rounded-full object-cover", sizeClasses)}
      />
    );
  }

  const initials = member.display_name
    ? getInitials(member.display_name)
    : member.email.slice(0, 2).toUpperCase();

  return (
    <div
      className={cn(
        "flex items-center justify-center rounded-full bg-[var(--primary)] font-semibold text-white",
        sizeClasses
      )}
    >
      {initials}
    </div>
  );
}

// ── Actions Dropdown ────────────────────────────────────────
function ActionsDropdown({
  member,
  currentUserRole,
  currentUserId,
  onRoleChange,
  onRemove,
}: {
  member: Member;
  currentUserRole: string;
  currentUserId: string;
  onRoleChange: (userId: string, newRole: string) => void;
  onRemove: (userId: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const [showRoleMenu, setShowRoleMenu] = useState(false);

  const isCurrentUser = member.id === currentUserId;
  const isAdmin = ADMIN_ROLES.includes(currentUserRole as UserRole);

  if (!isAdmin || isCurrentUser) return null;

  return (
    <div className="relative">
      <button
        onClick={() => {
          setOpen((prev) => !prev);
          setShowRoleMenu(false);
        }}
        className="rounded-md p-1.5 text-[var(--text-secondary)] hover:bg-slate-100"
      >
        <MoreHorizontal size={16} />
      </button>

      {open && (
        <>
          <div
            className="fixed inset-0 z-10"
            onClick={() => {
              setOpen(false);
              setShowRoleMenu(false);
            }}
          />
          <div className="absolute right-0 top-full z-20 mt-1 w-48 rounded-lg border border-[var(--border)] bg-[var(--card)] py-1 shadow-lg">
            {!showRoleMenu ? (
              <>
                <button
                  onClick={() => setShowRoleMenu(true)}
                  className="flex w-full items-center gap-2 px-3 py-2 text-sm text-[var(--text-secondary)] hover:bg-slate-50"
                >
                  <Shield size={14} />
                  Change role
                  <ChevronDown size={14} className="ml-auto" />
                </button>
                <button
                  onClick={() => {
                    setOpen(false);
                    onRemove(member.id);
                  }}
                  className="flex w-full items-center gap-2 px-3 py-2 text-sm text-red-600 hover:bg-red-50"
                >
                  <Trash2 size={14} />
                  Remove member
                </button>
              </>
            ) : (
              <>
                <div className="border-b border-[var(--border)] px-3 py-1.5">
                  <button
                    onClick={() => setShowRoleMenu(false)}
                    className="text-xs font-medium text-[var(--text-secondary)]"
                  >
                    &larr; Back
                  </button>
                </div>
                {ROLES.map((role) => (
                  <button
                    key={role}
                    onClick={() => {
                      setOpen(false);
                      setShowRoleMenu(false);
                      onRoleChange(member.id, role);
                    }}
                    className={cn(
                      "flex w-full items-center gap-2 px-3 py-2 text-sm capitalize",
                      member.role === role
                        ? "bg-slate-50 font-medium text-[var(--text-primary)]"
                        : "text-[var(--text-secondary)] hover:bg-slate-50"
                    )}
                  >
                    {role}
                    {member.role === role && (
                      <span className="ml-auto text-xs text-[var(--text-muted)]">
                        current
                      </span>
                    )}
                  </button>
                ))}
              </>
            )}
          </div>
        </>
      )}
    </div>
  );
}

// ── Invite Modal ────────────────────────────────────────────
function InviteModal({
  open,
  onClose,
  onSubmit,
  isSubmitting,
}: {
  open: boolean;
  onClose: () => void;
  onSubmit: (data: InviteFormData) => void;
  isSubmitting: boolean;
}) {
  const {
    register,
    handleSubmit,
    control,
    reset,
    formState: { errors },
  } = useForm<InviteFormData>({
    resolver: zodResolver(inviteSchema),
    defaultValues: { email: "", role: "sdr" },
  });

  const handleClose = useCallback(() => {
    reset();
    onClose();
  }, [reset, onClose]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div
        className="absolute inset-0 bg-black/50"
        onClick={handleClose}
      />
      <div className="relative z-10 w-full max-w-md rounded-xl border border-[var(--border)] bg-[var(--card)] p-6 shadow-xl">
        <div className="mb-6 flex items-center justify-between">
          <h2 className="text-lg font-semibold text-[var(--text-primary)]">
            Invite Team Member
          </h2>
          <button
            onClick={handleClose}
            className="rounded-md p-1 text-[var(--text-secondary)] hover:bg-slate-100"
          >
            <X size={20} />
          </button>
        </div>

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <label
              htmlFor="invite-email"
              className="mb-1.5 block text-sm font-medium text-[var(--text-primary)]"
            >
              Email address
            </label>
            <input
              id="invite-email"
              type="email"
              placeholder="colleague@company.com"
              className={cn(
                "w-full rounded-lg border px-3 py-2 text-sm outline-none transition-colors",
                "border-[var(--border)] bg-[var(--bg)] text-[var(--text-primary)]",
                "placeholder:text-[var(--text-muted)]",
                "focus:border-[var(--primary)] focus:ring-1 focus:ring-[var(--primary)]",
                errors.email && "border-red-500 focus:border-red-500 focus:ring-red-500"
              )}
              {...register("email")}
            />
            {errors.email && (
              <p className="mt-1 text-xs text-red-500">{errors.email.message}</p>
            )}
          </div>

          <div>
            <label
              htmlFor="invite-role"
              className="mb-1.5 block text-sm font-medium text-[var(--text-primary)]"
            >
              Role
            </label>
            <Controller
              name="role"
              control={control}
              render={({ field }) => (
                <select
                  id="invite-role"
                  className={cn(
                    "w-full rounded-lg border px-3 py-2 text-sm capitalize outline-none transition-colors",
                    "border-[var(--border)] bg-[var(--bg)] text-[var(--text-primary)]",
                    "focus:border-[var(--primary)] focus:ring-1 focus:ring-[var(--primary)]"
                  )}
                  {...field}
                >
                  {ROLES.map((role) => (
                    <option key={role} value={role}>
                      {role}
                    </option>
                  ))}
                </select>
              )}
            />
            {errors.role && (
              <p className="mt-1 text-xs text-red-500">{errors.role.message}</p>
            )}
          </div>

          <div className="flex justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={handleClose}
              className="rounded-lg border border-[var(--border)] px-4 py-2 text-sm font-medium text-[var(--text-secondary)] hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className={cn(
                "rounded-lg bg-[var(--primary)] px-4 py-2 text-sm font-medium text-white shadow-sm",
                "hover:bg-[var(--primary-dark)] disabled:cursor-not-allowed disabled:opacity-50"
              )}
            >
              {isSubmitting ? "Sending..." : "Send Invite"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

// ── Confirm Remove Modal ────────────────────────────────────
function ConfirmRemoveModal({
  open,
  member,
  onClose,
  onConfirm,
  isRemoving,
}: {
  open: boolean;
  member: Member | null;
  onClose: () => void;
  onConfirm: () => void;
  isRemoving: boolean;
}) {
  if (!open || !member) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div className="absolute inset-0 bg-black/50" onClick={onClose} />
      <div className="relative z-10 w-full max-w-sm rounded-xl border border-[var(--border)] bg-[var(--card)] p-6 shadow-xl">
        <h2 className="text-lg font-semibold text-[var(--text-primary)]">
          Remove Member
        </h2>
        <p className="mt-2 text-sm text-[var(--text-secondary)]">
          Are you sure you want to remove{" "}
          <span className="font-medium text-[var(--text-primary)]">
            {member.display_name || member.email}
          </span>{" "}
          from the team? This action cannot be undone.
        </p>
        <div className="mt-6 flex justify-end gap-3">
          <button
            onClick={onClose}
            className="rounded-lg border border-[var(--border)] px-4 py-2 text-sm font-medium text-[var(--text-secondary)] hover:bg-slate-50"
          >
            Cancel
          </button>
          <button
            onClick={onConfirm}
            disabled={isRemoving}
            className={cn(
              "rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white shadow-sm",
              "hover:bg-red-700 disabled:cursor-not-allowed disabled:opacity-50"
            )}
          >
            {isRemoving ? "Removing..." : "Remove"}
          </button>
        </div>
      </div>
    </div>
  );
}

// ── Main TeamPage Component ─────────────────────────────────
export default function TeamPage() {
  const queryClient = useQueryClient();
  const user = useAuthStore((s) => s.user);
  const currentUserRole = user?.role || "viewer";
  const currentUserId = user?.id || "";
  const isAdmin = ADMIN_ROLES.includes(currentUserRole as UserRole);

  const [inviteModalOpen, setInviteModalOpen] = useState(false);
  const [removingMember, setRemovingMember] = useState<Member | null>(null);

  // Fetch members
  const {
    data: members = [],
    isLoading,
    isError,
    error,
  } = useQuery({
    queryKey: QUERY_KEYS.team,
    queryFn: fetchMembers,
  });

  // Invite mutation
  const inviteMutation = useMutation({
    mutationFn: (data: InviteFormData) =>
      inviteMember({ email: data.email, role: data.role }),
    onSuccess: (result) => {
      toast.success(result.detail);
      setInviteModalOpen(false);
    },
    onError: (err) => {
      toast.error(getErrorMessage(err));
    },
  });

  // Role change mutation
  const roleChangeMutation = useMutation({
    mutationFn: ({ userId, role }: { userId: string; role: string }) =>
      updateMemberRole(userId, role),
    onSuccess: () => {
      toast.success("Role updated successfully");
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.team });
    },
    onError: (err) => {
      toast.error(getErrorMessage(err));
    },
  });

  // Remove mutation
  const removeMutation = useMutation({
    mutationFn: (userId: string) => removeMember(userId),
    onSuccess: () => {
      toast.success("Member removed successfully");
      setRemovingMember(null);
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.team });
    },
    onError: (err) => {
      toast.error(getErrorMessage(err));
    },
  });

  const handleRoleChange = useCallback(
    (userId: string, newRole: string) => {
      roleChangeMutation.mutate({ userId, role: newRole });
    },
    [roleChangeMutation]
  );

  const handleRemove = useCallback(
    (userId: string) => {
      const member = members.find((m) => m.id === userId);
      if (member) setRemovingMember(member);
    },
    [members]
  );

  const handleConfirmRemove = useCallback(() => {
    if (removingMember) {
      removeMutation.mutate(removingMember.id);
    }
  }, [removingMember, removeMutation]);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-pink-500/10">
            <Users size={20} className="text-pink-500" />
          </div>
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-[var(--text-primary)]">
              Team Members
            </h1>
            <p className="text-sm text-[var(--text-secondary)]">
              Manage your team members and their roles
            </p>
          </div>
        </div>
        {isAdmin && (
          <button
            onClick={() => setInviteModalOpen(true)}
            className="flex items-center gap-2 rounded-lg bg-[var(--primary)] px-4 py-2 text-sm font-medium text-white shadow-sm transition-colors hover:bg-[var(--primary-dark)]"
          >
            <UserPlus size={16} />
            Invite member
          </button>
        )}
      </div>

      {/* Loading state */}
      {isLoading && (
        <div className="flex h-64 items-center justify-center rounded-xl border border-[var(--border)] bg-[var(--card)] shadow-sm">
          <div className="text-center">
            <div className="mx-auto h-8 w-8 animate-spin rounded-full border-2 border-[var(--primary)] border-t-transparent" />
            <p className="mt-3 text-sm text-[var(--text-secondary)]">
              Loading team members...
            </p>
          </div>
        </div>
      )}

      {/* Error state */}
      {isError && (
        <div className="flex h-64 items-center justify-center rounded-xl border border-red-200 bg-red-50 shadow-sm">
          <div className="text-center">
            <p className="text-sm font-medium text-red-700">
              Failed to load team members
            </p>
            <p className="mt-1 text-xs text-red-500">
              {getErrorMessage(error)}
            </p>
          </div>
        </div>
      )}

      {/* Empty state */}
      {!isLoading && !isError && members.length === 0 && (
        <div className="flex h-64 items-center justify-center rounded-xl border border-[var(--border)] bg-[var(--card)] shadow-sm">
          <div className="text-center">
            <Users size={40} className="mx-auto text-[var(--text-muted)]" />
            <p className="mt-3 text-sm font-medium text-[var(--text-secondary)]">
              No team members yet
            </p>
            {isAdmin && (
              <button
                onClick={() => setInviteModalOpen(true)}
                className="mt-3 text-sm font-medium text-[var(--primary)] hover:underline"
              >
                Invite your first team member
              </button>
            )}
          </div>
        </div>
      )}

      {/* Members table */}
      {!isLoading && !isError && members.length > 0 && (
        <div className="overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--card)] shadow-sm">
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr className="border-b border-[var(--border)] bg-slate-50/50">
                  <th className="px-6 py-3 text-left text-xs font-medium uppercase tracking-wider text-[var(--text-secondary)]">
                    Member
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium uppercase tracking-wider text-[var(--text-secondary)]">
                    Role
                  </th>
                  <th className="hidden px-6 py-3 text-left text-xs font-medium uppercase tracking-wider text-[var(--text-secondary)] md:table-cell">
                    Joined
                  </th>
                  <th className="hidden px-6 py-3 text-left text-xs font-medium uppercase tracking-wider text-[var(--text-secondary)] lg:table-cell">
                    Last active
                  </th>
                  {isAdmin && (
                    <th className="px-6 py-3 text-right text-xs font-medium uppercase tracking-wider text-[var(--text-secondary)]">
                      Actions
                    </th>
                  )}
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]">
                {members.map((member) => (
                  <tr
                    key={member.id}
                    className="transition-colors hover:bg-slate-50/50"
                  >
                    <td className="px-6 py-4">
                      <div className="flex items-center gap-3">
                        <MemberAvatar member={member} />
                        <div>
                          <p className="text-sm font-medium text-[var(--text-primary)]">
                            {member.display_name || "Unnamed"}
                            {member.id === currentUserId && (
                              <span className="ml-2 text-xs text-[var(--text-muted)]">
                                (you)
                              </span>
                            )}
                          </p>
                          <p className="text-xs text-[var(--text-secondary)]">
                            {member.email}
                          </p>
                        </div>
                      </div>
                    </td>
                    <td className="px-6 py-4">
                      <RoleBadge role={member.role} />
                    </td>
                    <td className="hidden px-6 py-4 md:table-cell">
                      <span className="text-sm text-[var(--text-secondary)]">
                        {formatDate(member.created_at)}
                      </span>
                    </td>
                    <td className="hidden px-6 py-4 lg:table-cell">
                      <span className="text-sm text-[var(--text-secondary)]">
                        {member.last_login_at
                          ? formatDate(member.last_login_at)
                          : "Never"}
                      </span>
                    </td>
                    {isAdmin && (
                      <td className="px-6 py-4 text-right">
                        <ActionsDropdown
                          member={member}
                          currentUserRole={currentUserRole}
                          currentUserId={currentUserId}
                          onRoleChange={handleRoleChange}
                          onRemove={handleRemove}
                        />
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Invite Modal */}
      <InviteModal
        open={inviteModalOpen}
        onClose={() => setInviteModalOpen(false)}
        onSubmit={(data) => inviteMutation.mutate(data)}
        isSubmitting={inviteMutation.isPending}
      />

      {/* Confirm Remove Modal */}
      <ConfirmRemoveModal
        open={removingMember !== null}
        member={removingMember}
        onClose={() => setRemovingMember(null)}
        onConfirm={handleConfirmRemove}
        isRemoving={removeMutation.isPending}
      />
    </div>
  );
}

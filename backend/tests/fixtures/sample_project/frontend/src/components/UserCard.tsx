import type { User } from "../api/client";

interface UserCardProps {
  user: User;
  onSelect?: (user: User) => void;
}

export function UserCard({ user, onSelect }: UserCardProps) {
  return (
    <button onClick={() => onSelect?.(user)}>
      <strong>{user.email}</strong>
    </button>
  );
}

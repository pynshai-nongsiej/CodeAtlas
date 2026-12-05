import { useEffect, useState } from "react";
import { fetchUser, type User } from "./api/client";
import { UserCard } from "./components/UserCard";

export default function App() {
  const [user, setUser] = useState<User | null>(null);

  useEffect(() => {
    fetchUser(1).then(setUser).catch(() => setUser(null));
  }, []);

  if (!user) {
    return <p>Loading user...</p>;
  }
  return <UserCard user={user} />;
}

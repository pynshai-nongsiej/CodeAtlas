export interface User {
  id: number;
  email: string;
}

export async function fetchUser(userId: number): Promise<User> {
  const response = await fetch(`/api/users/${userId}`);
  if (!response.ok) {
    throw new Error("Failed to load user");
  }
  return response.json();
}

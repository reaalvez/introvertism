import { useState } from "react";
import type { Role } from "@/types/role";

export function useAuthState() {
  const [role, setRole] = useState<Role>("Administrator");
  const [loggedIn, setLoggedIn] = useState(true);

  const login = (selectedRole: Role) => {
    setRole(selectedRole);
    setLoggedIn(true);
  };

  const logout = () => {
    setLoggedIn(false);
  };

  return { loggedIn, role, setRole, login, logout };
}

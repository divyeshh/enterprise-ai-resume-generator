import { useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";

import { currentUser, logout as logoutApi } from "../api/auth";
import { setAccessToken } from "../api/client";
import type { User } from "../types";
import { AuthContext } from "./auth-context";

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading] = useState(false);
  const queryClient = useQueryClient();
  const sessionEpoch = useRef(0);


  const setSession = async (token: string) => {
    const epoch = ++sessionEpoch.current;
    queryClient.clear();
    setAccessToken(token);
    const me = await currentUser();
    if (epoch !== sessionEpoch.current) {
      setAccessToken(null);
      throw new Error("Login was cancelled");
    }
    setUser(me);
    return me;
  };

  const logout = () => {
    sessionEpoch.current += 1;
    logoutApi();
    setAccessToken(null);
    setUser(null);
    queryClient.clear();
  };

  return (
    <AuthContext.Provider value={{ user, loading, setSession, logout }}>
      {children}
    </AuthContext.Provider>
  );
}


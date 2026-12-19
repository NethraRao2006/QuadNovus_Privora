import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import {
  createUserWithEmailAndPassword,
  onAuthStateChanged,
  sendEmailVerification,
  signInWithEmailAndPassword,
  signOut,
} from "firebase/auth";
import api, { setBearerToken } from "../services/api.js";
import { firebaseAuth } from "../services/firebase.js";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    try {
      const { data } = await api.get("/api/auth/session");
      setUser(data.user);
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!firebaseAuth) {
      refresh();
      return undefined;
    }
    return onAuthStateChanged(firebaseAuth, async (firebaseUser) => {
      if (firebaseUser) {
        setBearerToken(await firebaseUser.getIdToken());
        await refresh();
      } else {
        setBearerToken(null);
        setUser(null);
        setLoading(false);
      }
    });
  }, [refresh]);

  const demoLogin = async (role) => {
    const { data } = await api.post("/api/auth/demo-login", { role });
    setUser(data.user);
  };

  const firebaseLogin = async (email, password) => {
    if (!firebaseAuth) throw new Error("Firebase client configuration is not set.");
    const credential = await signInWithEmailAndPassword(firebaseAuth, email, password);
    if (!credential.user.emailVerified) {
      await signOut(firebaseAuth);
      throw new Error("Verify your email address before signing in.");
    }
    let token = await credential.user.getIdToken();
    setBearerToken(token);
    await api.post("/api/auth/provision-customer");
    token = await credential.user.getIdToken(true);
    setBearerToken(token);
    const { data } = await api.post("/api/auth/verify");
    setUser(data.user);
  };

  const firebaseRegister = async (email, password) => {
    if (!firebaseAuth) throw new Error("Firebase client configuration is not set.");
    const credential = await createUserWithEmailAndPassword(firebaseAuth, email, password);
    try {
      await sendEmailVerification(credential.user);
    } finally {
      await signOut(firebaseAuth);
      setBearerToken(null);
    }
  };

  const logout = async () => {
    try {
      await api.post("/api/auth/logout");
    } finally {
      if (firebaseAuth) await signOut(firebaseAuth);
      setBearerToken(null);
      setUser(null);
    }
  };

  const value = useMemo(() => ({
    user,
    loading,
    firebaseEnabled: Boolean(firebaseAuth),
    demoLogin,
    firebaseLogin,
    firebaseRegister,
    logout,
  }), [user, loading]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  return useContext(AuthContext);
}

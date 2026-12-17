import React, { createContext, useContext, useState, useEffect } from 'react';
import { User, Loja, RegisterTenantPayload } from '../types';
import { api } from '../services/api';
import { storage } from '../services/storage';

interface AuthContextType {
  user: User | null;
  token: string | null;
  lojas: Loja[];
  activeLoja: Loja | null;
  isLoading: boolean;
  login: (email: string, pass: string) => Promise<User>;
  registerTenant: (dados: RegisterTenantPayload) => Promise<void>;
  logout: () => void;
  setActiveLoja: (loja: Loja) => void;
  refreshLojas: () => Promise<void>;
  hasModulo: (moduloKey: string) => boolean;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(api.getToken());
  const [lojas, setLojas] = useState<Loja[]>([]);
  const [activeLoja, setActiveLojaState] = useState<Loja | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const refreshLojas = async () => {
    try {
      const lista = await api.getLojas();
      setLojas(lista);
      if (lista.length > 0) {
        const savedLojaId = typeof localStorage !== 'undefined' ? localStorage.getItem('estroque_active_loja_id') : null;
        const found = lista.find((l) => l.id === savedLojaId) || lista[0];
        setActiveLojaState(found);
      } else {
        setActiveLojaState(null);
      }
    } catch {
      const fallback = storage.getLojas();
      setLojas(fallback);
      setActiveLojaState(fallback[0] || null);
    }
  };

  useEffect(() => {
    // Interceptador de sessão: se o backend retornar 401 ou token expirar, reseta o estado imediatamente
    api.setOnUnauthorized(() => {
      setUser(null);
      setToken(null);
      setLojas([]);
      setActiveLojaState(null);
      storage.clearUser();
    });

    const init = async () => {
      setIsLoading(true);
      try {
        const token = api.getToken();
        if (!token) {
          setUser(null);
          setLojas([]);
          setActiveLojaState(null);
          return;
        }
        const currentUser = await api.getMe();
        setUser(currentUser);
        await refreshLojas();
      } catch {
        api.logout();
        storage.clearUser();
        setUser(null);
        setLojas([]);
        setActiveLojaState(null);
      } finally {
        setIsLoading(false);
      }
    };
    init();
  }, []);

  const setActiveLoja = (loja: Loja) => {
    setActiveLojaState(loja);
    if (typeof localStorage !== 'undefined') {
      localStorage.setItem('estroque_active_loja_id', loja.id);
    }
  };

  const login = async (email: string, pass: string): Promise<User> => {
    setIsLoading(true);
    try {
      const res = await api.login(email, pass);
      setUser(res.user);
      setToken(res.token);
      if (res.user.role === 'ADMIN_SAAS') {
        void refreshLojas();
      } else {
        await refreshLojas();
      }
      return res.user;
    } finally {
      setIsLoading(false);
    }
  };

  const registerTenant = async (dados: RegisterTenantPayload) => {
    setIsLoading(true);
    try {
      const res = await api.registerTenant(dados);
      setUser(res.user);
      setToken(res.token);
      await refreshLojas();
    } finally {
      setIsLoading(false);
    }
  };

  const logout = () => {
    api.logout();
    storage.clearUser();
    setUser(null);
    setToken(null);
    setLojas([]);
    setActiveLojaState(null);
  };

  const hasModulo = (moduloKey: string): boolean => {
    if (!user) return false;
    if (user.role === 'ADMIN_SAAS') return true;
    if (moduloKey === 'dashboard' || moduloKey === 'produtos' || moduloKey === 'estoque') return true;
    if (user.modulos_ativos && typeof user.modulos_ativos === 'object') {
      if (moduloKey in user.modulos_ativos) {
        return Boolean(user.modulos_ativos[moduloKey]);
      }
    }
    return true;
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        lojas,
        activeLoja,
        isLoading,
        login,
        registerTenant,
        logout,
        setActiveLoja,
        refreshLojas,
        hasModulo,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = (): AuthContextType => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};

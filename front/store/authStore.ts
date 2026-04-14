import { create } from 'zustand';

interface AuthState {
  isLoggedIn: boolean;
  user: any | null;
  setLoggedIn: (isLoggedIn: boolean, user?: any) => void;
  logout: () => void;
  checkAuth: () => void;
}

export const useAuthStore = create<AuthState>((set) => ({
  isLoggedIn: false,
  user: null,

  setLoggedIn: (isLoggedIn, user = null) => set({ isLoggedIn, user }),

  logout: () => {
    localStorage.removeItem('fiti_access_token');
    localStorage.removeItem('fiti_refresh_token');
    set({ isLoggedIn: false, user: null });
  },

  checkAuth: () => {
    if (typeof window !== 'undefined') {
      const token = localStorage.getItem('fiti_access_token');
      set({ isLoggedIn: !!token });
    }
  },
}));

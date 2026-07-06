import { create } from "zustand";

export interface IUser {
  id: string;
  name: string;
  nickname: string;
  // topic: string;
}

interface UserState {
  data: IUser;
  addInfo: (payload: Exclude<IUser, "id">) => IUser;
  clearInfo: () => void;
}

export const useUserStore = create<UserState>((set) => ({
  data: {} as IUser,
  addInfo: (payload) => {
    const user = { ...payload, id: crypto.randomUUID() };
    set({ data: user });
    return user;
  },
  clearInfo: () => set({ data: {} as IUser }),
}));

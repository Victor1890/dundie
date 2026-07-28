import { useSession } from '@tanstack/react-start/server'
import type { User } from './services/interface';

export type SessionDataType = {
    user: User | null;
    isLogged: boolean;
    authToken: string
}

export function useAppSession(){
    return useSession<SessionDataType>({
        name: import.meta.env.DD_SESSION_COOKIE_NAME || 'dundie-session',
        password: import.meta.env.DD_SESSION_SECRET || 'ChangeThisBeforeShippingToProdOrYouWillBeFired',
        cookie: {
            secure: import.meta.env.PROD,
            sameSite: 'lax',
            httpOnly: true,
        }
    })
}
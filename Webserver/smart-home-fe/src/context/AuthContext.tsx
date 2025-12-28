/**
 * Authentication Context
 * 
 * Manages user authentication state and provides login/logout functionality.
 */

import React, { createContext, useContext, useState, useEffect, ReactNode } from 'react';
import { api } from '../api/client';
import type { User, LoginCredentials } from '../types';

interface RegisterData {
    email: string;
    username: string;
    password: string;
    full_name?: string;
}

interface AuthContextType {
    user: User | null;
    isAuthenticated: boolean;
    isLoading: boolean;
    login: (credentials: LoginCredentials) => Promise<void>;
    register: (data: RegisterData) => Promise<void>;
    logout: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const useAuth = () => {
    const context = useContext(AuthContext);
    if (!context) {
        throw new Error('useAuth must be used within AuthProvider');
    }
    return context;
};

interface AuthProviderProps {
    children: ReactNode;
}

export const AuthProvider: React.FC<AuthProviderProps> = ({ children }) => {
    const [user, setUser] = useState<User | null>(null);
    const [isLoading, setIsLoading] = useState(true);

    useEffect(() => {
        // If we have a token, always refresh /auth/me so role/is_admin is correct
        const token = localStorage.getItem('auth_token');

        const init = async () => {
            if (!token) {
                setIsLoading(false);
                return;
            }

            try {
                const userData = await api.getCurrentUser();
                localStorage.setItem('user', JSON.stringify(userData));
                setUser(userData);
            } catch (error) {
                console.error('Failed to refresh current user:', error);
                localStorage.removeItem('auth_token');
                localStorage.removeItem('user');
                setUser(null);
            } finally {
                setIsLoading(false);
            }
        };

        init();
    }, []);

    const login = async (credentials: LoginCredentials) => {
        try {
            const response = await api.login(credentials);

            // Save token
            localStorage.setItem('auth_token', response.access_token);

            // Always fetch user data from backend so is_admin is fresh
            const userData = await api.getCurrentUser();
            localStorage.setItem('user', JSON.stringify(userData));
            setUser(userData);

            // Dispatch event to notify HomeContext to load homes
            window.dispatchEvent(new CustomEvent('userLoggedIn'));
        } catch (error: any) {
            console.error('Login failed:', error);

            // If login succeeded but /auth/me failed (e.g., backend down), treat as error
            // to avoid persisting a stale/non-admin user object.
            if (error?.response?.data?.detail) {
                throw new Error(error.response.data.detail);
            }
            throw new Error('Invalid credentials');
        }
    };

    const register = async (data: RegisterData) => {
        try {
            await api.register(data);

            // After registration, log the user in
            await login({ email: data.email, password: data.password });
        } catch (error: any) {
            console.error('Registration failed:', error);
            if (error.response?.data?.detail) {
                throw new Error(error.response.data.detail);
            }
            throw new Error('Registration failed. Please try again.');
        }
    };

    const logout = () => {
        localStorage.removeItem('auth_token');
        localStorage.removeItem('user');
        setUser(null);
    };

    const value: AuthContextType = {
        user,
        isAuthenticated: !!user,
        isLoading,
        login,
        register,
        logout,
    };

    return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};
